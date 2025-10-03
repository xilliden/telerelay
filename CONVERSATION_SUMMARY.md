# Telegram Bot - Conversation Summary and Run Guide

Location: `D:\project`

## What we set up
- Created a minimal Telegram echo bot using `python-telegram-bot`.
- Files:
  - `bot\main.py` – bot code (echo + /start)
  - `.env` – stores `TELEGRAM_BOT_TOKEN` (your token is already saved)
  - `requirements.txt` – dependencies
  - `.gitignore` – ignores `.env`, `.venv`, and `__pycache__`
  - `README.md` – quick setup info

## How to run (PowerShell)
```powershell
cd "D:\project"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r .\requirements.txt
python -m bot.main
```

If activation is blocked:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## One‑click scripts
- `run_bot.ps1` (PowerShell) – activates venv and runs the bot
- `run_bot.bat` (Command Prompt) – does the same without PowerShell

## Security note
- Keep `.env` private. If the token is exposed, regenerate it via `@BotFather` and update `.env`.
