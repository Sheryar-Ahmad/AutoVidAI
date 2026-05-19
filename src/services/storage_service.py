FILES = {}

def upload_file(filename: str, content: str):
    FILES[filename] = content
    return {"status": "stored", "filename": filename}

def list_files(limit: int = 10, offset: int = 0):
    files = list(FILES.keys())[offset:offset+limit]
    return {"total": len(FILES), "limit": limit, "offset": offset, "files": files}

def download_file(filename: str):
    if filename in FILES:
        return {"filename": filename, "content": FILES[filename]}
    return {"detail": "File not found"}

def delete_file(filename: str):
    if filename in FILES:
        del FILES[filename]
        return {"status": "deleted", "filename": filename}
    return {"detail": "File not found in metadata"}
