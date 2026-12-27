import json
import logging
import os
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import requests
from flask import Flask, jsonify, request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("vip_bot")

app = Flask(__name__)

# ==============================================================================
# CONFIGURATION (Environment Variables)
# ==============================================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
UPI_ID = os.environ.get("UPI_ID", "yourupi@okaxis").strip()
PAYEE_NAME = os.environ.get("PAYEE_NAME", "VIP Access").strip()
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "").strip()
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "").strip()
ENABLE_BUTTON_STYLE = os.environ.get("ENABLE_BUTTON_STYLE", "true").strip().lower() == "true"

CHANNEL_URL = os.environ.get("CHANNEL_URL", "https://t.me/+w4MJrYfZ2zIyMTQ1").strip()
SUPPORT_URL = os.environ.get("SUPPORT_URL", "https://t.me/viralhostline").strip()
DEMO_URL = os.environ.get("DEMO_URL", CHANNEL_URL).strip()
PROOFS_URL = os.environ.get("PROOFS_URL", CHANNEL_URL).strip()

PLANS: List[Dict[str, str]] = [
    {"id": "p1", "label": "Plan 1 — ₹29 / 15d", "price": "29", "emoji": "💕", "style": "primary"},
    {"id": "p2", "label": "Plan 2 — ₹49 / 30d", "price": "49", "emoji": "💖", "style": "danger"},
    {"id": "p3", "label": "Plan 3 — ₹69 / 60d", "price": "69", "emoji": "🤩", "style": "primary"},
    {"id": "p4", "label": "Plan 4 — ₹99 / 90d", "price": "99", "emoji": "🔥", "style": "success"},
    {"id": "p5", "label": "Plan 5 — ₹99 / 90d (Pack 2)", "price": "99", "emoji": "👶", "style": "primary"},
    {"id": "p6", "label": "Special Pack — ₹149", "price": "149", "emoji": "🎬", "style": "danger"},
    {"id": "p7", "label": "All In One Pack", "price": "199", "emoji": "⚡", "style": "success"},
    {"id": "p8", "label": "100+ VIP Collection", "price": "249", "emoji": "🌟", "style": "primary"},
    {"id": "p9", "label": "Mega Bundle", "price": "399", "emoji": "🧨", "style": "success"},
]

PLANS_BY_ID: Dict[str, Dict[str, str]] = {p["id"]: p for p in PLANS}

# Lightweight in-memory state (resets on Render restart)
USER_STATE: Dict[str, Dict[str, Any]] = {}
PENDING_PROOFS: Dict[str, Dict[str, Any]] = {}
STATS: Dict[str, int] = {
    "starts": 0,
    "plan_clicks": 0,
    "paid_clicks": 0,
    "proofs_received": 0,
    "approved": 0,
    "rejected": 0,
}


