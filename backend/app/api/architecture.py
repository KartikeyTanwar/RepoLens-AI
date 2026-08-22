from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database.connection import get_db
from app.database.models import Dependency

router = APIRouter()

@router.get("/{repo_id}/graph")
async def get_architecture_graph(repo_id: int, db: AsyncSession = Depends(get_db)):
    """Generates a Mermaid.js dependency graph for the repository."""
    result = await db.execute(select(Dependency).where(Dependency.repository_id == repo_id))
    dependencies = result.scalars().all()
    
    if not dependencies:
        return {"mermaid_graph": "graph TD;\n  A[No dependencies found] --> B[Check indexing];"}
        
    mermaid_lines = ["graph LR;"]
    
    for dep in dependencies[:100]:  # Keeping your 100-node limit
        # 1. Clean the display labels so double-quotes don't break the Mermaid syntax
        source_label = str(dep.source_symbol).replace('"', "'").strip()
        target_label = str(dep.target_symbol).replace('"', "'").strip()
        
        # 2. Use Python's hash() to generate strictly numeric, Mermaid-safe Node IDs
        source_id = f"node_{abs(hash(source_label))}"
        target_id = f"node_{abs(hash(target_label))}"
        
        rel_type = str(dep.relationship_type).replace('"', "'")
        
        # 3. Format using safe IDs and bracketed labels: NodeID["Label Text"]
        mermaid_lines.append(f'  {source_id}["{source_label}"] -->|{rel_type}| {target_id}["{target_label}"];')
        
    return {"mermaid_graph": "\n".join(mermaid_lines)}