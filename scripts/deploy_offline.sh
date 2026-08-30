#!/bin/bash
# =============================================================================
# Offline / Air-Gapped Server Deployer (Linux)
# Run this script on the OFFLINE SERVER inside the bundle directory.
# =============================================================================

set -e

echo "======================================================="
echo "🚀 Starting Offline Deployment of Ollama Web UI Microservices"
echo "======================================================="

# 1. Check Docker and Docker Compose
if ! command -v docker &> /dev/null; then
    echo "❌ Error: Docker is not installed or not in PATH."
    exit 1
fi

# 2. Load Docker Images from Tar archive if present
if [ -f "docker_images.tar" ]; then
    echo "📥 Loading Docker images from 'docker_images.tar'..."
    docker load -i docker_images.tar
elif [ -f "../offline_bundle/docker_images.tar" ]; then
    echo "📥 Loading Docker images from '../offline_bundle/docker_images.tar'..."
    docker load -i ../offline_bundle/docker_images.tar
else
    echo "ℹ️ 'docker_images.tar' not found in current directory. Checking existing local Docker images..."
fi

# 3. Setup .env file
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo "📝 Creating .env from .env.example..."
        cp .env.example .env
    fi
fi

# 4. Create persistent volume folders if needed
mkdir -p auth_data chat_data shared_models

# 5. Start containers
echo "🚀 Launching microservices stack with Docker Compose..."
if command -v docker-compose &> /dev/null; then
    docker-compose up -d
else
    docker compose up -d
fi

echo "======================================================="
echo "✅ Ollama Web UI is now running!"
echo ""
echo "🌐 Access the Web UI in your browser:"
echo "   http://localhost or http://<SERVER-IP>"
echo ""
echo "📌 Quick Start Guide:"
echo "   1. Register your first account (automatically becomes ADMIN)."
echo "   2. Go to the Admin Panel (http://localhost/admin.html)."
echo "   3. Upload your .gguf model files or create models via Modelfile Studio."
echo "   4. Start chatting in the user interface!"
echo "======================================================="
