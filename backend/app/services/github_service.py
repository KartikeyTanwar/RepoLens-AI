import os
import asyncio
import traceback
from functools import lru_cache
from urllib.parse import urlparse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.models import Repository, File, Dependency
from app.ingestion.clone import clone_repository, validate_github_url
from app.ingestion.scanner import scan_directory

from app.ingestion.parser import parse_code_file, extract_dependencies
from app.ingestion.chunker import prepare_chunks_for_embedding
from app.ingestion.indexer import index_chunks

# --- Phase 7: bounds how many files are parsed/analyzed concurrently ---
# Parsing and dependency extraction are CPU-bound and run in threads, so this caps
# thread-pool usage on very large repos rather than firing hundreds at once.
PARSE_CONCURRENCY = int(os.getenv("PARSE_CONCURRENCY", "8"))

# 1. Synchronous Cache
@lru_cache(maxsize=100)
def extract_owner_and_repo(github_url: str) -> tuple[str, str]:
    parsed = urlparse(github_url)
    parts = parsed.path.strip("/").split("/")
    return parts[0], parts[1]

# 2. Asynchronous In-Memory Cache
_repo_exists_cache = {}

def clear_repo_cache(github_url: str):
    """Removes a repository from the in-memory cache if it exists."""
    if github_url in _repo_exists_cache:
        del _repo_exists_cache[github_url]

async def check_repo_exists(db: AsyncSession, github_url: str) -> Repository | None:
    if github_url in _repo_exists_cache:
        return _repo_exists_cache[github_url]
        
    result = await db.execute(select(Repository).where(Repository.github_url == github_url))
    repo = result.scalars().first()
    
    if repo:
        _repo_exists_cache[github_url] = repo
        
    return repo


async def _parse_and_extract_file(file_data: dict, repo_id: int, semaphore: asyncio.Semaphore):
    """Parses one file for AST chunks and dependencies, bounded by a concurrency semaphore.

    Both calls are pure functions operating only on the file path and language string,
    so they're safe to run concurrently across many files without touching the DB session.
    """
    async with semaphore:
        parsed_chunks = await asyncio.to_thread(
            parse_code_file, file_data["absolute_path"], file_data["language"]
        )
        deps = await asyncio.to_thread(
            extract_dependencies, file_data["absolute_path"], file_data["language"]
        )

    prepared_chunks = []
    if parsed_chunks:
        prepared_chunks = prepare_chunks_for_embedding(
            file_path=file_data["path"],
            repo_id=repo_id,
            parsed_chunks=parsed_chunks,
        )

    dependency_objs = [
        Dependency(
            repository_id=repo_id,
            source_symbol=d["source"],
            target_symbol=d["target"],
            relationship_type=d["type"],
        )
        for d in deps
    ]

    return prepared_chunks, dependency_objs


async def ingest_repository(github_url: str, db: AsyncSession) -> Repository:
    """Orchestrates the ingestion pipeline: Clone, Scan, Parse, Chunk, and Index."""
    if not validate_github_url(github_url):
        raise ValueError("Invalid GitHub URL provided. Must be in format: https://github.com/owner/repo")
        
    existing_repo = await check_repo_exists(db, github_url)
    if existing_repo:
        return existing_repo 
        
    owner, repo_name = extract_owner_and_repo(github_url)
    
    new_repo = Repository(
        github_url=github_url,
        owner=owner,
        name=repo_name,
        indexing_status="indexing"
    )
    db.add(new_repo)
    await db.commit()
    await db.refresh(new_repo)
    
    try:
        # Step 3: Clone and Scan
        local_path = await clone_repository(github_url)
        scanned_files = await asyncio.to_thread(scan_directory, local_path)
        
        # Step 4: Save Files to PostgreSQL
        file_records = []
        for f in scanned_files:
            file_obj = File(
                repository_id=new_repo.id,
                path=f["path"],
                language=f["language"],
                size=f["size"],
                sha="" 
            )
            db.add(file_obj)
            file_records.append((f, file_obj))
            
        await db.commit() # Commit to generate the file IDs

        # ==========================================
        # --- FIX: THE ORM LAZY-LOAD TRAP ---
        # We must save the raw integer ID to a standard Python variable.
        # If we use `new_repo.id` inside the loop, SQLAlchemy will open a new 
        # database transaction which will timeout while Gemini runs!
        # ==========================================
        current_repo_id = new_repo.id 

        # ==========================================
        # --- PHASE 2 & 5 PARSING (Phase 7: now concurrent across files) ---
        # ==========================================
        semaphore = asyncio.Semaphore(PARSE_CONCURRENCY)
        parse_tasks = [
            _parse_and_extract_file(file_data, current_repo_id, semaphore)
            for file_data, _ in file_records
        ]
        results = await asyncio.gather(*parse_tasks)

        all_prepared_chunks = []
        dependencies_to_insert = []
        for prepared_chunks, dependency_objs in results:
            all_prepared_chunks.extend(prepared_chunks)
            dependencies_to_insert.extend(dependency_objs)

        # D. Generate Gemini embeddings and push to Qdrant (concurrent + rate-limited, see indexer.py)
        if all_prepared_chunks:
            await index_chunks(all_prepared_chunks)
            
        # E. Save all the extracted imports to the database
        if dependencies_to_insert:
            db.add_all(dependencies_to_insert)
        # ==========================================

        # Step 5: Mark repository as completely ready
        result = await db.execute(select(Repository).where(Repository.id == current_repo_id))
        fresh_repo = result.scalars().first()
        
        fresh_repo.indexing_status = "ready"
        await db.commit()
        await db.refresh(fresh_repo)
        
        _repo_exists_cache[github_url] = fresh_repo
        
        return fresh_repo
        
    except Exception as e:
        print("\n=== INGESTION ERROR ===")
        traceback.print_exc()
        print("=======================\n")
        
        await db.rollback()
        
        try:
            from sqlalchemy import update
            await db.execute(
                update(Repository)
                .where(Repository.github_url == github_url)
                .values(indexing_status="failed")
            )
            await db.commit()
        except Exception:
            pass 
            
        raise Exception(f"Failed to ingest repository: {repr(e)}")