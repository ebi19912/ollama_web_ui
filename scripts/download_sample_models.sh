#!/bin/bash
# =============================================================================
# Sample GGUF Model Downloader (Run on an INTERNET-CONNECTED PC)
# =============================================================================

set -e

MODELS_DIR="offline_bundle/models"
mkdir -p "$MODELS_DIR"

echo "======================================================="
echo "📥 Open-Source LLM Model Downloader for Offline Servers"
echo "======================================================="
echo "Select models to download into '$MODELS_DIR':"
echo "1) Qwen 2.5 7B Instruct (Q4_K_M ~4.7GB) - [Recommended: Top Reasoning & Persian Support]"
echo "2) Llama 3.2 3B Instruct (Q4_K_M ~2.0GB) - [Fast & Lightweight for CPUs]"
echo "3) DeepSeek-R1 Distill Qwen 7B (Q4_K_M ~4.7GB) - [Exceptional Math & Code Reasoning]"
echo "4) All of the above"
echo "======================================================="

read -p "Enter choice [1-4]: " choice

download_file() {
    local url=$1
    local output_file=$2
    echo "Downloading $output_file..."
    if command -v curl &> /dev/null; then
        curl -L -C - -o "$output_file" "$url"
    elif command -v wget &> /dev/null; then
        wget -c -O "$output_file" "$url"
    else
        echo "Error: Neither curl nor wget was found."
        exit 1
    fi
}

case $choice in
    1)
        download_file "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m.gguf" "$MODELS_DIR/qwen2.5-7b-instruct-q4_k_m.gguf"
        ;;
    2)
        download_file "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf" "$MODELS_DIR/llama-3.2-3b-instruct-q4_k_m.gguf"
        ;;
    3)
        download_file "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf" "$MODELS_DIR/deepseek-r1-distill-qwen-7b-q4_k_m.gguf"
        ;;
    4)
        download_file "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m.gguf" "$MODELS_DIR/qwen2.5-7b-instruct-q4_k_m.gguf"
        download_file "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf" "$MODELS_DIR/llama-3.2-3b-instruct-q4_k_m.gguf"
        download_file "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf" "$MODELS_DIR/deepseek-r1-distill-qwen-7b-q4_k_m.gguf"
        ;;
    *)
        echo "Invalid selection."
        exit 1
        ;;
esac

echo "======================================================="
echo "✅ Download complete! Files saved to '$MODELS_DIR'."
echo "Transfer these .gguf files to your offline server."
echo "======================================================="
