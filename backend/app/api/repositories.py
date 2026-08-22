from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel

from app.database.connection import get_db
from app.database.models import Repository
from app.services.github_service import ingest_repository
from app.services.github_service import ingest_repository, clear_repo_cache # <--- NEW IMPORT

import asyncio
from qdrant_client import QdrantClient
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
import os

from pydantic import BaseModel
from app.services.retrieval_service import search_codebase

# Initialize Qdrant Client (ideally this should be imported from a shared config file, but we can declare it here for now)
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
qdrant_client = QdrantClient(url=QDRANT_URL)
COLLECTION_NAME = "repository_code"


router = APIRouter()

class SearchQuery(BaseModel):
    query: str
    limit: int = 5

# Pydantic model for validating incoming POST requests
class RepoRequest(BaseModel):
    github_url: str

@router.post("/")
async def trigger_ingestion(request: RepoRequest, db: AsyncSession = Depends(get_db)):
    """Triggers the ingestion pipeline for a new GitHub repository."""
    try:
        # Pass the URL and database session to our service layer
        repo = await ingest_repository(request.github_url, db)
        return {
            "message": "Repository ingested successfully", 
            "repository_id": repo.id, 
            "status": repo.indexing_status
        }
    except ValueError as ve:
        # Return a 400 Bad Request if the URL format is invalid
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        # Return a 500 Internal Server Error for cloning/scanning failures
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

@router.get("/")
async def list_repositories(db: AsyncSession = Depends(get_db)):
    """Returns a list of all indexed repositories in the database."""
    result = await db.execute(select(Repository))
    repos = result.scalars().all()
    return repos

@router.get("/{repo_id}")
async def get_repository(repo_id: int, db: AsyncSession = Depends(get_db)):
    """Fetches details for a specific repository by its ID."""
    result = await db.execute(select(Repository).where(Repository.id == repo_id))
    repo = result.scalars().first()
    
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
        
    return repo

@router.delete("/{repo_id}")
async def delete_repository(repo_id: int, db: AsyncSession = Depends(get_db)):
    """Deletes a repository from the database, Qdrant, and clears the cache."""
    result = await db.execute(select(Repository).where(Repository.id == repo_id))
    repo = result.scalars().first()
    
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
        
    # 1. Save the URL before we delete the object
    url_to_clear = repo.github_url 
    
    # 2. Delete the record from PostgreSQL
    await db.delete(repo)
    await db.commit()
    
    # 3. Clear the stale cache memory!
    clear_repo_cache(url_to_clear) 

    # 4. NEW: Delete the orphaned vectors from Qdrant
    def delete_qdrant_vectors():
        try:
            qdrant_client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="repository_id",
                            match=MatchValue(value=repo_id)
                        )
                    ]
                )
            )
        except Exception as e:
            print(f"Warning: Failed to delete vectors from Qdrant: {e}")
            
    # Run the Qdrant deletion in a background thread so it doesn't block FastAPI
    await asyncio.to_thread(delete_qdrant_vectors)
    
    return {"message": f"Repository {repo_id} deleted successfully from PostgreSQL and Qdrant"}

@router.post("/{repo_id}/search")
async def search_repository(repo_id: int, search_data: SearchQuery):
    """Searches the repository for relevant code chunks based on a natural language query."""
    try:
        results = await search_codebase(repo_id, search_data.query, search_data.limit)
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")