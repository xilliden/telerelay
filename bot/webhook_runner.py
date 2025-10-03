import os
from dotenv import load_dotenv
import httpx
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters


load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
WEBHOOK_URL = os.getenv("WEBHOOK_URL")  # e.g. https://your-app.onrailway.app/telegram
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")  # optional: a short secret string
PORT = int(os.getenv("PORT", "8000"))


if not TOKEN:
    raise RuntimeError("Set TELEGRAM_BOT_TOKEN in environment")

if not WEBHOOK_URL:
    raise RuntimeError("Set WEBHOOK_URL (public HTTPS endpoint that Telegram can reach)")


async def relay_to_discord(content: str) -> bool:
    if not DISCORD_WEBHOOK_URL:
        return False
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            r = await client.post(DISCORD_WEBHOOK_URL, json={"content": (content or "")[:1900] or "-"})
            return r.status_code < 400
    except Exception:
        return False


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    user = update.effective_user.username or str(update.effective_user.id)
    ok = await relay_to_discord(f"TG {user}: {update.message.text}")
    try:
        await update.message.reply_text("Relayed to Discord ✅" if ok else "Failed to relay ❌")
    except Exception:
        # Avoid breaking webhook on reply errors
        pass


def main() -> None:
    application = Application.builder().token(TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    # Run built-in aiohttp webhook server
    application.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path="/telegram",
        webhook_url=WEBHOOK_URL,
        secret_token=WEBHOOK_SECRET,
        allowed_updates=Update.ALL_TYPES,
    )


if __name__ == "__main__":
    main()


