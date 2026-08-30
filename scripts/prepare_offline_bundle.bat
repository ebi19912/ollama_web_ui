@echo off
REM =============================================================================
REM Air-Gapped / Offline Deployment Bundle Preparer (Windows Batch)
REM Run this script on an INTERNET-CONNECTED machine to prepare the offline package.
REM =============================================================================

echo =======================================================
echo Preparing Offline Bundle for Ollama Web UI Microservices
echo =======================================================

set BUNDLE_DIR=offline_bundle
set IMAGE_TAR=%BUNDLE_DIR%\docker_images.tar

if not exist "%BUNDLE_DIR%" mkdir "%BUNDLE_DIR%"
if not exist "%BUNDLE_DIR%\models" mkdir "%BUNDLE_DIR%\models"

echo [1/4] Pulling base Docker images...
docker pull ollama/ollama:latest
docker pull nginx:latest
docker pull python:3.11-slim

echo [2/4] Building microservice images...
docker build -t ollama_web_ui-auth_service:latest ./auth_service
docker build -t ollama_web_ui-chat_service:latest ./chat_service
docker build -t ollama_web_ui-admin_service:latest ./admin_service

echo [3/4] Saving all Docker images into %IMAGE_TAR%...
docker save -o "%IMAGE_TAR%" ollama/ollama:latest nginx:latest python:3.11-slim ollama_web_ui-auth_service:latest ollama_web_ui-chat_service:latest ollama_web_ui-admin_service:latest

echo [4/4] Copying project files...
xcopy /E /I /Y frontend "%BUNDLE_DIR%\frontend"
xcopy /E /I /Y nginx "%BUNDLE_DIR%\nginx"
xcopy /E /I /Y scripts "%BUNDLE_DIR%\scripts"
copy /Y docker-compose.yml "%BUNDLE_DIR%\"
copy /Y .env.example "%BUNDLE_DIR%\.env"
copy /Y README.md "%BUNDLE_DIR%\"

echo =======================================================
echo Offline bundle successfully prepared in '.\%BUNDLE_DIR%'!
echo.
echo Next steps:
echo 1. Transfer the '%BUNDLE_DIR%' folder to your offline server (via USB, Flash Drive, etc.).
echo 2. On the offline server, open terminal/command prompt in the folder and run:
echo    scripts\deploy_offline.bat
echo =======================================================
pause
