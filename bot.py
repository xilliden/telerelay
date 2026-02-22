"""
Telegram Bot with Link Visit Verification System
Requirements: pip install python-telegram-bot flask
"""

import logging
import sqlite3
import hmac
import hashlib
import json
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# ==================== CONFIG ====================
BOT_TOKEN      = "YOUR_BOT_TOKEN_HERE"
SECRET_KEY     = "YOUR_SECRET_KEY_HERE"
BOT_SERVER_URL = "https://your-server.com"
SITE_BASE_URL  = "https://your-site.com"

LINKS = [
    {"id": 1, "text": "🔗 Link 1", "url": f"{SITE_BASE_URL}/page1"},
    {"id": 2, "text": "🔗 Link 2", "url": f"{SITE_BASE_URL}/page2"},
    {"id": 3, "text": "🔗 Link 3", "url": f"{SITE_BASE_URL}/page3"},
    {"id": 4, "text": "🔗 Link 4", "url": f"{SITE_BASE_URL}/page4"},
    {"id": 5, "text": "🔗 Link 5", "url": f"{SITE_BASE_URL}/page5"},
]

AUTO_MESSAGES = [
    "🎉 Congrats! You completed all steps.\n\nAuto message 1: Write your content here...",
    "📦 Auto message 2: Write your content here...",
    "✅ Auto message 3: Write your content here...",
]

COOLDOWN_HOURS = 12

# ==================== DATABASE ====================
def init_db():
    conn = sqlite3.connect("bot.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            last_receive TIMESTAMP,
            completed_links TEXT DEFAULT '[]',
            current_message_id INTEGER,
            receive_count INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect("bot.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {
            "user_id": row[0],
            "last_receive": row[1],
            "completed_links": json.loads(row[2]) if row[2] else [],
            "current_message_id": row[3],
            "receive_count": row[4],
        }
    return None

def upsert_user(user_id, **kwargs):
    conn = sqlite3.connect("bot.db")
    c = conn.cursor()
    user = get_user(user_id)
    if user:
        for key, val in kwargs.items():
            if key == "completed_links":
                val = json.dumps(val)
            c.execute(f"UPDATE users SET {key}=? WHERE user_id=?", (val, user_id))
    else:
        c.execute(
            "INSERT INTO users (user_id, last_receive, completed_links, current_message_id, receive_count) VALUES (?,?,?,?,?)",
            (user_id, kwargs.get("last_receive"), json.dumps(kwargs.get("completed_links", [])),
             kwargs.get("current_message_id"), kwargs.get("receive_count", 0))
        )
    conn.commit()
    conn.close()

# ==================== SECURITY ====================
def make_token(user_id: int, link_id: int) -> str:
    data = f"{user_id}:{link_id}"
    return hmac.new(SECRET_KEY.encode(), data.encode(), hashlib.sha256).hexdigest()[:16]

def make_tracking_url(user_id: int, link_id: int, original_url: str) -> str:
    token = make_token(user_id, link_id)
    return f"{BOT_SERVER_URL}/track?user_id={user_id}&link_id={link_id}&token={token}&redirect={original_url}"

# ==================== KEYBOARD ====================
def build_links_keyboard(user_id: int, completed: list) -> InlineKeyboardMarkup:
    buttons = []
    for link in LINKS:
        if link["id"] not in completed:
            tracking_url = make_tracking_url(user_id, link["id"], link["url"])
            buttons.append([InlineKeyboardButton(text=link["text"], url=tracking_url)])
    return InlineKeyboardMarkup(buttons)

# ==================== HANDLERS ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🚀 Start", callback_data="show_intro")]])
    await update.message.reply_text("👋 Welcome to our bot!\n\nClick the button below to get started.", reply_markup=keyboard)

async def show_intro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("📥 Receive", callback_data="receive")]])
    await query.edit_message_text(
        "📖 *Introduction*\n\nHello! Visit the links below to receive special content.\n\n"
        "📌 *How it works:*\n"
        "1. Click Receive\n"
        "2. Open each of the 5 links\n"
        "3. Stay at least 5 seconds and click somewhere on the page\n"
        "4. After completing all links, your special content will be sent\n\n"
        "⏰ You can receive once every 12 hours.",
        reply_markup=keyboard, parse_mode="Markdown"
    )

async def receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user = get_user(user_id)
    if user and user["last_receive"]:
        last = datetime.fromisoformat(user["last_receive"])
        diff = datetime.now() - last
        if diff < timedelta(hours=COOLDOWN_HOURS):
            remaining = timedelta(hours=COOLDOWN_HOURS) - diff
            hours = int(remaining.total_seconds() // 3600)
            minutes = int((remaining.total_seconds() % 3600) // 60)
            await query.answer(f"⏳ {hours}h {minutes}m remaining until next receive.", show_alert=True)
            return
    upsert_user(user_id, completed_links=[])
    keyboard = build_links_keyboard(user_id, [])
    msg = await query.edit_message_text(
        "📋 *Receive Guide*\n\nClick each link, stay at least 5 seconds, and click somewhere on the page.\nCompleted links will disappear.\n\n✅ Remaining links:",
        reply_markup=keyboard, parse_mode="Markdown"
    )
    upsert_user(user_id, current_message_id=msg.message_id)

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "show_intro":
        await show_intro(update, context)
    elif query.data in ("receive", "receive_again"):
        await receive(update, context)

async def update_link_status(app, user_id: int, link_id: int, chat_id: int):
    user = get_user(user_id)
    if not user:
        return
    completed = user["completed_links"]
    if link_id not in completed:
        completed.append(link_id)
        upsert_user(user_id, completed_links=completed)
    remaining = [l["id"] for l in LINKS if l["id"] not in completed]
    try:
        if remaining:
            keyboard = build_links_keyboard(user_id, completed)
            await app.bot.edit_message_text(
                chat_id=chat_id, message_id=user["current_message_id"],
                text=f"📋 *Receive Guide*\n\n✅ Link {link_id} completed!\n\nRemaining: {len(remaining)} links\nPlease open the links below:",
                reply_markup=keyboard, parse_mode="Markdown"
            )
        else:
            upsert_user(user_id, last_receive=datetime.now().isoformat(), completed_links=[])
            try:
                await app.bot.delete_message(chat_id=chat_id, message_id=user["current_message_id"])
            except Exception:
                pass
            for i, msg_text in enumerate(AUTO_MESSAGES):
                if i < len(AUTO_MESSAGES) - 1:
                    await app.bot.send_message(chat_id=chat_id, text=msg_text)
                else:
                    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Receive Again", callback_data="receive_again")]])
                    await app.bot.send_message(chat_id=chat_id, text=msg_text, reply_markup=keyboard)
    except Exception as e:
        logging.error(f"Error updating message: {e}")

# ==================== MAIN ====================
def run_bot():
    init_db()
    logging.basicConfig(level=logging.INFO)
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    print("✅ Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    run_bot()
