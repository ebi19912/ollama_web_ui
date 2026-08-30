@echo off
REM =============================================================================
REM Sample GGUF Model Downloader for Windows (Run on an INTERNET-CONNECTED PC)
REM =============================================================================

set MODELS_DIR=offline_bundle\models
if not exist "%MODELS_DIR%" mkdir "%MODELS_DIR%"

echo =======================================================
echo Open-Source LLM Model Downloader for Offline Servers
echo =======================================================
echo Select models to download into '%MODELS_DIR%':
echo 1) Qwen 2.5 7B Instruct (Q4_K_M ~4.7GB) - [Recommended: Top Reasoning ^& Persian Support]
echo 2) Llama 3.2 3B Instruct (Q4_K_M ~2.0GB) - [Fast ^& Lightweight for CPUs]
echo 3) DeepSeek-R1 Distill Qwen 7B (Q4_K_M ~4.7GB) - [Exceptional Math ^& Code Reasoning]
echo =======================================================

set /p choice="Enter choice [1-3]: "

if "%choice%"=="1" (
    echo Downloading Qwen 2.5 7B Instruct GGUF...
    curl -L -C - -o "%MODELS_DIR%\qwen2.5-7b-instruct-q4_k_m.gguf" "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m.gguf"
) else if "%choice%"=="2" (
    echo Downloading Llama 3.2 3B Instruct GGUF...
    curl -L -C - -o "%MODELS_DIR%\llama-3.2-3b-instruct-q4_k_m.gguf" "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf"
) else if "%choice%"=="3" (
    echo Downloading DeepSeek-R1 Distill Qwen 7B GGUF...
    curl -L -C - -o "%MODELS_DIR%\deepseek-r1-distill-qwen-7b-q4_k_m.gguf" "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf"
) else (
    echo Invalid choice.
)

echo =======================================================
echo Done! Files saved in '%MODELS_DIR%'.
echo =======================================================
pause
