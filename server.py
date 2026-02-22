"""
Flask Server - Receives verification from website and notifies the bot
Run: python server.py
"""

import asyncio
import hmac
import hashlib
import sqlite3
import json
import threading
from datetime import datetime
from flask import Flask, request, jsonify, redirect
from telegram.ext import Application
import logging

# ==================== CONFIG ====================
BOT_TOKEN   = "YOUR_BOT_TOKEN_HERE"   # Same as bot.py
SECRET_KEY  = "YOUR_SECRET_KEY_HERE"  # Same as bot.py
SERVER_PORT = 5000

app = Flask(__name__)
telegram_app = None

# ==================== DB HELPERS ====================
def get_user_chat_id(user_id):
    conn = sqlite3.connect("bot.db")
    c = conn.cursor()
    c.execute("SELECT chat_id FROM user_chats WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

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

def save_chat_id(user_id, chat_id):
    conn = sqlite3.connect("bot.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS user_chats (
        user_id INTEGER PRIMARY KEY, chat_id INTEGER)""")
    c.execute("INSERT OR REPLACE INTO user_chats (user_id, chat_id) VALUES (?,?)", (user_id, chat_id))
    conn.commit()
    conn.close()

# ==================== TOKEN ====================
def verify_token(user_id: int, link_id: int, token: str) -> bool:
    data = f"{user_id}:{link_id}"
    expected = hmac.new(SECRET_KEY.encode(), data.encode(), hashlib.sha256).hexdigest()[:16]
    return hmac.compare_digest(expected, token)

# ==================== NOTIFY BOT ====================
def notify_bot(user_id: int, link_id: int, success: bool, reason: str = ""):
    from bot import update_link_status
    user = get_user(user_id)
    if not user:
        return
    chat_id = get_user_chat_id(user_id)
    if not chat_id:
        return

    async def _notify():
        global telegram_app
        if not telegram_app:
            return
        if success:
            await update_link_status(telegram_app, user_id, link_id, chat_id)
        else:
            link_names = {1: "1", 2: "2", 3: "3", 4: "4", 5: "5"}
            link_name = link_names.get(link_id, str(link_id))
            if reason == "no_click":
                msg = f"❌ Link {link_name}: You didn't click on the page!\nPlease try again and make sure to click somewhere."
            elif reason == "too_short":
                msg = f"❌ Link {link_name}: You stayed less than 5 seconds!\nPlease try again and wait at least 5 seconds."
            else:
                msg = f"❌ Link {link_name}: Verification failed. Please try again."
            await telegram_app.bot.send_message(chat_id=chat_id, text=msg)

    loop = asyncio.new_event_loop()
    loop.run_until_complete(_notify())
    loop.close()

# ==================== ROUTES ====================
@app.route("/track")
def track():
    user_id     = request.args.get("user_id", type=int)
    link_id     = request.args.get("link_id", type=int)
    token       = request.args.get("token", "")
    redirect_url = request.args.get("redirect", "/")

    if not user_id or not link_id or not token:
        return "❌ Invalid parameters", 400
    if not verify_token(user_id, link_id, token):
        return "❌ Invalid token", 403

    conn = sqlite3.connect("bot.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS visit_logs (
        user_id INTEGER, link_id INTEGER, entered_at TIMESTAMP,
        clicked INTEGER DEFAULT 0, PRIMARY KEY (user_id, link_id))""")
    c.execute("INSERT OR REPLACE INTO visit_logs (user_id, link_id, entered_at, clicked) VALUES (?,?,?,0)",
              (user_id, link_id, datetime.now().isoformat()))
    conn.commit()
    conn.close()

    separator = "&" if "?" in redirect_url else "?"
    full_url = f"{redirect_url}{separator}_tuid={user_id}&_tlid={link_id}&_ttoken={token}"
    return redirect(full_url, code=302)

@app.route("/api/verify", methods=["POST"])
def verify():
    data = request.json
    if not data:
        return jsonify({"ok": False, "error": "No data"}), 400

    user_id    = data.get("user_id")
    link_id    = data.get("link_id")
    token      = data.get("token")
    time_spent = data.get("time_spent", 0)
    clicked    = data.get("clicked", False)
    chat_id    = data.get("chat_id")

    if not all([user_id, link_id, token]):
        return jsonify({"ok": False, "error": "Missing params"}), 400
    if not verify_token(user_id, link_id, token):
        return jsonify({"ok": False, "error": "Invalid token"}), 403

    if chat_id:
        save_chat_id(user_id, chat_id)

    if time_spent < 5:
        threading.Thread(target=notify_bot, args=(user_id, link_id, False, "too_short")).start()
        return jsonify({"ok": False, "error": "too_short", "message": "You must stay at least 5 seconds!"})

    if not clicked:
        threading.Thread(target=notify_bot, args=(user_id, link_id, False, "no_click")).start()
        return jsonify({"ok": False, "error": "no_click", "message": "You must click somewhere on the page!"})

    threading.Thread(target=notify_bot, args=(user_id, link_id, True)).start()
    return jsonify({"ok": True, "message": "✅ Verified!"})

@app.route("/api/save_chat", methods=["POST"])
def save_chat():
    data = request.json
    if data and data.get("user_id") and data.get("chat_id"):
        save_chat_id(data["user_id"], data["chat_id"])
        return jsonify({"ok": True})
    return jsonify({"ok": False}), 400

# ==================== MAIN ====================
def run_server():
    global telegram_app
    telegram_app = Application.builder().token(BOT_TOKEN).build()
    app.run(host="0.0.0.0", port=SERVER_PORT, debug=False)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(f"✅ Server running on port {SERVER_PORT}...")
    run_server()
