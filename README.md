# 🚀 Offline Air-Gapped Ollama Web UI & Microservices Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Microservices-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ollama](https://img.shields.io/badge/Ollama-Offline%20LLM-black?logo=ollama&logoColor=white)](https://ollama.com/)
[![Air-Gapped](https://img.shields.io/badge/Network-100%25%20Offline%20Air--Gapped-success)](#-air-gapped--offline-deployment-guide)

An enterprise-grade, **100% offline and air-gapped** AI Chat platform powered by Ollama and microservices architecture. Designed for organizations, universities, healthcare centers, and security-critical environments requiring an on-premise ChatGPT-like experience with zero internet connectivity.

---

## 📑 Table of Contents

- [English Documentation](#-english-documentation)
  - [Key Features](#-key-features)
  - [System Architecture](#-system-architecture)
  - [Microservices Overview](#-microservices-overview)
  - [Air-Gapped / Offline Deployment Guide](#-air-gapped--offline-deployment-guide)
  - [Standard / Development Quick Start](#-standard--development-quick-start)
  - [NVIDIA GPU Acceleration](#-nvidia-gpu-acceleration)
  - [Modelfile Studio & Architecture Presets](#-modelfile-studio--architecture-presets)
  - [API Endpoints Reference](#-api-endpoints-reference)
  - [Security & Encryption](#-security--encryption)
- [راهنمای جامع به زبان فارسی (Persian Documentation)](#-راهنمای-جامع-به-زبان-فارسی-persian-documentation)
  - [معرفی و اهداف پروژه](#معرفی-و-اهداف-پروژه)
  - [ویژگی‌های کلیدی](#ویژگیهای-کلیدی)
  - [راهنمای مرحله به مرحله استقرار در سرورهای آفلاین](#راهنمای-مرحله-به-مرحله-استقرار-در-سرورهای-آفلاین-air-gap)
  - [نحوه ساخت مدل و استودیو Modelfile](#نحوه-ساخت-مدل-و-استودیو-modelfile)
  - [پیکربندی کارت گرافیک (GPU)](#پیکربندی-کارت-گرافیک-gpu)

---

# 🌐 English Documentation

## 🌟 Key Features

* **🛡️ 100% Offline & Air-Gapped Ready (Zero-CDN):** All frontend libraries (Markdown parser, Code syntax highlighter, CSS themes, SVG icons) are locally bundled without making any outbound external network requests.
* **💬 ChatGPT-like Multi-Session Chat UI:** Clean, responsive, and intuitive interface with conversation sidebar, smart auto-titling, search filter, message history pagination, and dark/light themes.
* **⚡ Real-time Token Streaming:** Instantaneous Server-Sent / Chunked token streaming with an interactive **Stop Generation (⏹)** abort controller.
* **🎨 Markdown & Syntax Highlighting:** Rich Markdown rendering (`marked.js`) with code syntax highlighting (`highlight.js`) for Python, JS, Bash, SQL, JSON, C/C++, HTML/CSS, and one-click **Copy Code** buttons.
* **🔐 At-Rest Message Encryption:** Symmetric Fernet encryption for all chat prompts and responses before persisting into SQLite databases.
* **🎛️ Dynamic Parameter & System Prompt Tuning:** Easily customize Temperature, Top-P, Context Window size (`num_ctx`), and choose from built-in System Prompt templates (IT Support, General Assistant, Code Expert, Translator) or define custom personas.
* **📂 GGUF Model Manager & Modelfile Studio:** Web-based chunked uploader supporting massive `.gguf` files (up to 50GB) and an intelligent Modelfile generator with pre-configured templates for Meta Llama 3, Qwen 2.5, DeepSeek-R1, Google Gemma 2, Mistral, and Microsoft Phi-3.
* **📊 Server & Ollama Resource Monitoring:** Real-time dashboard showing CPU usage, RAM utilization, Model storage disk space, and active models loaded in VRAM.
* **👥 Role-based Access Control (RBAC):** JWT-secured authentication. The first registered user is automatically granted Administrator privileges, with full user management capabilities.
* **📤 Conversation Export:** Download conversations directly to Markdown (`.md`) or structured JSON with a single click.
* **🌐 Bilingual (Persian RTL & English LTR):** Full native support for Persian (RTL layout) and English with instant language toggling.

---

## 🏗️ System Architecture

```mermaid
graph TD
    User["🖥️ Client Browser (Offline LAN)<br>Persian RTL / English LTR"]
    
    subgraph Gateway ["Reverse Proxy Gateway (Port 80)"]
        Nginx["Nginx Reverse Proxy<br>Static Assets + Gzip + Non-buffering SSE"]
    end
    
    subgraph Microservices ["FastAPI Microservices Stack"]
        AuthSvc["🔐 Auth Service (:8001)<br>JWT Tokens + SQLite + User RBAC"]
        ChatSvc["💬 Chat Service (:8002)<br>Conversations + Fernet Encryption"]
        AdminSvc["🛠️ Admin Service (:8003)<br>GGUF Uploads + System Monitor + Studio"]
    end
    
    subgraph Engine ["Local AI Inference Engine"]
        Ollama["🦙 Ollama Server (:11434)<br>Local LLM Inference (CPU / NVIDIA GPU)"]
    end
    
    subgraph Storage ["Persistent Named Volumes"]
        AuthDB[("auth_data/auth.db")]
        ChatDB[("chat_data/chat.db")]
        SharedModels[("shared_models/ (.gguf files)")]
        OllamaData[("ollama_data/ (Ollama blobs)")]
    end

    User -->|HTTP Requests / SSE| Nginx
    Nginx -->|/ & /static/| User
    Nginx -->|/api/auth/| AuthSvc
    Nginx -->|/api/chat/| ChatSvc
    Nginx -->|/api/admin/| AdminSvc
    
    ChatSvc -->|Verify Token| AuthSvc
    AdminSvc -->|Verify Admin| AuthSvc
    
    ChatSvc -->|Stream Generation /api/chat| Ollama
    AdminSvc -->|Create / Tags / Delete / Ps| Ollama
    
    AuthSvc --> AuthDB
    ChatSvc --> ChatDB
    AdminSvc --> SharedModels
    Ollama --> SharedModels
    Ollama --> OllamaData
```

---

## 📦 Microservices Overview

| Microservice | Port | Database | Primary Responsibility |
|---|---|---|---|
| **`nginx`** | `80` | - | Serves static offline UI and acts as reverse proxy gateway with non-buffered SSE streaming. |
| **`auth_service`** | `8001` | SQLite (`auth.db`) | User registration, password hashing (bcrypt), JWT generation/validation, and admin user management. |
| **`chat_service`** | `8002` | SQLite (`chat.db`) | Multi-session management, auto-titling, Fernet encryption/decryption, and streaming Ollama proxy. |
| **`admin_service`**| `8003` | Shared Volume | GGUF file chunked upload, system resource monitor (CPU/RAM/Disk), and Modelfile Studio. |
| **`ollama`** | `11434`| Named Volume | Executes quantized GGUF models on CPU or NVIDIA GPU. |

---

## 🚀 Air-Gapped / Offline Deployment Guide

Deploying to an offline server without internet access is divided into four simple phases:

```
┌───────────────────────────────┐         ┌───────────────────────────────┐
│     ONLINE MACHINE (Internet) │         │     OFFLINE SERVER (Air-Gap)  │
│ 1. Run prepare_offline_bundle │──[USB]─>│ 1. Run deploy_offline         │
│ 2. Download sample GGUFs      │         │ 2. Open http://localhost      │
└───────────────────────────────┘         └───────────────────────────────┘
```

### Phase 1: Preparation on an Internet-Connected Machine

1. Clone this repository on your internet-connected computer:
   ```bash
   git clone https://github.com/ebi19912/ollama_web_ui.git
   cd ollama_web_ui
   ```

2. Run the offline packaging script:
   * **On Linux / macOS:**
     ```bash
     bash scripts/prepare_offline_bundle.sh
     ```
   * **On Windows:**
     ```cmd
     scripts\prepare_offline_bundle.bat
     ```
   *This downloads the Docker images (`ollama`, `nginx`, `python`), builds the microservices, and exports everything into `offline_bundle/docker_images.tar`.*

3. Download recommended open-source GGUF models into `offline_bundle/models/`:
   * **On Linux / macOS:**
     ```bash
     bash scripts/download_sample_models.sh
     ```
   * **On Windows:**
     ```cmd
     scripts\download_sample_models.bat
     ```
   *(Recommended: **Qwen 2.5 7B Instruct** for stellar Persian & English multilingual reasoning, or **Llama 3.2 3B** for lightweight CPU deployments).*

---

### Phase 2: Transfer to the Offline Server

Copy the generated `offline_bundle/` directory to your target offline server using a USB drive, external hard drive, or secure LAN SCP transfer.

---

### Phase 3: Deployment on the Offline Server

1. Open a terminal / command prompt inside the transferred `offline_bundle/` folder on the offline server.
2. Run the deployment script:
   * **On Linux:**
     ```bash
     bash scripts/deploy_offline.sh
     ```
   * **On Windows:**
     ```cmd
     scripts\deploy_offline.bat
     ```
   *The script will load `docker_images.tar` and start all 5 containers using Docker Compose.*

3. Open your browser and navigate to:
   ```
   http://localhost
   ```
   *(Or `http://<YOUR_OFFLINE_SERVER_IP>` from any PC on the local network)*.

---

### Phase 4: Admin Setup & Model Creation

1. Click **Register** on the login page and create your account. *(The first registered user is automatically designated as Administrator)*.
2. Navigate to the **Admin Panel** (`http://localhost/admin.html`).
3. Under the **GGUF Files** tab, upload your `.gguf` file (e.g. `qwen2.5-7b-instruct-q4_k_m.gguf`).
4. Switch to the **Modelfile Studio** tab:
   * Select the **Architecture Preset** (e.g., *Qwen 2.5* or *Meta Llama 3*).
   * Select your uploaded GGUF file.
   * Choose a model name (e.g., `qwen2.5`).
   * Click **Build & Load Model in Ollama**.
5. Return to the Chat interface (`http://localhost/user.html`) and select your model from the dropdown to start chatting!

---

## 💻 Standard / Development Quick Start

If you are running the system on a development machine with an active internet connection:

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Build and run containers:
   ```bash
   docker-compose up -d --build
   ```
3. Open `http://localhost` in your browser.

---

## ⚡ NVIDIA GPU Acceleration

To enable GPU acceleration for fast token generation:

1. Ensure the **NVIDIA Container Toolkit** is installed on your host server.
2. Open `docker-compose.yml` and uncomment the `deploy` section under the `ollama` service:
   ```yaml
   ollama:
     image: ollama/ollama:latest
     container_name: ollama_engine
     ports:
       - "11434:11434"
     volumes:
       - ollama_data:/root/.ollama
       - shared_models:/shared_models
     deploy:
       resources:
         reservations:
           devices:
             - driver: nvidia
               count: all
               capabilities: [gpu]
     restart: always
   ```
3. Restart the containers:
   ```bash
   docker-compose up -d
   ```

---

## 🛠️ Modelfile Studio & Architecture Presets

When converting raw GGUF files to Ollama models, setting the correct prompt template and stop tokens is critical for quality responses. Modelfile Studio comes with built-in presets:

| Model Family | Recommended GGUF | Stop Tokens & Format |
|---|---|---|
| **Qwen 2.5 / Coder** | `qwen2.5-7b-instruct-q4_k_m.gguf` | `<\|im_start\|>`, `<\|im_end\|>` (ChatML) |
| **Meta Llama 3.x** | `llama-3.2-3b-instruct-q4_k_m.gguf` | `<\|start_header_id\|>`, `<\|eot_id\|>` |
| **DeepSeek-R1 Distill** | `deepseek-r1-distill-qwen-7b-q4_k_m.gguf` | `User:`, `Assistant:` |
| **Google Gemma 2** | `gemma-2-9b-it-q4_k_m.gguf` | `<start_of_turn>`, `<end_of_turn>` |
| **Mistral / Mixtral** | `mistral-7b-instruct-v0.3-q4_k_m.gguf` | `[INST]`, `[/INST]` |
| **Microsoft Phi-3.5** | `phi-3.5-mini-instruct-q4_k_m.gguf` | `<\|system\|>`, `<\|user\|>`, `<\|assistant\|>`, `<\|end\|>` |

---

## 🔌 API Endpoints Reference

### Auth Service (`/api/auth`)
* `POST /api/auth/register` — Register a new account.
* `POST /api/auth/token` — Login (OAuth2 password form) and receive JWT token.
* `GET /api/auth/users/me` — Get current logged-in user profile.
* `GET /api/auth/verify_token` — Validate JWT token.
* `GET /api/auth/verify_admin` — Validate admin role.
* `GET /api/auth/users` — List all registered users (Admin only).
* `PUT /api/auth/users/{username}/role` — Change user role (Admin only).
* `DELETE /api/auth/users/{username}` — Delete a user (Admin only).

### Chat Service (`/api/chat`)
* `GET /api/chat/models` — List available models from Ollama.
* `GET /api/chat/sessions` — List all conversation sessions for the authenticated user.
* `POST /api/chat/sessions` — Create a new conversation session.
* `GET /api/chat/sessions/{session_id}` — Get session details and decrypted message history.
* `PUT /api/chat/sessions/{session_id}` — Update session title, system prompt, or temperature.
* `DELETE /api/chat/sessions/{session_id}` — Delete a conversation and its messages.
* `DELETE /api/chat/sessions` — Clear all conversations for the user.
* `POST /api/chat/sessions/{session_id}/chat` — Stream chat response with auto-titling and encryption.
* `GET /api/chat/sessions/{session_id}/export?format=markdown|json` — Export conversation.

### Admin Service (`/api/admin`)
* `GET /api/admin/stats` — Retrieve host CPU, RAM, Disk, and Ollama VRAM status.
* `POST /api/admin/upload_model` — Upload `.gguf` file with progress tracking.
* `GET /api/admin/uploaded_files` — List raw GGUF files in `/shared_models`.
* `DELETE /api/admin/uploaded_files/{filename}` — Delete raw GGUF file from disk.
* `POST /api/admin/create_model` — Build and register model in Ollama via Modelfile.
* `GET /api/admin/ollama_models` — List all installed Ollama models with metadata.
* `DELETE /api/admin/delete_model/{model_name}` — Delete model from Ollama engine.

---

## 🔒 Security & Encryption

* **Symmetric Message Encryption (Fernet):** All user prompts and AI responses are encrypted using a 256-bit symmetric key (`ENCRYPTION_KEY`) before saving to SQLite. Physical access to SQLite database files is unreadable without the key.
* **Password Hashing:** Passwords are salted and hashed using `bcrypt`.
* **Stateful JWT Tokens:** Stateless tokens with configurable expiration (`ACCESS_TOKEN_EXPIRE_MINUTES`).
* **Air-Gap Safety:** Zero telemetry, tracking, or outbound analytical calls.

---

# 🇮🇷 راهنمای جامع به زبان فارسی (Persian Documentation)

## معرفی و اهداف پروژه

این پروژه یک پلتفرم کامل، بومی و سازمانی برای راه‌اندازی **دستیار هوش مصنوعی محلی (مشابه ChatGPT)** با استفاده از موتور قدرتمند **Ollama** و معماری **میکروسرویس** است.

هدف اصلی این سامانه، **استقرار ۱۰۰٪ آفلاین بر روی سرورهای ایزوله (Air-Gapped)** سازمان‌ها، دانشگاه‌ها، بیمارستان‌ها و مراکز حساس است؛ به‌طوری‌که بتوان بدون اتصال به اینترنت، مدل‌های زبانی متن‌باز (مانند Qwen 2.5، Llama 3، DeepSeek و غيره) را بارگذاری کرده و یک تجربه گفتگو روان، امن و مدرن برای کاربران فراهم ساخت.

---

## ویژگی‌های کلیدی

1. **طراحی کاملاً آفلاین و Zero-CDN:** تمام کدهای جاوااسکریپت و استایل‌ها (شامل رندرر مارک‌داون `marked.js` و هایلایتر کد `highlight.js`) به صورت محلی در پروژه قرار دارند و سیستم برای کارکرد به اینترنت نیازی ندارد.
2. **رابط کاربری مدرن مشابه ChatGPT:** دارای پنل مدیریت گفتگوها در نوار کناری (Sidebar)، نام‌گذاری خودکار هوشمند جلسات بر اساس سوال اول، جستجو در چت‌ها و تم دارک/لایت.
3. **پاسخ‌دهی استریم بلادرنگ (Streaming):** نمایش کلمه به کلمه پاسخ‌ها با دکمه توقف لحظه‌ای تولید متن (⏹).
4. **رندر مارک‌داون و هایلایت کدها:** نمایش زیبای جداول، فرمول‌ها، بلوک‌های کد با تفکیک رنگی سینتکس و دکمه اختصاصی **کپی کد**.
5. **رمزنگاری پیام‌ها در پایگاه‌داده:** تمامی پیام‌های کاربران و پاسخ‌های هوش مصنوعی با الگوریتم متقارن Fernet قبل از ذخیره‌سازی در دیتابیس رمزنگاری می‌شوند.
6. **استودیو ساخت Modelfile و مدیریت مدل‌های GGUF:** آپلود آسان فایل‌های حجیم GGUF و ساخت سریع مدل با الگوهای آماده معماری‌های مختلف.
7. **داشبورد مانیتورینگ منابع سرور:** نمایش زنده درصد مصرف CPU، حافظه RAM، فضای دیسک و مدل‌های فعال در حافظه کارت گرافیک.
8. **پشتیبانی کامل از زبان فارسی (RTL):** چینش راست‌به‌چپ با امکان تغییر زبان به انگلیسی.
9. **خروجی گرفتن از گفتگوها:** دانلود سوابق گفتگو در قالب فایل‌های Markdown یا JSON.

---

## راهنمای مرحله به مرحله استقرار در سرورهای آفلاین (Air-Gap)

### گام اول: آماده‌سازی پکیج در سیستم متصل به اینترنت

۱. مخزن را در سیستمی که به اینترنت دسترسی دارد کلون کنید:
```bash
git clone https://github.com/ebi19912/ollama_web_ui.git
cd ollama_web_ui
```

۲. اسکریپت آماده‌سازی خودکار را اجرا کنید:
* در لینوکس / مک:
  ```bash
  bash scripts/prepare_offline_bundle.sh
  ```
* در ویندوز:
  ```cmd
  scripts\prepare_offline_bundle.bat
  ```
این اسکریپت ایمیج‌های داکر را دانلود کرده و کل پروژه را در پوشه `offline_bundle/` همراه با فایل `docker_images.tar` بسته‌بندی می‌کند.

۳. برای دانلود خودکار مدل‌های GGUF پیشنهادی:
* در لینوکس: `bash scripts/download_sample_models.sh`
* در ویندوز: `scripts\download_sample_models.bat`
*(مدل پیشنهادی برای زبان فارسی: **Qwen 2.5 7B Instruct**)*

---

### گام دوم: انتقال به سرور آفلاین

پوشه `offline_bundle/` را از طریق فلش مموری، هارد اکسترنال یا شبکه داخلی به سرور آفلاین منتقل کنید.

---

### گام سوم: اجرای سامانه روی سرور آفلاین

۱. در سرور آفلاین وارد پوشه `offline_bundle/` شوید.
۲. اسکریپت استقرار را اجرا کنید:
* در لینوکس:
  ```bash
  bash scripts/deploy_offline.sh
  ```
* در ویندوز:
  ```cmd
  scripts\deploy_offline.bat
  ```

۳. مرورگر را باز کرده و به آدرس زیر بروید:
```
http://localhost
```
*(یا آدرس IP سرور در شبکه محلی: `http://192.168.1.X`)*.

---

## نحوه ساخت مدل و استودیو Modelfile

1. در صفحه ورود، ثبت‌نام کنید. **اولین کاربری که ثبت‌نام کند، مدیر کل (Admin) سیستم خواهد بود.**
2. وارد پنل مدیریت شوید (`http://localhost/admin.html`).
3. در تب **فایل‌های خام GGUF**، فایل مدل خود (مثلاً `qwen2.5-7b-instruct-q4_k_m.gguf`) را آپلود کنید.
4. در تب **استودیو ساخت Modelfile**:
   * الگوی معماری مدل را انتخاب کنید (مثلاً *Qwen 2.5*).
   * فایل GGUF آپلود شده را انتخاب کنید.
   * نام مدل را وارد کنید (مثلاً `qwen2.5`).
   * روی دکمه **ساخت و بارگذاری مدل در Ollama** کلیک کنید.
5. به صفحه چت بازگردید و گفتگو با هوش مصنوعی را آغاز کنید!

---

## پیکربندی کارت گرافیک (GPU)

اگر سرور شما دارای کارت گرافیک NVIDIA است، فایل `docker-compose.yml` را باز کرده و بخش `deploy` زیر سرویس `ollama` را از حالت کامنت خارج کنید:

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

سپس دستور زیر را اجرا کنید:
```bash
docker-compose up -d
```

---

## 📄 License
This project is open-source and available under the [MIT License](LICENSE).