# ==============================================================================
# TELEGRAM API HELPERS (WITH STYLE FALLBACK)
# ==============================================================================
def _strip_button_styles(reply_markup: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not reply_markup or "inline_keyboard" not in reply_markup:
        return reply_markup
    cleaned_rows = []
    for row in reply_markup["inline_keyboard"]:
        cleaned_row = []
        for btn in row:
            btn_copy = {k: v for k, v in btn.items() if k != "style"}
            cleaned_row.append(btn_copy)
        cleaned_rows.append(cleaned_row)
    return {**reply_markup, "inline_keyboard": cleaned_rows}


def _apply_style_policy(payload: Dict[str, Any]) -> Dict[str, Any]:
    if ENABLE_BUTTON_STYLE:
        return payload
    copied = dict(payload)
    if "reply_markup" in copied:
        copied["reply_markup"] = _strip_button_styles(copied["reply_markup"])
    return copied


def tg_post(method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN is missing in environment variables.")
        return {"ok": False, "error": "BOT_TOKEN missing"}

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    final_payload = _apply_style_policy(payload)

    try:
        resp = requests.post(url, json=final_payload, timeout=20)
        data = resp.json()
    except Exception as exc:
        logger.exception("Telegram request failed for %s: %s", method, exc)
        return {"ok": False, "error": str(exc)}

    # Automatic fallback if Telegram rejects `style` on inline buttons
    if not data.get("ok") and "reply_markup" in final_payload:
        desc = str(data.get("description", "")).lower()
        if "style" in desc or resp.status_code == 400:
            fallback_payload = dict(final_payload)
            fallback_payload["reply_markup"] = _strip_button_styles(final_payload["reply_markup"])
            try:
                resp2 = requests.post(url, json=fallback_payload, timeout=20)
                data2 = resp2.json()
                if data2.get("ok"):
                    logger.warning("Fallback succeeded without button `style` for %s", method)
                    return data2
                return data2
            except Exception as exc2:
                logger.exception("Fallback request failed for %s: %s", method, exc2)

    if not data.get("ok"):
        logger.warning("Telegram API error on %s: %s", method, data)
    return data


def send_message(
    chat_id: Any,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "HTML",
    disable_web_preview: bool = True,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "link_preview_options": {"is_disabled": disable_web_preview},
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return tg_post("sendMessage", payload)


def edit_message_text(
    chat_id: Any,
    message_id: int,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "HTML",
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": parse_mode,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return tg_post("editMessageText", payload)


def answer_callback(callback_id: str, text: str = "", show_alert: bool = False) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"callback_query_id": callback_id, "show_alert": show_alert}
    if text:
        payload["text"] = text[:200]
    return tg_post("answerCallbackQuery", payload)


def forward_message(to_chat_id: Any, from_chat_id: Any, message_id: int) -> Dict[str, Any]:
    return tg_post("forwardMessage", {
        "chat_id": to_chat_id,
        "from_chat_id": from_chat_id,
        "message_id": message_id,
    })


def copy_message(to_chat_id: Any, from_chat_id: Any, message_id: int, caption: Optional[str] = None) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "chat_id": to_chat_id,
        "from_chat_id": from_chat_id,
        "message_id": message_id,
    }
    if caption:
        payload["caption"] = caption[:1024]
        payload["parse_mode"] = "HTML"
    return tg_post("copyMessage", payload)


# ==============================================================================
# KEYBOARDS & UPI HELPERS
# ==============================================================================
def build_upi_intent_link(amount: str, note: str) -> str:
    pa = quote(UPI_ID)
    pn = quote(PAYEE_NAME)
    am = quote(amount)
    tn = quote(note)
    return f"upi://pay?pa={pa}&pn={pn}&am={am}&cu=INR&tn={tn}"


def build_main_menu_keyboard() -> Dict[str, Any]:
    rows: List[List[Dict[str, Any]]] = []
    for plan in PLANS:
        rows.append([{
            "text": f"{plan['emoji']} {plan['label']}",
            "callback_data": f"plan:{plan['id']}",
            "style": plan["style"],
        }])

    rows.append([{"text": "🧾 View Proofs", "url": PROOFS_URL, "style": "danger"}])
    rows.append([{"text": "▶ Watch Demo", "url": DEMO_URL, "style": "success"}])
    rows.append([
        {"text": "📖 How to Use", "callback_data": "how_to_use", "style": "danger"},
        {"text": "🎧 Support", "url": SUPPORT_URL, "style": "danger"},
    ])
    return {"inline_keyboard": rows}


def build_payment_keyboard(plan_id: str) -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": "📋 Copy UPI ID", "callback_data": f"copy:{plan_id}", "style": "primary"}],
            [
                {"text": "✅ I've Paid", "callback_data": f"paid:{plan_id}", "style": "success"},
                {"text": "❌ Cancel", "callback_data": "cancel_pay", "style": "danger"},
            ],
            [{"text": "⬅ Back to Plans", "callback_data": "back_menu", "style": "primary"}],
        ]
    }


def build_admin_review_keyboard(proof_id: str) -> Dict[str, Any]:
    return {
        "inline_keyboard": [[
            {"text": "✅ Approve & Send Link", "callback_data": f"adm_ok:{proof_id}", "style": "success"},
            {"text": "❌ Reject", "callback_data": f"adm_no:{proof_id}", "style": "danger"},
        ]]
    }


# ==============================================================================
# SCREENS / FLOWS
# ==============================================================================
def send_main_menu(chat_id: int, first_name: str = "there") -> None:
    text = (
        f"👋 <b>Hello, {first_name}!</b>

"
        "💎 <b>VIP Access Menu</b>
"
        "Neeche se apna plan select karo, UPI ID copy karo, aur payment ke baad "
        "<b>I've Paid</b> dabakar UTR / screenshot yahin bhej do."
    )
    send_message(chat_id, text, reply_markup=build_main_menu_keyboard())


