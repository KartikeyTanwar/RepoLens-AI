from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from langchain_core.messages import HumanMessage

# --- NEW: Added database imports ---
from app.database.connection import get_db
from app.database.models import Repository

from app.agent.graph import agent_app
from app.services.retrieval_service import search_codebase

router = APIRouter()

class ChatRequest(BaseModel):
    message: str

# --- UPDATED: Injected the database session (db) into the route ---
@router.post("/{repo_id}/chat")
async def chat_with_agent(repo_id: int, request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Interrogates the repository using pre-retrieval grounding and the LangGraph Agent."""
    try:
        # --- NEW: Fetch repository metadata so Git tools know which folder to check ---
        result = await db.execute(select(Repository).where(Repository.id == repo_id))
        repo = result.scalars().first()
        
        if not repo:
            raise HTTPException(status_code=404, detail="Repository not found")

        # 1. Pre-fetch top vector match to prime the agent's initial memory
        initial_evidence = await search_codebase(repo_id, request.message, limit=3)
        
        evidence_str = "None found."
        if initial_evidence:
            evidence_str = "\n\n---\n\n".join([
                f"File: {hit['file_path']} (Lines {hit['start_line']}-{hit['end_line']}) "
                f"[Relevance Score: {hit['similarity_score']:.2f}]\n"
                f"Symbol: {hit['symbol_type']}\n"
                f"Code:\n{hit['code_content']}"
                for hit in initial_evidence
            ])

        # 2. Package initial prompt with pre-fetched context for instant cross-verification
        user_prompt = (
            f"User Question: {request.message}\n\n"
            f"### Initial Pre-Fetched Code Context:\n"
            f"{evidence_str}\n\n"
            f"Evaluate whether this context adequately answers the question. "
            f"If it does, answer immediately. If essential definitions or files are missing, use your search tool."
        )

        # --- UPDATED: Injected owner and repo_name into the Agent's state ---
        initial_state = {
            "messages": [HumanMessage(content=user_prompt)],
            "repo_id": repo_id,
            "owner": repo.owner,         # <-- Required for Git tools
            "repo_name": repo.name,      # <-- Required for Git tools
            "iteration_count": 0
        }
        
        # 3. Execute agent workflow
        final_state = await agent_app.ainvoke(initial_state)
        
        # 4. Extract and normalize the response
        raw_content = final_state["messages"][-1].content
        if isinstance(raw_content, list):
            ai_message = "".join([
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in raw_content
            ])
        else:
            ai_message = str(raw_content)

        return {"response": ai_message}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent failed: {str(e)}")