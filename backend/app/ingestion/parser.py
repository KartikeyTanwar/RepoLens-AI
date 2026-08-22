import os
from tree_sitter_languages import get_parser

# Map our detected languages to Tree-sitter's internal language names
LANGUAGE_MAP = {
    "Python": "python",
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "Java": "java",
    "C++": "cpp",
    "Go": "go",
    "Rust": "rust"
}

# The node types we want to extract across different programming languages
TARGET_NODE_TYPES = {
    "function_definition", "class_definition", "method_definition", # Python, C++
    "function_declaration", "method_declaration", "class_declaration" # JS, TS, Java, Go
}

# ==========================================
# PHASE 2: AST CHUNKING (DO NOT MODIFY)
# ==========================================
def parse_code_file(file_path: str, language_name: str) -> list[dict]:
    """Parses a code file and extracts functions and classes as chunks."""
    
    if language_name not in LANGUAGE_MAP:
        return [] 

    ts_lang = LANGUAGE_MAP[language_name]
    parser = get_parser(ts_lang)

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source_code = f.read()
    except Exception as e:
        print(f"Skipping {file_path} due to read error: {e}")
        return []
        
    tree = parser.parse(bytes(source_code, "utf8"))
    chunks = []
    
    def traverse_tree(node):
        if node.type in TARGET_NODE_TYPES:
            chunk_text = source_code[node.start_byte:node.end_byte]
            chunks.append({
                "type": node.type,
                "start_line": node.start_point[0] + 1, 
                "end_line": node.end_point[0] + 1,
                "content": chunk_text
            })
            
        for child in node.children:
            traverse_tree(child)
            
    traverse_tree(tree.root_node)
    return chunks

# ==========================================
# PHASE 5: ARCHITECTURE EXTRACTION (NEW)
# ==========================================
def extract_dependencies(file_path: str, language_name: str) -> list[dict]:
    """Parses a code file specifically to extract import relationships for the Architecture Graph."""
    
    if language_name not in LANGUAGE_MAP:
        return []

    ts_lang = LANGUAGE_MAP[language_name]
    parser = get_parser(ts_lang)

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source_code = f.read()
    except Exception as e:
        print(f"Skipping dependencies for {file_path}: {e}")
        return []
        
    tree = parser.parse(bytes(source_code, "utf8"))
    dependencies = []
    
    def traverse_tree(node):
        # Extract Dependencies (Imports / Requires)
        if node.type in ["import_statement", "import_from_statement", "lexical_declaration"]:
            dep_text = source_code[node.start_byte:node.end_byte]
            
            # Simple heuristic to grab import targets
            if "import" in dep_text or "require" in dep_text:
                dependencies.append({
                    "source": os.path.basename(file_path),
                    "target": dep_text[:50].replace("\n", "").strip(), # Clean string for Mermaid UI
                    "type": "import"
                })

        for child in node.children:
            traverse_tree(child)

    traverse_tree(tree.root_node)
    return dependencies