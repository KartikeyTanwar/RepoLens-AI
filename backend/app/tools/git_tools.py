import os
from git import Repo
from langchain_core.tools import tool

# The base directory where we clone repositories during Phase 1
REPO_DIR = os.path.join(os.getcwd(), "cloned_repos")

@tool
def get_recent_commits(owner: str, repo_name: str, limit: int = 5) -> str:
    """Gets the most recent commit history, including the author, message, and files changed."""
    try:
        repo_path = os.path.join(REPO_DIR, owner, repo_name)
        if not os.path.exists(repo_path):
            return "Repository not found locally."
            
        repo = Repo(repo_path)
        commits = list(repo.iter_commits(max_count=limit))
        
        output = [f"Recent {limit} commits for {owner}/{repo_name}:"]
        for c in commits:
            # Clean up the commit message
            msg_summary = c.message.strip().split('\n')[0]
            
            # Extract the actual files that were modified in this commit
            changed_files = list(c.stats.files.keys())[:3] # Limit to 3 files so we don't overwhelm the LLM's context window
            files_str = f" [Modified: {', '.join(changed_files)}]" if changed_files else ""
            
            # Format the output string with the SHAs, authors, messages, and files
            output.append(f"- {c.hexsha[:7]} | {c.author.name} | {msg_summary}{files_str}")
            
        return "\n".join(output)
    except Exception as e:
        return f"Failed to retrieve commits: {str(e)}"

    
@tool
def get_contributors(owner: str, repo_name: str) -> str:
    """Gets a list of top contributors for the repository based on commit counts."""
    try:
        repo_path = os.path.join(REPO_DIR, owner, repo_name)
        if not os.path.exists(repo_path):
            return "Repository not found locally."
            
        repo = Repo(repo_path)
        authors = {}
        
        # Scan the last 500 commits to aggregate top contributors
        for c in repo.iter_commits(max_count=500):
            authors[c.author.name] = authors.get(c.author.name, 0) + 1
            
        # Sort by commit count descending
        sorted_authors = sorted(authors.items(), key=lambda x: x[1], reverse=True)
        
        output = [f"Top contributors for {owner}/{repo_name} (last 500 commits):"]
        for name, count in sorted_authors[:10]:
            output.append(f"- {name}: {count} commits")
            
        return "\n".join(output)
    except Exception as e:
        return f"Failed to retrieve contributors: {str(e)}"