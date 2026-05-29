# JARVIS — Local Autonomous AI Agent

JARVIS is a fully autonomous personal AI assistant that runs as a background process on your local Windows PC and is controlled entirely via Telegram from your mobile phone. It uses local LLM inference via **Ollama (LLaMA 3 8B)** to parse natural language instructions into structured intents and execute desktop tasks.

---

## Architecture Overview

```
                        +----------------------------+
                        |      Telegram Mobile       |
                        |      (Owner Chat ID)       |
                        +--------------+-------------+
                                       | Telegram Bot API
                                       v
                        +--------------+-------------+
                        |      bot/handler.py        | <---+ Auth & State Check
                        |      (Command/Msg)         |
                        +--------------+-------------+
                                       |
                                       v
                        +--------------+-------------+
                        |      agent/brain.py        | <---> Local Ollama
                        |  (Ollama / Regex Fallback) |       (llama3:8b)
                        +--------------+-------------+
                                       | Intent JSON
                                       v
                        +--------------+-------------+
                        |  agent/intent_router.py    |
                        +--------------+-------------+
                                       |
              +------------------------+------------------------+
              |                        |                        |
              v                        v                        v
    +---------+---------+    +---------+---------+    +---------+---------+
    |   skills/browser  |    |  skills/sys_ctrl  |    | skills/google_drv |
    |    (Playwright)   |    | (Subprocess/NVML) |    |   (Drive API)     |
    +-------------------+    +-------------------+    +-------------------+
```

---

## 🛠️ Tech Stack & Requirements

- **OS**: Windows 11
- **Python**: 3.11+
- **Inference**: Ollama (LLaMA 3 8B model)
- **Dependencies**: `python-telegram-bot`, `playwright` (Chromium), `google-api-python-client`, `pyautogui`, `pynvml` (NVIDIA bindings), `psutil`, `APScheduler`

---

## 📦 Setup & Installation Guide

### Step 1: Install Ollama & Pull LLaMA 3
1. Download and install Ollama from [ollama.com](https://ollama.com).
2. Start the Ollama application.
3. Open a command prompt and download the LLaMA 3 8B model:
   ```bash
   ollama pull llama3
   ```

### Step 2: Clone the Project & Install Dependencies
1. Navigate to the project directory:
   ```bash
   cd d:\JARVIS
   ```
2. Install the required Python libraries:
   ```bash
   pip install -r requirements.txt
   ```
3. Initialize the Playwright Chromium binaries (required for the browser skill):
   ```bash
   playwright install chromium
   ```

### Step 3: Configure Environment Variables
1. Copy the template `.env.example` file to `.env`:
   ```bash
   copy .env.example .env
   ```
2. Open `.env` and fill in the values:
   - **`BOT_TOKEN`**: Generate a bot token by messageing `@BotFather` on Telegram.
   - **`CHAT_ID`**: Send a message to `@userinfobot` on Telegram to retrieve your personal Chat ID.
   - **`GOOGLE_CREDS_PATH`**: Absolute or relative path to your Google Cloud credentials JSON (e.g., `./auth/credentials.json`).

### Step 4: Configure Google Drive API (Optional)
If you want to use the Google Drive skill:
1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project, enable the **Google Drive API**, and configure the **OAuth consent screen** (set user type to External, add your email as test user).
3. Create an **OAuth Client ID** credential (Application Type: *Desktop App*).
4. Download the client secret JSON file and save it in the project directory as `./auth/credentials.json`.
5. The first time you perform a Google Drive operation (e.g., "list files on drive"), a browser page will open on your PC asking you to log in and authorize the app. Once completed, a `token.json` will be saved in `./auth/` for future auto-authentications.

---

## 🚀 Running JARVIS

Start the background agent process by running:
```bash
python main.py
```
A CLI banner will appear showing active configuration parameters. JARVIS will send a boot notification directly to your Telegram chat.

### Wake/Sleep Mode
- When started, JARVIS is in **SLEEPING** mode. It will only wake up when you send the wake word **`jarvis`**.
- To put JARVIS back to sleep, send the command **`sleep`**.

---

## 💬 Command Reference

You can interact with JARVIS via natural language or direct Telegram slash commands:

- `/start` — Hello & listing of commands.
- `/status` — Displays state (AWAKE/SLEEPING) and real-time hardware health stats (CPU load, RAM used, Disk space, GPU load/VRAM/Temp).
- `/wake` — Forces JARVIS into active mode.
- `/sleep` — Forces JARVIS into sleep mode.
- `/history` — Displays the last 10 commands run.
- `/cancel` — Force-stops the active running task.
- `/help` — Interaction examples.

---

## 🧪 Demonstration of Key Flows

### Flow 1: Drive File Download
*   **Command**: `download annual_report.pdf from drive and send it to me`
*   **Process**: JARVIS searches Drive for a file containing "annual_report.pdf", downloads it locally to `./downloads/`, auto-detects it is a document, and uploads it to your Telegram chat.

### Flow 2: Browser Navigation
*   **Command**: `open chrome and go to youtube.com`
*   **Process**: JARVIS launches Playwright Chromium in headed mode (visible window on your PC screen) and navigates to the URL.

### Flow 3: Screenshot Capture
*   **Command**: `take a screenshot and send it`
*   **Process**: JARVIS captures your primary Windows display monitor using `pyautogui`, saves the image file to `./screenshots/`, and sends it to you on Telegram.

### Flow 4: App Launcher
*   **Command**: `open notepad` / `open vscode`
*   **Process**: JARVIS spawns the target process using `asyncio.subprocess` and reports launch status.

### Flow 5: Local File Exploration
*   **Command**: `what files are in my downloads folder`
*   **Process**: JARVIS lists the contents of `./downloads/` in a formatted table showing filename, size, and modified timestamps.

---

## 🛡️ Security & Safe Usage

1. **Owner Access**: The bot will silently ignore all messages and commands from chat IDs that do not match `CHAT_ID` configured in the `.env` file. Any unauthorized attempts are logged locally with timestamps.
2. **Blocked Command List**: Any command input matching patterns like `format`, `rm -rf`, `reg delete`, or `shutdown` will be caught and immediately blocked before shell execution.
3. **Task Queue Limit**: JARVIS executes skills sequentially (one background task at a time). If a new command is sent while another is running, JARVIS will ask you to wait or cancel the active one.

---

## 📂 Logs & Troubleshooting

- All activities, warnings, and errors are written to `./logs/jarvis.log`.
- Log files automatically rotate at 5MB, maintaining up to 3 historic backups to prevent disk depletion.