def send_payment_screen(chat_id: int, plan_id: str, message_id: Optional[int] = None) -> None:
    plan = PLANS_BY_ID.get(plan_id)
    if not plan:
        send_main_menu(chat_id)
        return

    key = str(chat_id)
    USER_STATE.setdefault(key, {})
    USER_STATE[key]["selected_plan_id"] = plan_id
    USER_STATE[key]["awaiting_proof"] = False

    text = (
        f"📦 <b>Selected Plan:</b> {plan['emoji']} {plan['label']}
"
        f"💰 <b>Amount:</b> ₹{plan['price']}
"
        f"🏦 <b>UPI ID:</b> <code>{UPI_ID}</code>

"
        "<b>Steps:</b>
"
        "1. <b>Copy UPI ID</b> par tap karke UPI ID copy karo
"
        "2. GPay / PhonePe / Paytm / BHIM se ₹"
        f"{plan['price']} pay karo
"
        "3. Payment ke baad <b>I've Paid</b> dabao aur UTR / screenshot bhejo"
    )
    markup = build_payment_keyboard(plan_id)
    if message_id:
        edit_message_text(chat_id, message_id, text, reply_markup=markup)
    else:
        send_message(chat_id, text, reply_markup=markup)


def is_admin(chat_id: Any) -> bool:
    return bool(ADMIN_CHAT_ID) and str(chat_id) == str(ADMIN_CHAT_ID)


