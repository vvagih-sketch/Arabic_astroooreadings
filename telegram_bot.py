"""
telegram_bot.py - Listens for /start commands and saves users' zodiac signs.
Requires: pip install python-telegram-bot
"""
import sqlite3
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# --- PUT YOUR BOT TOKEN HERE ---
BOT_TOKEN = "9146958577:AAGC48538LkO7KXmUVBfyk2n5vT6FHSXyC4"

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.db")

def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, sign TEXT)")
    con.commit()
    con.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    # Create a 3x4 grid of buttons
    for i in range(0, 12, 3):
        row = [InlineKeyboardButton(sign, callback_data=sign) for sign in SIGNS[i:i+3]]
        keyboard.append(row)
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "Welcome to Zodiac Daily! ✨\n\nPlease choose your zodiac sign to get your daily reading:",
        reply_markup=reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    sign = query.data
    chat_id = query.message.chat_id
    
    con = sqlite3.connect(DB_PATH)
    con.execute("INSERT OR REPLACE INTO users (chat_id, sign) VALUES (?, ?)", (chat_id, sign))
    con.commit()
    con.close()
    
    await query.edit_message_text(text=f"Perfect! You are now subscribed as a **{sign}**.\n\nYou will receive your daily reading here every morning. 🌙")

if __name__ == "__main__":
    init_db()
    print("Bot is running... Press Ctrl+C to stop.")
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    
    # Start the bot
    app.run_polling()