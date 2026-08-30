import os
import json
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form, Request, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict
import httpx
import aiofiles
import psutil

# -- Configuration --
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api")
AUTH_SERVICE_URL = os.environ.get("AUTH_SERVICE_URL", "http://127.0.0.1:8001")
MODELS_DIR = "/shared_models"

os.makedirs(MODELS_DIR, exist_ok=True)

# -- Pydantic Models --
class ModelCreate(BaseModel):
    model_name: str
    modelfile_content: str

class UserRoleUpdate(BaseModel):
    role: str

# -- Helper Functions --
async def verify_admin(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(f"{AUTH_SERVICE_URL}/verify_admin", headers={"Authorization": authorization})
            if resp.status_code != 200:
                raise HTTPException(status_code=403, detail="Admin privileges required")
            return resp.json()
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Auth Service Unavailable")

def format_bytes(size: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"

# -- FastAPI App --
app = FastAPI(title="Admin Service", version="2.0.0")

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "admin_service"}

@app.get("/stats")
async def get_system_stats(admin_info: dict = Depends(verify_admin)):
    """Retrieve system CPU, Memory, Disk, and Ollama status."""
    # CPU & RAM
    cpu_percent = psutil.cpu_percent(interval=0.1)
    cpu_count = psutil.cpu_count(logical=True)
    memory = psutil.virtual_memory()
    
    # Disk Usage for models directory
    disk = psutil.disk_usage(MODELS_DIR if os.path.exists(MODELS_DIR) else "/")
    
    # Check Ollama Status & Running models
    ollama_online = False
    ollama_version = "Unknown"
    running_models = []
    
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            # Check version
            ver_resp = await client.get(f"{OLLAMA_URL.replace('/api', '')}/api/version")
            if ver_resp.status_code == 200:
                ollama_online = True
                ollama_version = ver_resp.json().get("version", "running")
            else:
                ver_resp = await client.get(f"{OLLAMA_URL}/tags")
                if ver_resp.status_code == 200:
                    ollama_online = True
                    ollama_version = "online"

            # Check running models (ps)
            ps_resp = await client.get(f"{OLLAMA_URL}/ps")
            if ps_resp.status_code == 200:
                running_models = ps_resp.json().get("models", [])
        except Exception:
            ollama_online = False

    return {
        "cpu": {
            "percent": cpu_percent,
            "cores": cpu_count
        },
        "memory": {
            "total": memory.total,
            "total_formatted": format_bytes(memory.total),
            "used": memory.used,
            "used_formatted": format_bytes(memory.used),
            "free": memory.available,
            "free_formatted": format_bytes(memory.available),
            "percent": memory.percent
        },
        "disk": {
            "total": disk.total,
            "total_formatted": format_bytes(disk.total),
            "used": disk.used,
            "used_formatted": format_bytes(disk.used),
            "free": disk.free,
            "free_formatted": format_bytes(disk.free),
            "percent": disk.percent
        },
        "ollama": {
            "online": ollama_online,
            "version": ollama_version,
            "running_models": running_models
        }
    }

@app.post("/upload_model")
async def upload_model(file: UploadFile = File(...), admin_info: dict = Depends(verify_admin)):
    """Upload a .gguf or bin model file to /shared_models directory."""
    if not (file.filename.endswith(".gguf") or file.filename.endswith(".bin")):
        raise HTTPException(status_code=400, detail="Only .gguf or .bin model files are allowed")

    safe_filename = os.path.basename(file.filename)
    file_path = os.path.join(MODELS_DIR, safe_filename)

    total_bytes = 0
    try:
        async with aiofiles.open(file_path, 'wb') as out_file:
            while content := await file.read(1024 * 1024 * 10):  # 10MB chunk
                await out_file.write(content)
                total_bytes += len(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")

    return {
        "status": "success",
        "filename": safe_filename,
        "path": file_path,
        "size_bytes": total_bytes,
        "size_formatted": format_bytes(total_bytes)
    }

@app.get("/uploaded_files")
async def list_uploaded_files(admin_info: dict = Depends(verify_admin)):
    """List all raw .gguf / .bin files stored in /shared_models."""
    try:
        files = []
        if os.path.exists(MODELS_DIR):
            for f in os.listdir(MODELS_DIR):
                full_path = os.path.join(MODELS_DIR, f)
                if os.path.isfile(full_path) and (f.endswith(".gguf") or f.endswith(".bin")):
                    stat = os.stat(full_path)
                    files.append({
                        "filename": f,
                        "path": f"/shared_models/{f}",
                        "size_bytes": stat.st_size,
                        "size_formatted": format_bytes(stat.st_size),
                        "modified": datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                    })
        # Sort by latest modified
        files.sort(key=lambda x: x["modified"], reverse=True)
        return {"files": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing files: {str(e)}")

@app.delete("/uploaded_files/{filename}")
async def delete_uploaded_file(filename: str, admin_info: dict = Depends(verify_admin)):
    """Delete a raw model file from /shared_models."""
    safe_filename = os.path.basename(filename)
    file_path = os.path.join(MODELS_DIR, safe_filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    try:
        os.remove(file_path)
        return {"status": "success", "message": f"File {safe_filename} deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete file: {str(e)}")

@app.post("/create_model")
async def create_model(data: ModelCreate, admin_info: dict = Depends(verify_admin)):
    """Create an Ollama model from Modelfile content."""
    clean_name = data.model_name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Model name is required")
    if not data.modelfile_content.strip():
        raise HTTPException(status_code=400, detail="Modelfile content is required")

    payload = {
        "name": clean_name,
        "modelfile": data.modelfile_content,
        "stream": False
    }

    async with httpx.AsyncClient(timeout=1200.0) as client:
        try:
            resp = await client.post(f"{OLLAMA_URL}/create", json=payload)
            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=f"Ollama error: {resp.text}")
            return {"status": "success", "message": f"Model '{clean_name}' created successfully in Ollama"}
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="Model creation timed out. Check Ollama logs.")
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"Error connecting to Ollama: {str(e)}")

@app.get("/ollama_models")
async def list_ollama_models(admin_info: dict = Depends(verify_admin)):
    """Get all installed Ollama models with metadata."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.get(f"{OLLAMA_URL}/tags")
            if resp.status_code != 200:
                return {"models": []}
            
            data = resp.json()
            models = data.get("models", [])
            
            # Format size and metadata
            for m in models:
                size = m.get("size", 0)
                m["size_formatted"] = format_bytes(size)
                # Parse date if available
                mod_time = m.get("modified_at", "")
                if mod_time:
                    try:
                        m["modified_formatted"] = mod_time[:19].replace("T", " ")
                    except Exception:
                        m["modified_formatted"] = mod_time

            return {"models": models}
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Error connecting to Ollama")

@app.delete("/delete_model/{model_name}")
async def delete_model(model_name: str, admin_info: dict = Depends(verify_admin)):
    """Delete an installed model from Ollama."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.request("DELETE", f"{OLLAMA_URL}/delete", json={"name": model_name})
            if resp.status_code in [200, 204]:
                return {"status": "success", "message": f"Model '{model_name}' removed from Ollama"}
            raise HTTPException(status_code=resp.status_code, detail=f"Ollama error: {resp.text}")
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"Error connecting to Ollama: {str(e)}")

# User Management Endpoints (Admin Proxy to Auth Service)
@app.get("/users")
async def list_users(authorization: str = Header(None), admin_info: dict = Depends(verify_admin)):
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(f"{AUTH_SERVICE_URL}/users", headers={"Authorization": authorization})
            if resp.status_code == 200:
                return resp.json()
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Auth Service Unavailable")

@app.put("/users/{username}/role")
async def update_user_role(username: str, data: UserRoleUpdate, authorization: str = Header(None), admin_info: dict = Depends(verify_admin)):
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.put(f"{AUTH_SERVICE_URL}/users/{username}/role", json=data.dict(), headers={"Authorization": authorization})
            if resp.status_code == 200:
                return resp.json()
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Auth Service Unavailable")

@app.delete("/users/{username}")
async def delete_user(username: str, authorization: str = Header(None), admin_info: dict = Depends(verify_admin)):
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.delete(f"{AUTH_SERVICE_URL}/users/{username}", headers={"Authorization": authorization})
            if resp.status_code == 200:
                return resp.json()
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Auth Service Unavailable")
