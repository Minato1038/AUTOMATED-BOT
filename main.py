import os
import json
import time
import logging
from datetime import datetime, timezone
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
COOLDOWN = 600

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DEFAULT_DATA = {
    "offline": False,
    "offline_since": None,
    "waiting_users": [],
    "notifications": True,
    "last_reply": {},
}


def now():
    return datetime.now(TZ)


def stamp(value=None):
    return (value or now()).strftime("%d %b %Y, %I:%M:%S %p")


def load_data():
    data = DEFAULT_DATA.copy()

    try:
        with open(DATA_FILE, "r") as file:
            saved = json.load(file)
            data.update(saved)
    except (FileNotFoundError, json.JSONDecodeError):
        pass

    return data


def save_data(data):
    temporary = DATA_FILE + ".tmp"

    with open(temporary, "w") as file:
        json.dump(data, file, indent=2)

    os.replace(temporary, DATA_FILE)


def keyboard(data):
    notification = (
        "🔔 Notifications: ON"
        if data["notifications"]
        else "🔕 Notifications: OFF"
    )

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🌙 I'm offline", callback_data="offline"
            ),
            InlineKeyboardButton(
                "🟢 I'm online", callback_data="online"
            ),
        ],
        [
            InlineKeyboardButton(
                notification, callback_data="notifications"
            )
        ],
        [
            InlineKeyboardButton(
                "📋 Dashboard", callback_data="dashboard"
            )
        ],
        [
            InlineKeyboardButton(
                "ℹ️ About This Bot", callback_data="about"
            )
        ],
        [
            InlineKeyboardButton(
                "⚙️ How It Works", callback_data="how"
            )
        ],
        [
            InlineKeyboardButton(
                "🚩 Report Master", callback_data="report_master"
            ),
            InlineKeyboardButton(
                "🤖 Report Bot", callback_data="report_bot"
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


async def notify_owner(context, text):
    if not OWNER_ID:
        return

    try:
        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=text
        )
    except Exception:
        logger.exception("Owner notification failed")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id == OWNER_ID:
        data = load_data()

        await update.message.reply_text(
            dashboard_text(data),
            reply_markup=keyboard(data)
        )
    else:
        await update.message.reply_text(
            "🌙 Welcome to Captain's Offline Assistant!\n\n"
            "This bot helps visitors while Captain is unavailable.\n"
            "Use the buttons below to learn more or submit a report.",
            reply_markup=keyboard(load_data())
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
    user_id = query.from_user.id
    data = load_data()

    if query.data in (
        "offline", "online", "notifications", "dashboard"
    ):
        if user_id != OWNER_ID:
            await query.answer(
                "Owner only.", show_alert=True
            )
            return

        await query.answer()

        if query.data == "offline":
            if not data["offline"]:
                data["offline"] = True
                data["offline_since"] = stamp()
                save_data(data)

        elif query.data == "online":
            if data["offline"]:
                waiting = data["waiting_users"][:]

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
                                f"🕒 Returned: {stamp()}\n\n"
                                "Stay tuned!"
                            )
                        )
                    except Exception:
                        logger.exception(
                            "Could not notify %s", chat_id
                        )

        elif query.data == "notifications":
            data["notifications"] = not data["notifications"]
            save_data(data)

        await query.edit_message_text(
            dashboard_text(data),
            reply_markup=keyboard(data)
        )
        return

    if query.data == "about":
        await query.answer()
        await query.message.reply_text(
            "🌙 About This Bot\n\n"
            "An offline assistant that helps visitors "
            "when Captain is unavailable."
        )
        return

    if query.data == "how":
        await query.answer()
        await query.message.reply_text(
            "⚙️ How It Works\n\n"
            "1. Captain activates offline mode.\n"
            "2. Visitors receive an automatic reply.\n"
            "3. Captain receives message notifications "
            "when notifications are enabled."
        )
        return

    if query.data in ("report_master", "report_bot"):
        await query.answer()

        context.user_data["report_type"] = (
            "Master" if query.data == "report_master" else "Bot"
        )

        await query.message.reply_text(
            "📝 Please send your report in your next message."
        )


async def receive_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat or user.is_bot:
        return

    if user.id == OWNER_ID:
        return

    report_type = context.user_data.pop("report_type", None)

    if report_type:
        report_text = message.text or "[Non-text report]"

        await notify_owner(
            context,
            "🚩 NEW REPORT\n\n"
            f"Type: Report {report_type}\n"
            f"From: {user.full_name}\n"
            f"Username: @{user.username or 'None'}\n"
            f"User ID: {user.id}\n\n"
            f"Report:\n{report_text}"
        )

        await message.reply_text(
            "✅ Your report has been submitted privately."
        )
        return

    data = load_data()

    if not data["offline"]:
        return

    if chat.id not in data["waiting_users"]:
        data["waiting_users"].append(chat.id)

    now_timestamp = time.time()
    last_reply = float(
        data["last_reply"].get(str(user.id), 0)
    )

    should_reply = now_timestamp - last_reply >= COOLDOWN

    if should_reply:
        await message.reply_text(
            "🌙 My captain is currently offline.\n\n"
            f"🕒 Went offline: {data['offline_since']}\n"
            f"📩 Message received: {stamp()}\n\n"
            "Stay tuned!"
        )

        data["last_reply"][str(user.id)] = now_timestamp
    else:
        await message.reply_text(
            "⏳ Please wait. You will receive another "
            "offline update after the 10-minute interval."
        )

    save_data(data)

    if data["notifications"]:
        message_text = message.text or "[Non-text message]"

        await notify_owner(
            context,
            "🔔 SECRETARY ALERT\n\n"
            f"👤 Sender: {user.full_name}\n"
            f"🔗 Username: @{user.username or 'None'}\n"
            f"🆔 User ID: {user.id}\n"
            f"🌍 Sender timezone: Not available\n"
            f"🕒 Received (India): "
            f"{stamp(message.date.astimezone(TZ))}\n\n"
            f"💬 Message:\n{message_text}"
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

    print("Offline Assistant is running!")

    app.run_polling()


if __name__ == "__main__":
    main()
