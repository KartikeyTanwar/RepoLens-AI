from collections import Counter

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.connection import get_db
from app.database.models import Repository, File, Dependency
from app.agent.onboarding_graph import onboarding_app

router = APIRouter()


def _build_file_structure_summary(files: list[File]) -> str:
    """Deterministic summary of language mix and top-level directories — no LLM involved."""
    if not files:
        return "No files have been indexed for this repository yet."

    language_counts = Counter(f.language for f in files)
    directory_counts = Counter()

    for f in files:
        parts = f.path.replace("\\", "/").split("/")
        top_level = parts[0] if len(parts) > 1 else "(root)"
        directory_counts[top_level] += 1

    lines = [f"Total files indexed: {len(files)}"]
    lines.append("Language breakdown: " + ", ".join(
        f"{lang} ({count})" for lang, count in language_counts.most_common()
    ))
    lines.append("Top-level directories: " + ", ".join(
        f"{directory} ({count} files)" for directory, count in directory_counts.most_common(10)
    ))

    return "\n".join(lines)


def _build_dependency_summary(dependencies: list[Dependency]) -> str:
    """Surfaces the most-referenced symbols as a proxy for key/central modules."""
    if not dependencies:
        return "No dependency data has been extracted for this repository yet."

    target_counts = Counter(d.target_symbol for d in dependencies)

    lines = [f"Total import relationships extracted: {len(dependencies)}"]
    lines.append("Most-referenced symbols (potential key modules):")
    for target, count in target_counts.most_common(10):
        lines.append(f"  - {target} (referenced {count}x)")

    return "\n".join(lines)


@router.post("/{repo_id}/guide")
async def generate_onboarding_guide(repo_id: int, db: AsyncSession = Depends(get_db)):
    """Generates a grounded, high-level onboarding guide for a repository."""
    repo_result = await db.execute(select(Repository).where(Repository.id == repo_id))
    repo = repo_result.scalars().first()

    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    if repo.indexing_status != "ready":
        raise HTTPException(
            status_code=409,
            detail=f"Repository is not ready yet (status: {repo.indexing_status})",
        )

    files_result = await db.execute(select(File).where(File.repository_id == repo_id))
    files = files_result.scalars().all()

    deps_result = await db.execute(select(Dependency).where(Dependency.repository_id == repo_id))
    dependencies = deps_result.scalars().all()

    initial_state = {
        "repo_id": repo_id,
        "owner": repo.owner,
        "repo_name": repo.name,
        "file_structure_summary": _build_file_structure_summary(files),
        "dependency_summary": _build_dependency_summary(dependencies),
        "topic_evidence": {},
        "commit_summary": "",
        "contributor_summary": "",
        "final_guide": "",
    }

    try:
        final_state = await onboarding_app.ainvoke(initial_state)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Onboarding guide generation failed: {str(e)}")

    return {"guide": final_state["final_guide"]}