def handle_admin_command(chat_id: int, text: str) -> bool:
    if not is_admin(chat_id):
        return False

    cmd = text.strip().lower()
    if cmd == "/stats":
        summary = (
            "📊 <b>Bot Stats</b>
"
            f"• Starts: {STATS['starts']}
"
            f"• Plan clicks: {STATS['plan_clicks']}
"
            f"• I've Paid clicks: {STATS['paid_clicks']}
"
            f"• Proofs received: {STATS['proofs_received']}
"
            f"• Approved: {STATS['approved']}
"
            f"• Rejected: {STATS['rejected']}
"
            f"• Pending proofs: {len(PENDING_PROOFS)}"
        )
        send_message(chat_id, summary)
        return True

    if cmd == "/pending":
        if not PENDING_PROOFS:
            send_message(chat_id, "Koi pending proof nahi hai.")
            return True
        lines = ["⏳ <b>Pending Proofs:</b>"]
        for pid, info in list(PENDING_PROOFS.items())[-15:]:
            lines.append(
                f"• <code>{pid}</code> — User <code>{info['user_id']}</code> "
                f"({info['name']}) — {info['plan_label']}"
            )
        send_message(chat_id, "
".join(lines))
        return True

    if cmd.startswith("/approve "):
        pid = text.split(maxsplit=1)[1].strip()
        approve_proof(pid, chat_id)
        return True

    if cmd.startswith("/reject "):
        pid = text.split(maxsplit=1)[1].strip()
        reject_proof(pid, chat_id)
        return True

    return False


def approve_proof(proof_id: str, admin_chat_id: int) -> None:
    info = PENDING_PROOFS.pop(proof_id, None)
    if not info:
        send_message(admin_chat_id, f"⚠️ Proof <code>{proof_id}</code> nahi mila ya already processed hai.")
        return

    STATS["approved"] += 1
    user_id = info["user_id"]
    plan_label = info["plan_label"]

    send_message(
        user_id,
        "🎉 <b>Payment Approved!</b>

"
        f"Plan: <b>{plan_label}</b>
"
        f"VIP Channel Link: {CHANNEL_URL}

"
        "Koi dikkat aaye toh Support se sampark karein.",
    )
    send_message(admin_chat_id, f"✅ Approved <code>{proof_id}</code> for user <code>{user_id}</code>.")


def reject_proof(proof_id: str, admin_chat_id: int) -> None:
    info = PENDING_PROOFS.pop(proof_id, None)
    if not info:
        send_message(admin_chat_id, f"⚠️ Proof <code>{proof_id}</code> nahi mila ya already processed hai.")
        return

    STATS["rejected"] += 1
    user_id = info["user_id"]

    send_message(
        user_id,
        "❌ <b>Payment Not Verified</b>

"
        "Aapka UTR ya screenshot match nahi ho paya. Kripya sahi payment proof bhejein ya "
        f"<a href='{SUPPORT_URL}'>Support</a> par message karein.",
    )
    send_message(admin_chat_id, f"❌ Rejected <code>{proof_id}</code> for user <code>{user_id}</code>.")


# ==============================================================================
# MESSAGE & CALLBACK HANDLERS
# ==============================================================================
def handle_message(msg: Dict[str, Any]) -> None:
    chat = msg.get("chat", {})
    chat_id = chat.get("id")
    if chat_id is None:
        return

    user = msg.get("from", {})
    first_name = user.get("first_name", "there")
    username = user.get("username", "")
    text = (msg.get("text") or "").strip()

    if text.startswith("/start"):
        STATS["starts"] += 1
        USER_STATE[str(chat_id)] = {"awaiting_proof": False, "last_seen": int(time.time())}
        send_main_menu(chat_id, first_name)
        return

    if handle_admin_command(chat_id, text):
        return

    # Treat non-command text, photo, or document as payment proof
    has_proof_media = bool(msg.get("photo") or msg.get("document"))
    state = USER_STATE.get(str(chat_id), {})
    awaiting_proof = bool(state.get("awaiting_proof"))

    if text or has_proof_media:
        plan_id = state.get("selected_plan_id", "p1")
        plan_label = PLANS_BY_ID.get(plan_id, {}).get("label", "Selected Plan")
        proof_id = f"PRF{int(time.time())}{str(chat_id)[-3:]}"

        PENDING_PROOFS[proof_id] = {
            "proof_id": proof_id,
            "user_id": chat_id,
            "name": first_name,
            "username": username,
            "plan_id": plan_id,
            "plan_label": plan_label,
            "text": text,
            "created_at": int(time.time()),
        }
        STATS["proofs_received"] += 1
        USER_STATE.setdefault(str(chat_id), {})["awaiting_proof"] = False

        send_message(
            chat_id,
            "📩 <b>Proof Received!</b>

"
            f"Reference ID: <code>{proof_id}</code>
"
            f"Plan: <b>{plan_label}</b>
"
            "Verification ke baad aapko VIP channel link yahin mil jayega.",
        )

        if ADMIN_CHAT_ID:
            user_handle = f"@{username}" if username else "no username"
            admin_caption = (
                "🧾 <b>New Payment Proof</b>
"
                f"• ID: <code>{proof_id}</code>
"
                f"• User: {first_name} ({user_handle}) — <code>{chat_id}</code>
"
                f"• Plan: <b>{plan_label}</b>
"
                f"• UTR/Text: <code>{text or '[Media Attachment]'}</code>"
            )
            if has_proof_media:
                copy_message(ADMIN_CHAT_ID, chat_id, msg["message_id"], caption=admin_caption)
                send_message(
                    ADMIN_CHAT_ID,
                    f"Action for <code>{proof_id}</code>:",
                    reply_markup=build_admin_review_keyboard(proof_id),
                )
            else:
                send_message(
                    ADMIN_CHAT_ID,
                    admin_caption,
                    reply_markup=build_admin_review_keyboard(proof_id),
                )
        elif not awaiting_proof and text:
            send_main_menu(chat_id, first_name)


def handle_callback(cq: Dict[str, Any]) -> None:
    cq_id = cq.get("id", "")
    user = cq.get("from", {})
    first_name = user.get("first_name", "there")
    msg = cq.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")
    data = (cq.get("data") or "").strip()

    if chat_id is None:
        answer_callback(cq_id)
        return

    if data.startswith("plan:"):
        plan_id = data.split(":", 1)[1]
        STATS["plan_clicks"] += 1
        answer_callback(cq_id)
        send_payment_screen(chat_id, plan_id, message_id=message_id)
        return

    if data.startswith("copy:"):
        plan_id = data.split(":", 1)[1]
        plan = PLANS_BY_ID.get(plan_id, {})
        amount = plan.get("price", "")
        note = plan.get("label", "VIP Plan")
        upi_link = build_upi_intent_link(amount, note) if amount else ""
        answer_callback(cq_id, f"UPI ID: {UPI_ID}", show_alert=True)
        send_message(
            chat_id,
            f"📋 <b>UPI ID:</b> <code>{UPI_ID}</code>
"
            + (f"🔗 <a href='{upi_link}'>Open UPI App</a>" if upi_link else ""),
        )
        return

    if data.startswith("paid:"):
        plan_id = data.split(":", 1)[1]
        plan = PLANS_BY_ID.get(plan_id, {})
        plan_label = plan.get("label", "Selected Plan")

        STATS["paid_clicks"] += 1
        USER_STATE.setdefault(str(chat_id), {})
        USER_STATE[str(chat_id)]["selected_plan_id"] = plan_id
        USER_STATE[str(chat_id)]["awaiting_proof"] = True

        answer_callback(cq_id, "UTR / screenshot bhejein")
        send_message(
            chat_id,
            f"✅ <b>{plan_label}</b> ke liye apna <b>12-digit UTR number</b> ya "
            "<b>payment screenshot</b> yahin bhej do.

"
            f"Proofs / Updates: {PROOFS_URL}",
        )
        if ADMIN_CHAT_ID:
            send_message(
                ADMIN_CHAT_ID,
                f"🔔 User <b>{first_name}</b> (<code>{chat_id}</code>) clicked <b>I've Paid</b> for <b>{plan_label}</b>.",
            )
        return

    if data in ("cancel_pay", "back_menu"):
        USER_STATE.setdefault(str(chat_id), {})["awaiting_proof"] = False
        answer_callback(cq_id, "Menu")
        send_main_menu(chat_id, first_name)
        return

    if data == "how_to_use":
        answer_callback(
            cq_id,
            "1. Plan chuno  2. UPI ID copy karke pay karo  3. I've Paid dabakar UTR/screenshot bhejo.",
            show_alert=True,
        )
        return

    if data.startswith("adm_ok:"):
        if not is_admin(chat_id):
            answer_callback(cq_id, "Admin only", show_alert=True)
            return
        proof_id = data.split(":", 1)[1]
        answer_callback(cq_id, "Approved")
        approve_proof(proof_id, chat_id)
        return

    if data.startswith("adm_no:"):
        if not is_admin(chat_id):
            answer_callback(cq_id, "Admin only", show_alert=True)
            return
        proof_id = data.split(":", 1)[1]
        answer_callback(cq_id, "Rejected")
        reject_proof(proof_id, chat_id)
        return

    answer_callback(cq_id)


# ==============================================================================
# FLASK ROUTES
# ==============================================================================
@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "status": "ok",
        "service": "vip-telegram-bot",
        "style_enabled": ENABLE_BUTTON_STYLE,
        "plans_count": len(PLANS),
    }), 200


