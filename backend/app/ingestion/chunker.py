def prepare_chunks_for_embedding(file_path: str, repo_id: int, parsed_chunks: list[dict]) -> list[dict]:
    """
    Takes the parsed AST chunks, appends context headers, and prepares 
    the metadata payload for the Qdrant vector database.
    """
    prepared_chunks = []
    
    for chunk in parsed_chunks:
        # 1. Create a descriptive context header for the AI
        context_header = f"File: {file_path} | Type: {chunk['type']} | Lines: {chunk['start_line']}-{chunk['end_line']}\n\n"
        
        # 2. Combine the header with the actual source code
        full_text = context_header + chunk['content']
        
        # 3. Build the exact payload schema we defined for Qdrant
        payload = {
            "repository_id": repo_id,
            "file_path": file_path,
            "symbol_type": chunk['type'],
            "start_line": chunk['start_line'],
            "end_line": chunk['end_line'],
            "code_content": full_text
        }
        
        prepared_chunks.append({
            "text": full_text,
            "metadata": payload
        })
        
    return prepared_chunks