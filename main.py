import os
import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

TIMEZONE = ZoneInfo("Asia/Kolkata")
DATA_FILE = "offline_data.json"

logging.basicConfig(level=logging.INFO)


def now():
    return datetime.now(TIMEZONE)


def time_text(value=None):
    value = value or now()
    return value.strftime("%d %b %Y, %I:%M:%S %p")


def load_data():
    try:
        with open(DATA_FILE, "r") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            "offline": False,
            "offline_since": None,
            "waiting_users": []
        }


def save_data(data):
    with open(DATA_FILE, "w") as file:
        json.dump(data, file, indent=2)


def control_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🌙 I'm offline",
                callback_data="go_offline"
            )
        ],
        [
            InlineKeyboardButton(
                "🟢 I'm back online",
                callback_data="go_online"
            )
        ]
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text(
            "This is a private assistant."
        )
        return

    await update.message.reply_text(
        "⚙️ Offline Assistant\n\n"
        "Choose your availability:",
        reply_markup=control_keyboard()
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return

    data = load_data()

    if data["offline"]:
        message = (
            "🌙 Status: OFFLINE\n"
            f"Since: {data['offline_since']}"
        )
    else:
        message = "🟢 Status: ONLINE"

    await update.message.reply_text(
        message,
        reply_markup=control_keyboard()
    )


async def change_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != OWNER_ID:
        await query.answer("Not authorised.", show_alert=True)
        return

    data = load_data()

    if query.data == "go_offline":
        if data["offline"]:
            await query.edit_message_text(
                "🌙 You are already offline.\n\n"
                f"Went offline: {data['offline_since']}",
                reply_markup=control_keyboard()
            )
            return

        data["offline"] = True
        data["offline_since"] = time_text()
        save_data(data)

        await query.edit_message_text(
            "🌙 Captain is now OFFLINE.\n\n"
            f"🕒 Went offline: {data['offline_since']}\n\n"
            "Your assistant is ready to receive messages.",
            reply_markup=control_keyboard()
        )

    elif query.data == "go_online":
        if not data["offline"]:
            await query.edit_message_text(
                "🟢 You are already online.",
                reply_markup=control_keyboard()
            )
            return

        offline_time = data["offline_since"]
        online_time = now()
        waiting_users = data["waiting_users"][:]

        data["offline"] = False
        data["offline_since"] = None
        data["waiting_users"] = []
        save_data(data)

        duration = (
            online_time -
            datetime.strptime(
                offline_time,
                "%d %b %Y, %I:%M:%S %p"
            ).replace(tzinfo=TIMEZONE)
        )

        hours, remainder = divmod(int(duration.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)

        await query.edit_message_text(
            "🟢 Captain is BACK ONLINE!\n\n"
            f"🕒 Came online: {time_text(online_time)}\n"
            f"⏳ Offline duration: {hours}h {minutes}m {seconds}s\n"
            f"📨 People to notify: {len(waiting_users)}",
            reply_markup=control_keyboard()
        )

        for chat_id in waiting_users:
            try:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "🟢 Captain is back online!\n\n"
                        f"🕒 Came online: {time_text(online_time)}\n"
                        f"⏳ Offline duration: {hours}h {minutes}m {seconds}s\n\n"
                        "Stay tuned!"
                    )
                )
            except Exception:
                logging.exception("Could not notify chat %s", chat_id)


async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return

    user = update.effective_user
    chat = update.effective_chat

    if not user or user.is_bot or user.id == OWNER_ID:
        return

    data = load_data()

    if not data["offline"]:
        return

    chat_id = chat.id

    if chat_id not in data["waiting_users"]:
        data["waiting_users"].append(chat_id)
        save_data(data)

    await update.message.reply_text(
        "🌙 My captain is currently offline.\n\n"
        f"🕒 Went offline: {data['offline_since']}\n"
        f"📩 Message received: {time_text()}\n\n"
        "Stay tuned!"
    )


def main():
    if not TOKEN or not OWNER_ID:
        raise RuntimeError("BOT_TOKEN or OWNER_ID is missing!")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CallbackQueryHandler(change_status))
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            receive_message
        )
    )

    print("Offline Assistant started!")
    app.run_polling()


if __name__ == "__main__":
    main()
