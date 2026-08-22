import os

# Ignore directories based on our architecture rules
IGNORE_DIRS = {
    ".git", "node_modules", "venv", ".venv", "__pycache__", 
    "dist", "build", "target", "coverage"
}

# Prioritize these source code and documentation extensions
SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", 
    ".cpp", ".h", ".go", ".rs", ".md", ".yaml", 
    ".yml", ".json", ".toml", ".sql"
}

def get_language_from_extension(ext: str) -> str:
    """Deterministic language detection based on file extension."""
    mapping = {
        ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
        ".tsx": "TypeScript", ".jsx": "JavaScript", ".java": "Java",
        ".cpp": "C++", ".h": "C++", ".go": "Go", ".rs": "Rust",
        ".md": "Markdown", ".yaml": "YAML", ".yml": "YAML",
        ".json": "JSON", ".toml": "TOML", ".sql": "SQL"
    }
    return mapping.get(ext, "Unknown")

def scan_directory(base_path: str) -> list[dict]:
    """Walks the directory tree, filters files, and extracts metadata."""
    valid_files = []
    
    for root, dirs, files in os.walk(base_path):
        # Modify the 'dirs' list in-place to prevent os.walk from entering ignored directories
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            
            # Only process supported extensions
            if ext in SUPPORTED_EXTENSIONS:
                file_path = os.path.join(root, file)
                # Calculate relative path (e.g., 'app/main.py') for database storage
                rel_path = os.path.relpath(file_path, base_path)
                
                valid_files.append({
                    "path": rel_path,
                    "absolute_path": file_path,
                    "language": get_language_from_extension(ext),
                    "size": os.path.getsize(file_path)
                })
                
    return valid_files