import os
import shutil
import stat # <--- NEW IMPORT
import asyncio
import subprocess
from urllib.parse import urlparse

# Directory to temporarily store the cloned repositories
REPO_DIR = os.path.join(os.getcwd(), "cloned_repos")

def remove_readonly(func, path, exc_info):
    """Error handler for shutil.rmtree to forcefully remove read-only Git files."""
    os.chmod(path, stat.S_IWRITE)
    func(path)

def validate_github_url(url: str) -> bool:
    """Ensures the URL is a valid GitHub repository link."""
    parsed = urlparse(url)
    parts = parsed.path.strip("/").split("/")
    return parsed.netloc == "github.com" and len(parts) == 2

def _run_git_clone_sync(command: list[str]) -> tuple[int, str]:
    """Runs the git command synchronously and returns the status and error output."""
    
    # Copy current environment variables and disable Git prompts
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    
    result = subprocess.run(
        command, 
        capture_output=True, 
        text=True, 
        env=env # <--- Pass the modified environment
    )
    return result.returncode, result.stderr

async def clone_repository(github_url: str) -> str:
    """Clones a GitHub repository asynchronously and returns the local path."""
    if not validate_github_url(github_url):
        raise ValueError("Invalid GitHub URL. Must be in format: https://github.com/owner/repo")
    
    # Extract owner and repository name
    path_parts = urlparse(github_url).path.strip("/").split("/")
    owner, repo_name = path_parts[0], path_parts[1]
    
    target_dir = os.path.join(REPO_DIR, owner, repo_name)
    
    # FIX: Pass the remove_readonly error handler to bypass Windows PermissionErrors
    if os.path.exists(target_dir):
        shutil.rmtree(target_dir, onerror=remove_readonly)
        
    os.makedirs(target_dir, exist_ok=True)
    
    # Use shallow clone (--depth 1) to speed up ingestion
    command = ["git", "clone", github_url, target_dir]
    
    returncode, stderr = await asyncio.to_thread(_run_git_clone_sync, command)
    
    if returncode != 0:
        raise Exception(f"Git clone failed: {stderr}")
        
    return target_dir