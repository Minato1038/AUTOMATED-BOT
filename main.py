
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

TZ = ZoneInfo("Asia/Kolkata")
DATA_FILE = "offline_data.json"

logging.basicConfig(level=logging.INFO)


def now():
    return datetime.now(TZ)


def stamp(value=None):
    return (value or now()).strftime("%d %b %Y, %I:%M:%S %p")


def load_data():
    default = {
        "offline": False,
        "offline_since": None,
        "waiting_users": [],
        "notifications": True,
    }

    try:
        with open(DATA_FILE, "r") as f:
            saved = json.load(f)
            default.update(saved)
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    return default


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def keyboard(data):
    notification_label = (
        "🔔 Notifications: ON"
        if data["notifications"]
        else "🔕 Notifications: OFF"
    )

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🌙 I'm offline",
                callback_data="offline"
            ),
            InlineKeyboardButton(
                "🟢 I'm online",
                callback_data="online"
            ),
        ],
        [
            InlineKeyboardButton(
                notification_label,
                callback_data="notifications"
            )
        ],
        [
            InlineKeyboardButton(
                "📋 Dashboard",
                callback_data="dashboard"
            )
        ]
    ])


def dashboard_text(data):
    status = "🌙 OFFLINE" if data["offline"] else "🟢 ONLINE"
    alerts = "ON 🔔" if data["notifications"] else "OFF 🔕"

    return (
        "⚙️ SECRETARY DASHBOARD\n\n"
        f"Status: {status}\n"
        f"Notifications: {alerts}\n"
        f"Waiting chats: {len(data['waiting_users'])}\n"
        f"Offline since: {data['offline_since'] or '—'}\n\n"
        "Choose an action below."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text(
            "Welcome! This is Captain's secretary bot."
        )
        return

    data = load_data()

    await update.message.reply_text(
        dashboard_text(data),
        reply_markup=keyboard(data)
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return

    data = load_data()

    await update.message.reply_text(
        dashboard_text(data),
        reply_markup=keyboard(data)
    )


async def button_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if query.from_user.id != OWNER_ID:
        await query.answer("Not authorised.", show_alert=True)
        return

    await query.answer()

    data = load_data()

    if query.data == "offline":
        if not data["offline"]:
            data["offline"] = True
            data["offline_since"] = stamp()
            save_data(data)

    elif query.data == "online":
        if data["offline"]:
            offline_since = data["offline_since"]
            waiting = data["waiting_users"][:]

            start_time = datetime.strptime(
                offline_since,
                "%d %b %Y, %I:%M:%S %p"
            ).replace(tzinfo=TZ)

            end_time = now()
            seconds = int((end_time - start_time).total_seconds())

            hours, remainder = divmod(seconds, 3600)
            minutes, seconds = divmod(remainder, 60)

            data["offline"] = False
            data["offline_since"] = None
            data["waiting_users"] = []
            save_data(data)

            for chat_id in waiting:
                try:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text=(
                            "🟢 Captain is back online!\n\n"
                            f"🕒 Returned: {stamp(end_time)}\n"
                            f"⏳ Offline duration: "
                            f"{hours}h {minutes}m {seconds}s\n\n"
                            "Stay tuned!"
                        )
                    )
                except Exception:
                    logging.exception(
                        "Could not notify chat %s", chat_id
                    )

    elif query.data == "notifications":
        data["notifications"] = not data["notifications"]
        save_data(data)

    await query.edit_message_text(
        dashboard_text(data),
        reply_markup=keyboard(data)
    )


async def receive_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return

    if user.is_bot or user.id == OWNER_ID:
        return

    data = load_data()

    if not data["offline"]:
        return

    if chat.id not in data["waiting_users"]:
        data["waiting_users"].append(chat.id)
        save_data(data)

    await message.reply_text(
        "🌙 My captain is currently offline.\n\n"
        f"🕒 Went offline: {data['offline_since']}\n"
        f"📩 Message received: {stamp()}\n\n"
        "Stay tuned!"
    )

    if data["notifications"]:
        username = (
            f"@{user.username}"
            if user.username
            else "No username"
        )

        sender_name = user.full_name

        message_text = message.text or "[Non-text message]"

        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=(
                "🔔 SECRETARY ALERT\n\n"
                f"👤 Sender: {sender_name}\n"
                f"🔗 Username: {username}\n"
                f"🆔 User ID: {user.id}\n"
                f"🕒 Received: {stamp(message.date.astimezone(TZ))}\n\n"
                f"💬 Message:\n{message_text}"
            )
        )


def main():
    if not TOKEN or not OWNER_ID:
        raise RuntimeError(
            "BOT_TOKEN or OWNER_ID is missing!"
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))

    app.add_handler(
        CallbackQueryHandler(button_handler)
    )

    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            receive_message
        )
    )

    print("Secretary Mode is running!")
    app.run_polling()


if __name__ == "__main__":
    main()
