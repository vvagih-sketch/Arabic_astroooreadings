"""
telegram_bot.py (Arabic) - Listens for /start commands and saves users' zodiac signs in Arabic.
Requires: pip install python-telegram-bot
"""
import sqlite3
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# --- PUT YOUR BOT TOKEN HERE FOR Arabic_astroooreadings ---
import re
raw_tok = os.environ.get("TG_BOT_TOKEN") or ""
BOT_TOKEN = re.sub(r"\s+", "", raw_tok)

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
AR_SIGNS_MAP = {
    "Aries": "الحمل ♈", "Taurus": "الثور ♉", "Gemini": "الجوزاء ♊", "Cancer": "السرطان ♋",
    "Leo": "الأسد ♌", "Virgo": "العذراء ♍", "Libra": "الميزان ♎", "Scorpio": "العقرب ♏",
    "Sagittarius": "القوس ♐", "Capricorn": "الجدي ♑", "Aquarius": "الدلو ♒", "Pisces": "الحوت ♓"
}

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.db")

def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, sign TEXT)")
    con.commit()
    con.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = []
    # Create a 3x4 grid of buttons with Arabic sign names
    for i in range(0, 12, 3):
        row = [InlineKeyboardButton(AR_SIGNS_MAP[sign], callback_data=sign) for sign in SIGNS[i:i+3]]
        keyboard.append(row)
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "أهلاً بك في بوت توقعات الأبراج العربية! 🌟\n\nاختر برجك الفلكي أدناه لتصلك التوقعات اليومية:",
        reply_markup=reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    sign = query.data
    sign_ar = AR_SIGNS_MAP.get(sign, sign)
    chat_id = query.message.chat_id
    
    con = sqlite3.connect(DB_PATH)
    con.execute("INSERT OR REPLACE INTO users (chat_id, sign) VALUES (?, ?)", (chat_id, sign))
    con.commit()
    con.close()
    
    await query.edit_message_text(text=f"رائع! تم حفظ برجك بنجاح: {sign_ar}.\n\nستصلك توقعات برجك اليومية هنا كل صباح. 🌙")

if __name__ == "__main__":
    init_db()
    print("Arabic Telegram Bot is running... Press Ctrl+C to stop.")
    app = Application.builder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    
    # Start the bot
    app.run_polling()
