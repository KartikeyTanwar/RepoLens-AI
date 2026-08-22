import os
import asyncio
from typing import TypedDict, Annotated
import operator
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from app.services.retrieval_service import search_codebase
from app.tools.git_tools import get_recent_commits, get_contributors

# --- 1. Define the Agent's State ---
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    repo_id: int
    iteration_count: int
    max_iterations: int  # NEW: Flexible limit based on task complexity
    owner: str      
    repo_name: str  

# --- 2. Define the Tools ---
@tool 
async def search_repository(query: str, repo_id: int) -> str:
    """Searches the vector database for code chunks matching the query. Always use this to find evidence."""
    results = await search_codebase(repo_id, query, limit=5)
    if not results:
        return "No relevant code found."
        
    formatted_results = []
    for hit in results:
        formatted_results.append(
            f"File: {hit['file_path']} (Lines {hit['start_line']}-{hit['end_line']})\n"
            f"Code:\n{hit['code_content']}"
        )
    return "\n\n---\n\n".join(formatted_results)

tools = [search_repository, get_recent_commits, get_contributors]
tool_node = ToolNode(tools)

# NEW: Safe Tool Node to prevent API Rate Limit violations during deep searches
async def safe_tool_node(state: AgentState):
    """Executes tools but adds a small delay to protect against LLM API rate limits."""
    await asyncio.sleep(1.5) 
    return await tool_node.ainvoke(state)

# --- 3. Initialize the Gemini LLM ---
llm = ChatGoogleGenerativeAI(
    model="gemini-3.6-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY")
)
llm_with_tools = llm.bind_tools(tools)

# --- 4. The Reasoning Node ---
async def reasoning_node(state: AgentState):
    system_prompt = SystemMessage(
        content="You are an expert AI software architect. "
                "Your job is to answer questions about a codebase using the provided search and Git tools. "
                "\n\nCRITICAL RULES: "
                "\n1. If the user asks about history, changes, commits, or contributors, ONLY use the Git tools."
                "\n2. If the get_recent_commits tool returns exactly 1 commit, explicitly answer: 'There have been no changes since the creation of this repo.' "
                "\n3. If a Git tool returns fewer commits than requested (but more than 1), accept it as the full history and answer immediately."
                "\n4. If the user asks a broad code question, you MUST autonomously search using keywords. "
                "\n5. Always cite exact file paths, line numbers, or Git SHAs in your final answer."
    )
    
    repo_context = SystemMessage(
        content=f"Current context -> Repo ID: {state['repo_id']}, "
                f"Owner: '{state.get('owner', '')}', Name: '{state.get('repo_name', '')}'."
    )
    
    messages = [system_prompt, repo_context] + state["messages"]
    response = await llm_with_tools.ainvoke(messages)
    
    new_count = state.get("iteration_count", 0) + 1
    return {"messages": [response], "iteration_count": new_count}

# --- 5. NEW: The Force Answer Node ---
async def force_answer_node(state: AgentState):
    """Triggered when the loop limit is hit. Forces the LLM to output a text summary without tools."""
    system_message = SystemMessage(
        content="CRITICAL SYSTEM OVERRIDE: You have reached the maximum allowed search depth for this query. "
                "You MUST immediately answer the user's question using ONLY the context you have gathered so far. "
                "Do NOT attempt to use any more tools. If you do not have the full answer, summarize what you DID find and suggest how the user can narrow their search."
    )
    
    # Notice we use the raw `llm` here, NOT `llm_with_tools`, so it is physically incapable of looping again.
    messages = state["messages"] + [system_message]
    response = await llm.ainvoke(messages)
    
    return {"messages": [response]}

# --- 6. The Routing Logic (Circuit Breaker) ---
def should_continue(state: AgentState):
    last_message = state["messages"][-1]
    
    if not last_message.tool_calls:
        return END
        
    # FIX: Flexible limit (defaults to 5) and routes to force_answer instead of END
    limit = state.get("max_iterations", 5)
    if state.get("iteration_count", 0) >= limit:
        print(f"⚠️ Circuit Breaker Triggered: LLM looped {limit} times. Forcing a summarized answer.")
        return "force_answer"
        
    return "tools"

# --- 7. Build and Compile the Graph ---
workflow = StateGraph(AgentState)
workflow.add_node("reason", reasoning_node)
workflow.add_node("tools", safe_tool_node) # Using our rate-limited wrapper
workflow.add_node("force_answer", force_answer_node) # Added the new emergency node

workflow.add_edge(START, "reason")
workflow.add_conditional_edges("reason", should_continue, {"tools": "tools", "force_answer": "force_answer", END: END})
workflow.add_edge("tools", "reason")
workflow.add_edge("force_answer", END) # The forced answer always ends the graph

agent_app = workflow.compile()