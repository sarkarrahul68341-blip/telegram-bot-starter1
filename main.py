import os
import requests
from flask import Flask, request

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_NEW_BOT_TOKEN_HERE")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_message(chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=payload, timeout=10)
    except Exception as e:
        print(f"Error sending message: {e}")


@app.route("/", methods=["GET"])
def home():
    return "Bot is running!", 200


@app.route(f"/{BOT_TOKEN}", methods=["POST"])
def webhook():
    update = request.get_json(silent=True)
    if not update:
        return "OK", 200

    if "message" in update:
        message = update["message"]
        chat_id = message["chat"]["id"]
        text = message.get("text", "")

        if text == "/start":
            welcome_text = (
                "<b>Welcome!</b>\n\n"
                "Apka bot successfully active ho gaya hai. "
                "Neeche diye gaye options me se chunein:"
            )
            keyboard = {
                "inline_keyboard": [
                    [{"text": "VIP Plans Dekhein", "callback_data": "vip_plans"}],
                    [{"text": "Help / Support", "callback_data": "help_info"}],
                ]
            }
            send_message(chat_id, welcome_text, reply_markup=keyboard)
        else:
            send_message(chat_id, "Menu kholne ke liye /start bhejein.")

    elif "callback_query" in update:
        callback = update["callback_query"]
        chat_id = callback["message"]["chat"]["id"]
        data = callback.get("data", "")
        callback_id = callback["id"]

        requests.post(
            f"{TELEGRAM_API_URL}/answerCallbackQuery",
            json={"callback_query_id": callback_id},
            timeout=5,
        )

        if data == "vip_plans":
            send_message(chat_id, "<b>VIP Plans:</b>\n\nApne custom plans aur payment details yahan add karein.")
        elif data == "help_info":
            send_message(chat_id, "Kisi bhi madad ke liye admin se sampark karein.")

    return "OK", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
      
