#!/bin/bash
# =============================================================================
# Air-Gapped / Offline Deployment Bundle Preparer (Linux / macOS)
# Run this script on an INTERNET-CONNECTED machine to prepare the offline package.
# =============================================================================

set -e

BUNDLE_DIR="offline_bundle"
IMAGE_TAR="$BUNDLE_DIR/docker_images.tar"

echo "======================================================="
echo "🚀 Preparing Offline Bundle for Ollama Web UI Microservices"
echo "======================================================="

# Create output directories
mkdir -p "$BUNDLE_DIR"
mkdir -p "$BUNDLE_DIR/models"

# 1. Pull base docker images
echo "📥 1/4 Pulling base Docker images..."
docker pull ollama/ollama:latest
docker pull nginx:latest
docker pull python:3.11-slim

# 2. Build local microservice images
echo "🔨 2/4 Building microservice images..."
docker build -t ollama_web_ui-auth_service:latest ./auth_service
docker build -t ollama_web_ui-chat_service:latest ./chat_service
docker build -t ollama_web_ui-admin_service:latest ./admin_service

# 3. Export all Docker images to a single archive
echo "💾 3/4 Saving all Docker images into $IMAGE_TAR (this may take a few minutes)..."
docker save -o "$IMAGE_TAR" \
    ollama/ollama:latest \
    nginx:latest \
    python:3.11-slim \
    ollama_web_ui-auth_service:latest \
    ollama_web_ui-chat_service:latest \
    ollama_web_ui-admin_service:latest

# 4. Copy necessary project files into the bundle
echo "📦 4/4 Copying application files..."
cp -r frontend "$BUNDLE_DIR/"
cp -r nginx "$BUNDLE_DIR/"
cp -r scripts "$BUNDLE_DIR/"
cp docker-compose.yml "$BUNDLE_DIR/"
cp .env.example "$BUNDLE_DIR/.env"
cp README.md "$BUNDLE_DIR/"

echo "======================================================="
echo "✅ Offline bundle successfully prepared in './$BUNDLE_DIR'!"
echo ""
echo "Next steps:"
echo "1. (Optional) Run './scripts/download_sample_models.sh' to download sample GGUFs into '$BUNDLE_DIR/models/'."
echo "2. Transfer the '$BUNDLE_DIR' directory to your offline server (via USB, SCP, etc.)."
echo "3. On the offline server, enter the folder and run: bash scripts/deploy_offline.sh"
echo "======================================================="
