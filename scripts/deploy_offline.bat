@echo off
REM =============================================================================
REM Offline / Air-Gapped Server Deployer (Windows Batch)
REM Run this script on the OFFLINE SERVER inside the bundle directory.
REM =============================================================================

echo =======================================================
echo Deploying Ollama Web UI Microservices on Offline Server
echo =======================================================

REM 1. Load Docker Images from Tar archive if present
if exist "docker_images.tar" (
    echo [1/3] Loading Docker images from 'docker_images.tar'...
    docker load -i docker_images.tar
) else (
    echo [1/3] 'docker_images.tar' not found in current folder. Using local Docker daemon...
)

REM 2. Setup .env file
if not exist ".env" (
    if exist ".env.example" (
        echo [2/3] Creating .env from .env.example...
        copy /Y .env.example .env
    )
)

if not exist "auth_data" mkdir "auth_data"
if not exist "chat_data" mkdir "chat_data"
if not exist "shared_models" mkdir "shared_models"

REM 3. Start containers
echo [3/3] Launching microservices stack with Docker Compose...
docker-compose up -d

echo =======================================================
echo Ollama Web UI is now running!
echo.
echo Access the Web UI in your browser:
echo    http://localhost or http://^<SERVER-IP^>
echo.
echo Quick Start Guide:
echo 1. Register your first account (automatically becomes ADMIN).
echo 2. Go to the Admin Panel (http://localhost/admin.html).
echo 3. Upload your .gguf model files or create models via Modelfile Studio.
echo 4. Start chatting in the user interface!
echo =======================================================
pause
