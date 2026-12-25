import os
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

TIMEZONE = ZoneInfo("Asia/Kolkata")

logging.basicConfig(level=logging.INFO)


def current_time():
    return datetime.now(TIMEZONE).strftime("%I:%M %p")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return

    await update.message.reply_text(
        "⚙️ Offline Assistant is ready, Captain!\n\n"
        "This is your private notification assistant."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return

    await update.message.reply_text(
        "⚙️ Offline Assistant is running.\n"
        f"Current time: {current_time()}"
    )


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is missing!")

    if not OWNER_ID:
        raise RuntimeError("OWNER_ID is missing!")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))

    print("Offline Assistant started!")

    app.run_polling()


if __name__ == "__main__":
    main()