@app.route("/health", methods=["GET"])
def health():
    return "OK", 200


@app.route("/webhook", methods=["POST"])
def webhook():
    if WEBHOOK_SECRET:
        header_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if header_secret != WEBHOOK_SECRET:
            logger.warning("Rejected webhook request due to invalid secret token.")
            return jsonify({"ok": False, "error": "unauthorized"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"ok": True}), 200

    try:
        if "message" in payload:
            handle_message(payload["message"])
        elif "edited_message" in payload:
            handle_message(payload["edited_message"])
        elif "callback_query" in payload:
            handle_callback(payload["callback_query"])
    except Exception as exc:
        logger.exception("Unhandled error while processing update: %s", exc)

    return jsonify({"ok": True}), 200


@app.route("/setwebhook", methods=["GET", "POST"])
def set_webhook_endpoint():
    if not BOT_TOKEN:
        return jsonify({"ok": False, "error": "BOT_TOKEN missing"}), 400

    target_url = (request.args.get("url") or "").strip()
    if not target_url:
        host = request.headers.get("X-Forwarded-Host") or request.host
        scheme = request.headers.get("X-Forwarded-Proto", "https")
        target_url = f"{scheme}://{host}/webhook"

    params: Dict[str, Any] = {"url": target_url}
    if WEBHOOK_SECRET:
        params["secret_token"] = WEBHOOK_SECRET

    result = tg_post("setWebhook", params)
    return jsonify({"target_url": target_url, "telegram_response": result}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    logger.info("Starting Flask webhook server on port %s", port)
    app.run(host="0.0.0.0", port=port)
