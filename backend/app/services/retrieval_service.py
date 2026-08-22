import os
import asyncio
from qdrant_client import QdrantClient
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
from langchain_google_genai import GoogleGenerativeAIEmbeddings

# Initialize Qdrant Client
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
qdrant_client = QdrantClient(url=QDRANT_URL)
COLLECTION_NAME = "repository_code"

# Initialize Gemini Embeddings (Must be the exact same model used for indexing!)
embeddings_model = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001",
    google_api_key=os.getenv("GOOGLE_API_KEY")
)

async def search_codebase(repo_id: int, query: str, limit: int = 5) -> list[dict]:
    """Converts a user's text query to a vector and searches Qdrant for matching code."""
    
    # 1. Embed the user's natural language question
    query_vector = await asyncio.to_thread(embeddings_model.embed_query, query)
    
    # 2. Search Qdrant using the NEW query_points API
    search_response = await asyncio.to_thread(
        qdrant_client.query_points,               # <--- FIX 1: New method name
        collection_name=COLLECTION_NAME,
        query=query_vector,                       # <--- FIX 2: Argument changed to "query="
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="repository_id",
                    match=MatchValue(value=repo_id)
                )
            ]
        ),
        limit=limit 
    )
    
    # 3. Format the raw Qdrant results into a clean dictionary
    formatted_results = []
    
    # FIX 3: Unwrap the .points array from the new response object
    for hit in search_response.points:            
        formatted_results.append({
            "similarity_score": hit.score,
            "file_path": hit.payload.get("file_path"),
            "symbol_type": hit.payload.get("symbol_type"),
            "start_line": hit.payload.get("start_line"),
            "end_line": hit.payload.get("end_line"),
            "code_content": hit.payload.get("code_content", "")
        })
        
    return formatted_results