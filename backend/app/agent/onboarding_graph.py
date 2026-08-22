import asyncio
from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END

from app.services.retrieval_service import search_codebase
from app.tools.git_tools import get_recent_commits, get_contributors

# Reuse the same LLM instance already configured for the chat agent, so there is
# a single source of truth for the model name/config instead of duplicating it.
from app.agent.graph import llm


# --- 1. Fixed onboarding topics ---
# Each maps to a targeted semantic search query used to gather grounding evidence.
# Keeping this fixed (rather than LLM-chosen) makes the workflow deterministic.
ONBOARDING_TOPICS = [
    ("Entry Point & Application Setup", "application entry point main initialization startup server"),
    ("API Layer & Routes", "API routes endpoints request handlers controllers"),
    ("Data Layer & Models", "database models schema ORM tables data structures"),
    ("Core Business Logic", "core service business logic main workflow processing"),
    ("Configuration & Environment", "configuration settings environment variables setup"),
]


# --- 2. State ---
class OnboardingState(TypedDict):
    repo_id: int
    owner: str
    repo_name: str
    file_structure_summary: str   # Deterministic, pre-computed from Postgres, passed in by the route
    dependency_summary: str       # Deterministic, pre-computed from Postgres, passed in by the route
    topic_evidence: dict
    commit_summary: str
    contributor_summary: str
    final_guide: str


# --- 3. Evidence-gathering nodes (these run in parallel — see graph wiring below) ---
async def fetch_evidence_node(state: OnboardingState):
    """Runs a fixed set of targeted semantic searches to ground the guide in real code."""
    topic_evidence = {}

    for topic_label, query in ONBOARDING_TOPICS:
        results = await search_codebase(state["repo_id"], query, limit=3)
        if not results:
            topic_evidence[topic_label] = "No directly relevant code found for this topic."
            continue

        topic_evidence[topic_label] = "\n\n".join(
            f"File: {hit['file_path']} (Lines {hit['start_line']}-{hit['end_line']})\n"
            f"Code:\n{hit['code_content']}"
            for hit in results
        )

    return {"topic_evidence": topic_evidence}


async def fetch_git_context_node(state: OnboardingState):
    """Gathers recent commit history and contributor stats for the 'recent activity' section.

    Tools are invoked via .ainvoke(), which runs the underlying sync GitPython calls
    in a thread pool so they don't block the event loop.
    """
    owner = state["owner"]
    repo_name = state["repo_name"]

    commit_summary, contributor_summary = await asyncio.gather(
        get_recent_commits.ainvoke({"owner": owner, "repo_name": repo_name, "limit": 10}),
        get_contributors.ainvoke({"owner": owner, "repo_name": repo_name}),
    )

    return {
        "commit_summary": commit_summary,
        "contributor_summary": contributor_summary,
    }


# --- 4. Synthesis node (single LLM pass, no tools, no loop) ---
async def synthesize_guide_node(state: OnboardingState):
    """Combines all gathered evidence into one structured, grounded onboarding guide."""

    evidence_blocks = "\n\n".join(
        f"### {topic}\n{evidence}"
        for topic, evidence in state.get("topic_evidence", {}).items()
    )

    system_prompt = SystemMessage(
        content=(
            "You are an expert software architect writing an onboarding guide for a new developer "
            "joining an existing codebase. You must ONLY use the evidence provided below — do not "
            "invent files, functions, or behavior that isn't grounded in it.\n\n"
            "CRITICAL RULES:\n"
            "1. Every architectural claim must cite the specific file path and line numbers from the evidence.\n"
            "2. If evidence for a section is thin or says 'No directly relevant code found', say so honestly "
            "rather than guessing.\n"
            "3. Write in clear, plain Markdown with headings. Keep it scannable.\n"
            "4. Structure the guide with these sections: Project Overview, Repository Structure, "
            "Key Architectural Components, Data & Dependencies, Recent Development Activity, "
            "Getting Started Recommendations."
        )
    )

    user_prompt = HumanMessage(
        content=(
            f"# Repository: {state['owner']}/{state['repo_name']}\n\n"
            f"## File Structure Summary\n{state.get('file_structure_summary', 'Not available.')}\n\n"
            f"## Dependency Summary\n{state.get('dependency_summary', 'Not available.')}\n\n"
            f"## Code Evidence by Topic\n{evidence_blocks}\n\n"
            f"## Recent Commits\n{state.get('commit_summary', 'Not available.')}\n\n"
            f"## Contributors\n{state.get('contributor_summary', 'Not available.')}\n\n"
            f"Write the onboarding guide now."
        )
    )

    response = await llm.ainvoke([system_prompt, user_prompt])

    content = response.content
    if isinstance(content, list):
        content = "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        )

    return {"final_guide": content}


# --- 5. Build and compile the graph ---
onboarding_workflow = StateGraph(OnboardingState)
onboarding_workflow.add_node("fetch_evidence", fetch_evidence_node)
onboarding_workflow.add_node("fetch_git_context", fetch_git_context_node)
onboarding_workflow.add_node("synthesize", synthesize_guide_node)

# Fan-out: both evidence-gathering nodes run independently off START
onboarding_workflow.add_edge(START, "fetch_evidence")
onboarding_workflow.add_edge(START, "fetch_git_context")

# Fan-in: synthesis waits for both branches to complete
onboarding_workflow.add_edge("fetch_evidence", "synthesize")
onboarding_workflow.add_edge("fetch_git_context", "synthesize")

onboarding_workflow.add_edge("synthesize", END)

onboarding_app = onboarding_workflow.compile()