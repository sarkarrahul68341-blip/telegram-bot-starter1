import io
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import qrcode
import requests
from flask import Flask, jsonify, request
from PIL import Image
from requests.adapters import HTTPAdapter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("vip_bot")

app = Flask(__name__)

# ==================== CONFIGURATION ====================
BOT_TOKEN = (os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
UPI_ID = os.environ.get("UPI_ID", "Puja6489@ptyes").strip()
BUSINESS_NAME = os.environ.get("BUSINESS_NAME", "All Max Content VIP").strip()
PAYEE_NAME = os.environ.get("PAYEE_NAME", BUSINESS_NAME).strip()

ADMIN_USER_ID = int(os.environ.get("ADMIN_USER_ID", "8776203848"))
ADMIN_CHAT_ID = (os.environ.get("ADMIN_CHAT_ID") or str(ADMIN_USER_ID)).strip()
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "").strip()
ENABLE_BUTTON_STYLE = os.environ.get("ENABLE_BUTTON_STYLE", "true").strip().lower() == "true"

ALERT_WEBHOOK_URL = os.environ.get("ALERT_WEBHOOK_URL", "").strip()
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()

SUPPORT_LINK = os.environ.get("SUPPORT_URL", "https://t.me/+T_Rwn6XiNPsyMDg9").strip()
PROOFS_LINK = os.environ.get("PROOFS_URL", "https://t.me/c/3812138504/23").strip()
PROOFS_CHANNEL_ID = os.environ.get("PROOFS_CHANNEL_ID", "-1003812138504").strip()
PERMANENT_CHANNEL_LINK = os.environ.get("CHANNEL_URL", "https://t.me/+w4MJrYfZ2zIyMTQ1").strip()
PERMANENT_BUTTON_NAME = "👑 𝐉𝐨𝐢𝐧 𝐎𝐟𝐟𝐢𝐜𝐢𝐚𝐥 𝐕𝐈𝐏 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 💎"

DEFAULT_PHOTO = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe"
SHARED_PACKAGE_PHOTO = "VIP New.jpg"

# Persistent JSON files
DEMO_CLIPS_FILE = "demo_clips.json"
USER_STATE_FILE = "user_state.json"
PENDING_APPROVALS_FILE = "pending_approvals.json"
CHAT_BOT_MSGS_FILE = "chat_bot_msgs.json"
SETTINGS_FILE = "bot_settings.json"
QR_CACHE_FILE = "qr_cache.json"
PHOTO_CACHE_FILE = "photo_cache.json"

_IO_LOCK = threading.RLock()
_HTTP_SESSION = requests.Session()
_HTTP_ADAPTER = HTTPAdapter(pool_connections=32, pool_maxsize=32, max_retries=1)
_HTTP_SESSION.mount("https://", _HTTP_ADAPTER)
_HTTP_SESSION.mount("http://", _HTTP_ADAPTER)
_BOT_MSG_MEMORY: Dict[str, List[int]] = {}

# ==================== 8 PREMIUM VIP PACKAGES ====================
PACKAGES: Dict[str, Dict[str, Any]] = {
    "file_1": {
        "name": "👑 01 All Mix Content VIP Access",
        "price": 249,
        "link": "https://t.me/+s4Zzmwni59diNjU1",
        "style": "primary",
        "details": (
            "• Full HD All-in-One Mix Collection\n"
            "• Daily New Updates & Exclusive Uploads\n"
            "• Lifetime Private Channel Access\n"
            "• Instant Automated Link Delivery"
        ),
    },
    "file_2": {
        "name": "🔥 02 Rap & Big File HD Vault",
        "price": 89,
        "link": "https://t.me/+_AILkUGhVnVkMzBl",
        "style": "danger",
        "details": (
            "• High-Quality Big File HD Vault\n"
            "• Curated Full-Length Uploads\n"
            "• Direct Fast Telegram Access\n"
            "• One-Time Payment, Lifetime Access"
        ),
    },
    "file_3": {
        "name": "❤️ 03 Mom & Son Exclusive Pack",
        "price": 45,
        "link": "https://t.me/+qjTxEmHC-z4wMzE1",
        "style": "primary",
        "details": (
            "• Dedicated Exclusive Pack Channel\n"
            "• Clean HD Organized Posts\n"
            "• Instant Access After Approval\n"
            "• Lifetime Private Membership"
        ),
    },
    "file_4": {
        "name": "🥵 04 Insta Viral Reels & Clips",
        "price": 40,
        "link": "https://t.me/+LmzeU14SK_I0MGY9",
        "style": "success",
        "details": (
            "• Trending Viral Reels & Short Clips\n"
            "• Fresh Regular Uploads\n"
            "• Fast Mobile-Friendly Playback\n"
            "• One-Time Payment, Lifetime Access"
        ),
    },
    "file_5": {
        "name": "🌊💦 05 Ganga Bath VIP Group",
        "price": 199,
        "link": "https://t.me/+jMs1EZ3RLSc1Yjhl",
        "style": "primary",
        "details": (
            "• Premium VIP Group Full Archive\n"
            "• Rare & Exclusive HD Videos\n"
            "• Priority Regular Updates\n"
            "• Lifetime Group Access"
        ),
    },
    "file_6": {
        "name": "🎥 06 Bath Camera Hidden Collection",
        "price": 55,
        "link": "https://t.me/+G4yBWASYMzYzOTc9",
        "style": "danger",
        "details": (
            "• Complete Hidden Collection Archive\n"
            "• High-Clarity Organized Clips\n"
            "• Instant Automated Channel Link\n"
            "• One-Time Payment, Lifetime Access"
        ),
    },
    "file_7": {
        "name": "⚡🔥 07 CP Girl Special Vault",
        "price": 65,
        "link": "https://t.me/+f9i3BlsoUeZiZmY1",
        "style": "success",
        "details": (
            "• Special Vault Curated Uploads\n"
            "• HD Quality Direct Streaming\n"
            "• Fast Approval & Instant Invite\n"
            "• Lifetime Private Channel Access"
        ),
    },
    "file_8": {
        "name": "🌟 08 Sister & Brother Special Pack",
        "price": 30,
        "link": "https://t.me/+BYOIdmg4w3c2MjQ1",
        "style": "primary",
        "details": (
            "• Budget Starter Special Pack\n"
            "• Organized HD Video Collection\n"
            "• Instant Link Delivery After Verify\n"
            "• One-Time Payment, Lifetime Access"
        ),
    },
}

DEFAULT_DEMO_CLIPS = {str(i): None for i in range(1, 11)}


# ==================== JSON STORAGE HELPERS ====================
def load_json_dict(filepath: str) -> Dict[str, Any]:
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def save_json_dict(filepath: str, data: Dict[str, Any]) -> None:
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def load_settings() -> Dict[str, str]:
    saved = load_json_dict(SETTINGS_FILE)
    return {
        "welcome_photo": saved.get("welcome_photo") or DEFAULT_PHOTO,
        "shared_package_photo": saved.get("shared_package_photo") or SHARED_PACKAGE_PHOTO,
    }


DYNAMIC_STORAGE = load_settings()
QR_FILE_ID_CACHE: Dict[str, str] = load_json_dict(QR_CACHE_FILE)
PHOTO_FILE_ID_CACHE: Dict[str, str] = load_json_dict(PHOTO_CACHE_FILE)
if DYNAMIC_STORAGE.get("welcome_photo") and DYNAMIC_STORAGE["welcome_photo"] != DEFAULT_PHOTO:
    PHOTO_FILE_ID_CACHE["welcome"] = DYNAMIC_STORAGE["welcome_photo"]
if DYNAMIC_STORAGE.get("shared_package_photo") and DYNAMIC_STORAGE["shared_package_photo"] != SHARED_PACKAGE_PHOTO:
    PHOTO_FILE_ID_CACHE["pkg"] = DYNAMIC_STORAGE["shared_package_photo"]


def _save_json_async(filepath: str, data: Dict[str, Any]) -> None:
    snapshot = json.loads(json.dumps(data))
    def _worker():
        with _IO_LOCK:
            try:
                tmp = f"{filepath}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(snapshot, f, indent=2)
                os.replace(tmp, filepath)
            except Exception:
                pass
    threading.Thread(target=_worker, daemon=True).start()


def save_setting(key: str, value: str) -> None:
    with _IO_LOCK:
        data = load_json_dict(SETTINGS_FILE)
        data[key] = value
        DYNAMIC_STORAGE[key] = value
        if key == "welcome_photo":
            PHOTO_FILE_ID_CACHE["welcome"] = value
            _save_json_async(PHOTO_CACHE_FILE, PHOTO_FILE_ID_CACHE)
        elif key == "shared_package_photo":
            PHOTO_FILE_ID_CACHE["pkg"] = value
            _save_json_async(PHOTO_CACHE_FILE, PHOTO_FILE_ID_CACHE)
        _save_json_async(SETTINGS_FILE, data)


def save_qr_cache(pkg_key: str, file_id: str) -> None:
    with _IO_LOCK:
        QR_FILE_ID_CACHE[pkg_key] = file_id
        _save_json_async(QR_CACHE_FILE, QR_FILE_ID_CACHE)


def save_photo_cache(key: str, file_id: str) -> None:
    if not file_id or file_id.startswith("http"):
        return
    with _IO_LOCK:
        PHOTO_FILE_ID_CACHE[key] = file_id
        _save_json_async(PHOTO_CACHE_FILE, PHOTO_FILE_ID_CACHE)


def load_demo_clips() -> Dict[str, Optional[str]]:
    clips = dict(DEFAULT_DEMO_CLIPS)
    saved = load_json_dict(DEMO_CLIPS_FILE)
    for i in range(1, 11):
        key = str(i)
        if key in saved and saved[key]:
            clips[key] = saved[key]
    return clips


def save_demo_clips(clips: Dict[str, Optional[str]]) -> None:
    save_json_dict(DEMO_CLIPS_FILE, clips)


DEMO_CLIPS = load_demo_clips()


def track_bot_message(chat_id: Any, message_id: Any) -> None:
    if not chat_id or not message_id:
        return
    key = str(chat_id)
    mid = int(message_id)
    with _IO_LOCK:
        ids = _BOT_MSG_MEMORY.get(key)
        if ids is None:
            data = load_json_dict(CHAT_BOT_MSGS_FILE)
            raw = data.get(key, [])
            ids = [int(x) for x in raw if isinstance(x, int) or (isinstance(x, str) and x.isdigit())]
        if mid not in ids:
            ids.append(mid)
        ids = ids[-12:]
        _BOT_MSG_MEMORY[key] = ids
        _save_json_async(CHAT_BOT_MSGS_FILE, _BOT_MSG_MEMORY)


def set_pending_payment(chat_id: Any, pkg_key: str) -> None:
    state = load_json_dict(USER_STATE_FILE)
    state[str(chat_id)] = {"pkg": pkg_key, "awaiting_screenshot": True}
    save_json_dict(USER_STATE_FILE, state)


def get_pending_payment(chat_id: Any) -> Optional[str]:
    state = load_json_dict(USER_STATE_FILE)
    entry = state.get(str(chat_id))
    if isinstance(entry, dict) and entry.get("awaiting_screenshot"):
        pkg_key = entry.get("pkg")
        if pkg_key in PACKAGES:
            return pkg_key
    return None


def clear_pending_payment(chat_id: Any) -> None:
    state = load_json_dict(USER_STATE_FILE)
    if str(chat_id) in state:
        del state[str(chat_id)]
        save_json_dict(USER_STATE_FILE, state)


def save_approval_request(req_id: str, payload: Dict[str, Any]) -> None:
    approvals = load_json_dict(PENDING_APPROVALS_FILE)
    approvals[req_id] = payload
    save_json_dict(PENDING_APPROVALS_FILE, approvals)


def pop_approval_request(req_id: str) -> Optional[Dict[str, Any]]:
    approvals = load_json_dict(PENDING_APPROVALS_FILE)
    item = approvals.pop(req_id, None)
    save_json_dict(PENDING_APPROVALS_FILE, approvals)
    return item


# ==================== RAW TELEGRAM API + BUTTON STYLE ====================
def _strip_button_styles(reply_markup: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not reply_markup or "inline_keyboard" not in reply_markup:
        return reply_markup
    cleaned_rows = []
    for row in reply_markup["inline_keyboard"]:
        cleaned_row = [{k: v for k, v in btn.items() if k != "style"} for btn in row]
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
        resp = _HTTP_SESSION.post(url, json=final_payload, timeout=8)
        data = resp.json()
    except Exception as exc:
        logger.exception("Telegram request failed for %s: %s", method, exc)
        return {"ok": False, "error": str(exc)}

    if not data.get("ok") and "reply_markup" in final_payload:
        desc = str(data.get("description", "")).lower()
        if "style" in desc or resp.status_code == 400:
            fallback_payload = dict(final_payload)
            fallback_payload["reply_markup"] = _strip_button_styles(final_payload["reply_markup"])
            try:
                resp2 = _HTTP_SESSION.post(url, json=fallback_payload, timeout=8)
                data2 = resp2.json()
                if data2.get("ok"):
                    logger.warning("Fallback succeeded without button style for %s", method)
                    return data2
                return data2
            except Exception as exc2:
                logger.exception("Fallback request failed for %s: %s", method, exc2)

    if not data.get("ok"):
        logger.warning("Telegram API error on %s: %s", method, data)
    return data


def tg_multipart(method: str, fields: Dict[str, Any], files: Dict[str, Any]) -> Dict[str, Any]:
    if not BOT_TOKEN:
        return {"ok": False, "error": "BOT_TOKEN missing"}
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    try:
        resp = _HTTP_SESSION.post(url, data=fields, files=files, timeout=12)
        return resp.json()
    except Exception as exc:
        logger.exception("Multipart Telegram request failed for %s: %s", method, exc)
        return {"ok": False, "error": str(exc)}


def send_message(
    chat_id: Any,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "Markdown",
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
    res = tg_post("sendMessage", payload)
    mid = (res.get("result") or {}).get("message_id")
    if mid:
        track_bot_message(chat_id, mid)
    return res


def edit_message_text(
    chat_id: Any,
    message_id: int,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "Markdown",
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


def edit_message_caption(
    chat_id: Any,
    message_id: int,
    caption: str,
    parse_mode: str = "Markdown",
) -> Dict[str, Any]:
    return tg_post(
        "editMessageCaption",
        {"chat_id": chat_id, "message_id": message_id, "caption": caption, "parse_mode": parse_mode},
    )


def delete_message(chat_id: Any, message_id: int) -> None:
    try:
        tg_post("deleteMessage", {"chat_id": chat_id, "message_id": message_id})
    except Exception:
        pass


def clear_previous_bot_messages(chat_id: Any, keep_ids: Optional[List[int]] = None, anchor_id: Optional[int] = None) -> None:
    keep_set = set(keep_ids or [])
    key = str(chat_id)
    with _IO_LOCK:
        ids = list(_BOT_MSG_MEMORY.get(key) or [])
        if not ids:
            data = load_json_dict(CHAT_BOT_MSGS_FILE)
            raw = data.get(key, [])
            ids = [int(x) for x in raw if isinstance(x, int) or (isinstance(x, str) and x.isdigit())]
        remaining = [mid for mid in ids if mid in keep_set]
        _BOT_MSG_MEMORY[key] = remaining
        _save_json_async(CHAT_BOT_MSGS_FILE, _BOT_MSG_MEMORY)

    candidates: List[int] = []
    for mid in ids[-3:]:
        if mid not in keep_set:
            candidates.append(mid)
    if isinstance(anchor_id, int) and anchor_id > 0 and anchor_id not in keep_set:
        candidates.append(anchor_id)
    to_delete = list(dict.fromkeys(candidates))
    if not to_delete:
        return

    def _worker():
        for mid in to_delete:
            delete_message(chat_id, mid)

    threading.Thread(target=_worker, daemon=True).start()


def answer_callback(callback_id: str, text: str = "", show_alert: bool = False) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"callback_query_id": callback_id, "show_alert": show_alert}
    if text:
        payload["text"] = text[:200]
    return tg_post("answerCallbackQuery", payload)


def send_photo_url_or_id(
    chat_id: Any,
    photo: str,
    caption: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "Markdown",
    disable_notification: bool = True,
) -> Dict[str, Any]:
    if photo and os.path.exists(photo):
        fields: Dict[str, Any] = {
            "chat_id": str(chat_id),
            "caption": caption,
            "parse_mode": parse_mode,
            "disable_notification": "true" if disable_notification else "false",
        }
        if reply_markup:
            fields["reply_markup"] = json.dumps(_apply_style_policy({"reply_markup": reply_markup})["reply_markup"])
        with open(photo, "rb") as f:
            res = tg_multipart("sendPhoto", fields, {"photo": (os.path.basename(photo), f, "image/jpeg")})
    else:
        cache_key = "welcome" if photo == DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO) else ("pkg" if photo == get_active_package_photo() else "")
        cached_id = PHOTO_FILE_ID_CACHE.get(cache_key) if cache_key else None
        photo_to_send = cached_id or photo
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "photo": photo_to_send,
            "caption": caption,
            "parse_mode": parse_mode,
            "disable_notification": disable_notification,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = tg_post("sendPhoto", payload)
        if not res.get("ok") and cached_id:
            payload["photo"] = photo
            res = tg_post("sendPhoto", payload)
        if res.get("ok") and cache_key and not cached_id:
            photos = (res.get("result") or {}).get("photo") or []
            if photos:
                save_photo_cache(cache_key, photos[-1]["file_id"])
    mid = (res.get("result") or {}).get("message_id")
    if mid:
        track_bot_message(chat_id, mid)
    return res


def send_video_file_id(
    chat_id: Any,
    video: str,
    caption: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "Markdown",
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "video": video,
        "caption": caption,
        "parse_mode": parse_mode,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    res = tg_post("sendVideo", payload)
    mid = (res.get("result") or {}).get("message_id")
    if mid:
        track_bot_message(chat_id, mid)
    return res


def download_telegram_file_bytes(file_id: str) -> Optional[bytes]:
    info = tg_post("getFile", {"file_id": file_id})
    file_path = ((info.get("result") or {}).get("file_path") or "").strip()
    if not file_path or not BOT_TOKEN:
        return None
    dl_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}"
    try:
        r = requests.get(dl_url, timeout=25)
        if r.status_code == 200:
            return r.content
    except Exception:
        pass
    return None


def send_phone_push_alert(title: str, message: str) -> None:
    target_url = None
    body_bytes = None
    headers = {}
    if NTFY_TOPIC:
        target_url = f"https://ntfy.sh/{urllib.parse.quote(NTFY_TOPIC)}"
        body_bytes = message.encode("utf-8")
        headers = {"Title": title[:120], "Priority": "urgent", "Tags": "money_with_wings,rotating_light"}
    elif ALERT_WEBHOOK_URL:
        target_url = ALERT_WEBHOOK_URL
        body_bytes = json.dumps({"title": title, "message": message}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
    if not target_url or body_bytes is None:
        return

    def _worker():
        try:
            req = urllib.request.Request(target_url, data=body_bytes, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=5):
                pass
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


# ==================== KEYBOARDS (STYLED) ====================
def btn(text: str, style: str, url: Optional[str] = None, callback_data: Optional[str] = None) -> Dict[str, Any]:
    item: Dict[str, Any] = {"text": text, "style": style}
    if url is not None:
        item["url"] = url
    if callback_data is not None:
        item["callback_data"] = callback_data
    return item


def nav_footer_rows() -> List[List[Dict[str, Any]]]:
    return [
        [btn("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", "primary", callback_data="main_menu")],
    ]


def build_main_menu_keyboard() -> Dict[str, Any]:
    rows: List[List[Dict[str, Any]]] = []
    for key, pkg in PACKAGES.items():
        rows.append([btn(f"{pkg['name']}  ━━  ₹{pkg['price']}", pkg["style"], callback_data=key)])
    rows.append([btn("🎬 🅵🆁🅴🅴 ..🅳🅴🅼🅾.. 🅽🅾🆆", "success", callback_data="demo_1")])
    rows.append([
        btn("🧾 Proofs", "primary", url=PROOFS_LINK),
        btn("🆘 support", "danger", url=SUPPORT_LINK),
    ])
    return {"inline_keyboard": rows}


def get_active_package_photo() -> str:
    photo = DYNAMIC_STORAGE.get("shared_package_photo") or SHARED_PACKAGE_PHOTO
    if photo and os.path.exists(photo):
        return photo
    return photo or DEFAULT_PHOTO


def generate_upi_qr_bytes(amount: int, order_id: Any) -> bytes:
    encoded_name = quote(PAYEE_NAME)
    encoded_note = quote(f"Order_{order_id}")
    upi_uri = f"upi://pay?pa={UPI_ID}&pn={encoded_name}&am={amount}&cu=INR&tn={encoded_note}"
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(upi_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.read()


def _contains_qr_code(image: Image.Image) -> bool:
    w, h = image.size
    gray = image.convert("L").resize((200, 200))
    pixels = list(gray.getdata())
    dark_count = sum(1 for p in pixels if p < 45)
    light_count = sum(1 for p in pixels if p > 210)
    if (dark_count + light_count) / len(pixels) > 0.88:
        return True
    if w > 200 and h > 200:
        sub_gray = image.convert("L").crop((int(w * 0.1), int(h * 0.15), int(w * 0.9), int(h * 0.75))).resize((120, 120))
        sub_px = list(sub_gray.getdata())
        sub_dark = sum(1 for p in sub_px if p < 45)
        sub_light = sum(1 for p in sub_px if p > 210)
        if (sub_dark + sub_light) / len(sub_px) > 0.90 and 0.15 < (sub_dark / len(sub_px)) < 0.75:
            return True
    return False


def is_valid_payment_screenshot_bytes(img_bytes: bytes):
    try:
        image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        width, height = image.size
        if width <= 0 or height <= 0:
            return False, "Galat image format! Kripya valid **Payment Screenshot** bhejein."
        if _contains_qr_code(image):
            return False, "QR Code image bhejna mana hai! Kripya payment karne ke baad **Payment Success Screenshot** bhejein."
        aspect_ratio = height / width
        if aspect_ratio < 1.25 or height < 500:
            return False, "Yeh payment screenshot nahi lag raha hai! Kripya phone ka **Payment Screenshot** bhejein."
        hsv = image.convert("HSV").resize((160, 160))
        sat_channel = list(hsv.getdata(1))
        high_sat = sum(1 for s in sat_channel if s > 150) / len(sat_channel)
        if high_sat > 0.35:
            return False, "Galat photo bheji gayi hai! Kripya sirf **Payment Screenshot** bhejein."
        return True, ""
    except Exception:
        return False, "Image check nahi ho payi! Kripya clear **Payment Screenshot** bhejein."


def get_demo_frame_caption(index: int, is_missing: bool = False) -> str:
    if is_missing:
        return "⏳ *Is demo slot mein abhi video clip upload nahi hui hai.*"
    if index == 10:
        return "👑 Saari premium collections unlock karne ke liye niche **Get Full Access** par click karein."
    return "🎬 *HD Creator Preview • Instant Access*"


def is_admin(user_id: Any) -> bool:
    return str(user_id) == str(ADMIN_USER_ID) or (bool(ADMIN_CHAT_ID) and str(user_id) == str(ADMIN_CHAT_ID))


def send_start_menu(chat_id: Any, anchor_id: Optional[int] = None) -> None:
    caption = (
        "👑✨ **𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐓𝐎 𝐀𝐋𝐋 𝐌𝐀𝐗 𝐂𝐎𝐍𝐓𝐄𝐍𝐓 𝐕𝐈𝐏** ✨👑\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔥 **50,000+ Bundle Access** • *Full HD VIP Collections*\n"
        "⚡ *Instant Automated Link Delivery After Verification*\n"
        "💎 *One-Time Payment • Lifetime Private Access*\n\n"
        "👇 Niche diye gaye **8 Premium VIP Packages** mein se apna pack chunein ya **Demo** dekhein:"
    )
    current_photo = DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO)
    res = send_photo_url_or_id(chat_id, current_photo, caption, reply_markup=build_main_menu_keyboard())
    if res.get("ok"):
        new_mid = (res.get("result") or {}).get("message_id")
        clear_previous_bot_messages(chat_id, keep_ids=[new_mid] if new_mid else None, anchor_id=anchor_id)


def handle_message(msg: Dict[str, Any]) -> None:
    chat_id = (msg.get("chat") or {}).get("id")
    if chat_id is None:
        return
    user = msg.get("from") or {}
    user_id = user.get("id", chat_id)
    first_name = user.get("first_name", "User")
    username = user.get("username", "")
    username_str = f"@{username}" if username else "No Username"
    text = (msg.get("text") or "").strip()

    if text.startswith("/start"):
        clear_pending_payment(chat_id)
        send_start_menu(chat_id, anchor_id=msg.get("message_id"))
        return

    if is_admin(user_id) and text.startswith("/setpkgphoto"):
        state = load_json_dict(USER_STATE_FILE)
        st = state.get(str(chat_id)) or {}
        pending_pid = st.get("pending_pkg_photo_id")
        if pending_pid:
            save_setting("shared_package_photo", pending_pid)
            st.pop("pending_pkg_photo_id", None)
            state[str(chat_id)] = st
            save_json_dict(USER_STATE_FILE, state)
            send_message(
                chat_id,
                f"✅👑 **Sabhi 8 Packages Ki Shared Photo Set Ho Gayi!**\n`{pending_pid}`",
                reply_markup={"inline_keyboard": nav_footer_rows()},
            )
            return
        send_message(
            chat_id,
            "🖼️ **SHARED PACKAGE PHOTO MANAGER**\n"
            "Ek photo bhejein jiske caption mein **`/setpkgphoto`** likha ho — wahi ek photo sabhi **8 packages** par set ho jayegi.",
            reply_markup={"inline_keyboard": nav_footer_rows()},
        )
        return

    # Admin commands
    if is_admin(user_id) and text.startswith("/setdemo"):
        parts = text.split()
        slot_num = None
        if len(parts) > 1:
            cleaned = parts[1].lower().replace("demo", "").strip()
            if cleaned.isdigit() and 1 <= int(cleaned) <= 10:
                slot_num = int(cleaned)
        video_obj = msg.get("video")
        if video_obj and slot_num:
            vid = video_obj["file_id"]
            DEMO_CLIPS[str(slot_num)] = vid
            save_demo_clips(DEMO_CLIPS)
            send_message(chat_id, f"✅💎 **Demo {slot_num} / 10 VIP Clip Set Ho Gayi Hai!**\n\n`{vid}`", reply_markup={"inline_keyboard": nav_footer_rows()})
            return
        send_message(
            chat_id,
            "🎬 **VIP DEMO MANAGER (1 – 10)**\nVideo bhejein aur uske baad **`demo 1`** se **`demo 10`** likhein.",
            reply_markup={
                "inline_keyboard": [
                    [btn("❌ 𝐂𝐚𝐧𝐜𝐞𝐥", "danger", callback_data="main_menu")],
                    [btn("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", "primary", callback_data="main_menu")],
                ]
            },
        )
        return

    # Admin video upload
    if is_admin(user_id) and msg.get("video"):
        vid = msg["video"]["file_id"]
        cap = (msg.get("caption") or "").strip().lower()
        if cap.startswith("/setdemo") or cap.startswith("demo"):
            cleaned = cap.replace("/setdemo", "").replace("demo", "").strip()
            if cleaned.isdigit() and 1 <= int(cleaned) <= 10:
                slot_num = int(cleaned)
                DEMO_CLIPS[str(slot_num)] = vid
                save_demo_clips(DEMO_CLIPS)
                send_message(chat_id, f"✅💎 **Demo {slot_num} / 10 Clip Direct Set Ho Gayi!**", reply_markup={"inline_keyboard": nav_footer_rows()})
                return
        state = load_json_dict(USER_STATE_FILE)
        st = state.get(str(chat_id)) or {}
        st["pending_demo_video_id"] = vid
        st["awaiting_demo_slot"] = True
        state[str(chat_id)] = st
        save_json_dict(USER_STATE_FILE, state)
        send_message(chat_id, "🎥 **Video Clip Receive Ho Gayi!**\nAb **`demo 1`** se **`demo 10`** tak likhein.", reply_markup={"inline_keyboard": nav_footer_rows()})
        return

    # Admin demo slot text
    if is_admin(user_id) and text:
        raw = text.lower()
        slot_num = None
        if raw.startswith("demo"):
            part = raw.replace("demo", "", 1).strip()
            if part.isdigit() and 1 <= int(part) <= 10:
                slot_num = int(part)
        state = load_json_dict(USER_STATE_FILE)
        st = state.get(str(chat_id)) or {}
        if slot_num is None and st.get("awaiting_demo_slot") and raw.isdigit() and 1 <= int(raw) <= 10:
            slot_num = int(raw)
        if slot_num is not None:
            vid = st.get("pending_demo_video_id")
            if not vid:
                send_message(chat_id, f"⚠️ Pehle **Demo {slot_num}** ke liye video bhejein, phir **`demo {slot_num}`** likhein.", reply_markup={"inline_keyboard": nav_footer_rows()})
                return
            DEMO_CLIPS[str(slot_num)] = vid
            save_demo_clips(DEMO_CLIPS)
            st.pop("pending_demo_video_id", None)
            st.pop("awaiting_demo_slot", None)
            state[str(chat_id)] = st
            save_json_dict(USER_STATE_FILE, state)
            send_message(chat_id, f"✅👑 **Demo {slot_num} / 10 Successfully Set!**", reply_markup={"inline_keyboard": nav_footer_rows()})
            return

    # Photo handler (admin settings + user payment screenshot)
    photos = msg.get("photo") or []
    if photos:
        best_photo = photos[-1]
        file_id = best_photo["file_id"]
        cap_lower = (msg.get("caption") or "").lower()

        if is_admin(user_id) and ("setpkgphoto" in cap_lower or "pkgphoto" in cap_lower):
            save_setting("shared_package_photo", file_id)
            send_message(
                chat_id,
                f"✅👑 **Sabhi 8 Packages Ki Shared Photo Set Ho Gayi!**\n`{file_id}`",
                reply_markup={"inline_keyboard": nav_footer_rows()},
            )
            return

        if is_admin(user_id) and "setphoto" in cap_lower:
            save_setting("welcome_photo", file_id)
            send_message(chat_id, f"✅👑 **Welcome Banner Photo Set Ho Gayi!**\n`{file_id}`", reply_markup={"inline_keyboard": nav_footer_rows()})
            return

        pending_pkg_key = get_pending_payment(chat_id)
        if not pending_pkg_key or pending_pkg_key not in PACKAGES:
            state = load_json_dict(USER_STATE_FILE)
            st = state.get(str(chat_id)) or {}
            last_pkg = st.get("last_pkg")
            if last_pkg in PACKAGES:
                pending_pkg_key = last_pkg
            else:
                send_message(
                    chat_id,
                    "❌ **𝐆𝐀𝐋𝐀𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓!** ❌\n"
                    "━━━━━━━━━━━━━━━━━━━━━━\n"
                    "💎 *Abhi aapne koi package select nahi kiya hai!*\n"
                    "Pehle niche menu se apna package chunein, **Pay Now** par click karke QR code se payment karein — uske baad screenshot bhejein. ⚡",
                    reply_markup={"inline_keyboard": nav_footer_rows()},
                )
                return

        img_bytes = download_telegram_file_bytes(file_id)
        is_valid, reject_reason = is_valid_payment_screenshot_bytes(img_bytes or b"")
        if not is_valid:
            send_message(
                chat_id,
                f"❌ **𝐆𝐀𝐋𝐀𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓!** ❌\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "💎 *Abhi aapne koi valid payment nahi kiya hai!*\n"
                f"⚠️ {reject_reason}\n"
                "Pehle QR scan karke payment complete karein, uske baad hi screenshot verify hoga. ⚡",
                reply_markup={"inline_keyboard": nav_footer_rows()},
            )
            return

        pkg = PACKAGES[pending_pkg_key]
        clear_pending_payment(chat_id)
        req_id = uuid.uuid4().hex[:10]
        ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %I:%M %p IST")

        clear_previous_bot_messages(chat_id)
        pending_res = send_message(
            chat_id,
            "✅💎 **𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓 𝐑𝐄𝐂𝐄𝐈𝐕𝐄𝐃 — 𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍 𝐈𝐍 𝐏𝐑𝐎𝐆𝐑𝐄𝐒𝐒** 💎✅\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "📌 **Status:** `PENDING` *(Real Payment Screenshot Under Review)*\n"
            f"🕒 **Sent Time:** `{ist_now}`\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **Amount:** **₹{pkg['price']}**\n"
            f"🔑 **Request ID:** `{req_id}`\n\n"
            "⚡ Dhanyawad! Aapka payment screenshot team ke paas verification ke liye bhej diya gaya hai. **Approve** hote hi aapka **Direct VIP Channel Link** yahan unlock ho jayega! 👑",
            reply_markup={"inline_keyboard": nav_footer_rows()},
        )
        pending_msg_id = (pending_res.get("result") or {}).get("message_id")

        save_approval_request(req_id, {
            "chat_id": chat_id,
            "user_id": user_id,
            "pkg_key": pending_pkg_key,
            "photo_file_id": file_id,
            "submitted_at": ist_now,
            "user_pending_msg_id": pending_msg_id,
        })

        admin_caption = (
            "🔔🚨 **𝐍𝐄𝐖 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓 𝐀𝐋𝐄𝐑𝐓!** 🚨🔔\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 **User:** {first_name} ({username_str})\n"
            f"🆔 **User ID:** `{user_id}`\n"
            f"🕒 **Sent Time:** `{ist_now}`\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **Amount:** **₹{pkg['price']}**\n"
            f"🔑 **Request ID:** `{req_id}`"
        )
        admin_kb = {
            "inline_keyboard": [[
                btn("✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞", "success", callback_data=f"adm_approve_{req_id}"),
                btn("❌ 𝐑𝐞𝐣𝐞𝐜𝐭", "danger", callback_data=f"adm_reject_{req_id}"),
            ]]
        }
        send_photo_url_or_id(ADMIN_CHAT_ID, file_id, admin_caption, reply_markup=admin_kb, disable_notification=False)
        send_phone_push_alert(
            title=f"New Payment Screenshot - ₹{pkg['price']}",
            message=f"{first_name} ({username_str}) sent screenshot for {pkg['name']} (₹{pkg['price']}) at {ist_now}. Req ID: {req_id}",
        )


def handle_callback(cq: Dict[str, Any]) -> None:
    cq_id = cq.get("id", "")
    user = cq.get("from") or {}
    user_id = user.get("id")
    msg = cq.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    msg_id = msg.get("message_id")
    data = (cq.get("data") or "").strip()

    answer_callback(cq_id)
    if chat_id is None:
        return

    if data == "main_menu":
        send_start_menu(chat_id, anchor_id=msg_id)
        return

    if data.startswith("adm_setdemo_"):
        if not is_admin(user_id):
            send_message(chat_id, "⛔ Sirf admin hi demo clips set kar sakta hai.")
            return
        slot = data.replace("adm_setdemo_", "", 1)
        state = load_json_dict(USER_STATE_FILE)
        st = state.get(str(chat_id)) or {}
        st["awaiting_demo_slot"] = True
        state[str(chat_id)] = st
        save_json_dict(USER_STATE_FILE, state)
        clear_previous_bot_messages(chat_id, anchor_id=msg_id)
        send_message(
            chat_id,
            f"🎬 **Admin Mode — Set Demo {slot} / 10**\nVideo bhejein aur uske baad `demo {slot}` likhein.",
            reply_markup={"inline_keyboard": nav_footer_rows()},
        )
        return

    if data.startswith("adm_approve_") or data.startswith("adm_reject_"):
        if not is_admin(user_id):
            send_message(chat_id, "⛔ Sirf admin hi payment approve ya reject kar sakta hai.")
            return
        is_approve = data.startswith("adm_approve_")
        req_id = data.replace("adm_approve_", "", 1) if is_approve else data.replace("adm_reject_", "", 1)
        req_item = pop_approval_request(req_id)
        if not req_item:
            if msg_id:
                edit_message_caption(chat_id, msg_id, (msg.get("caption") or "") + "\n\n⚠️ *Yeh request pehle hi process ho chuki hai.*")
            return
        target_chat_id = req_item.get("chat_id")
        pending_msg_id = req_item.get("user_pending_msg_id")
        sent_time = req_item.get("submitted_at", "")
        pkg = PACKAGES.get(req_item.get("pkg_key", ""))
        if not pkg or not target_chat_id:
            return

        if is_approve:
            if pending_msg_id:
                edit_message_text(
                    target_chat_id,
                    pending_msg_id,
                    "✅🟢 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃** 🟢✅\n━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 **Status:** `APPROVED`\n🕒 **Sent Time:** `{sent_time}`\n💎 **Unlocked Package:** {pkg['name']}",
                )
            clear_previous_bot_messages(target_chat_id, anchor_id=pending_msg_id)
            send_message(
                target_chat_id,
                "✅👑 **𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃!** 👑✅\n━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💎 **Unlocked Package:** {pkg['name']}\n"
                f"🔗 **Direct Channel Link:** {pkg['link']}\n"
                "⚡ Aapka payment verify ho gaya hai! Direct channel open karne ke liye niche button dabayein 👇",
                reply_markup={"inline_keyboard": [[btn("👑 𝐃𝐢𝐫𝐞𝐜𝐭 𝐕𝐈𝐏 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 💎", "success", url=pkg["link"])]] + nav_footer_rows()},
            )
            if PROOFS_CHANNEL_ID:
                proof_photo = req_item.get("photo_file_id")
                proof_caption = (
                    "✅ **𝐕𝐄𝐑𝐈𝐅𝐈𝐄𝐃 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐏𝐑𝐎𝐎𝐅**\n"
                    f"📦 **Package:** {pkg['name']}\n"
                    f"💰 **Amount:** ₹{pkg['price']}\n"
                    f"🕒 **Time:** `{sent_time}`"
                )
                if proof_photo:
                    send_photo_url_or_id(PROOFS_CHANNEL_ID, proof_photo, proof_caption)
                else:
                    send_message(PROOFS_CHANNEL_ID, proof_caption)
            if msg_id:
                edit_message_caption(chat_id, msg_id, (msg.get("caption") or "") + f"\n\n✅ **APPROVED** — Link sent for *{pkg['name']}*.")
        else:
            if pending_msg_id:
                edit_message_text(
                    target_chat_id,
                    pending_msg_id,
                    "❌🔴 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃** 🔴❌\n━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📌 **Status:** `REJECTED`\n🕒 **Sent Time:** `{sent_time}`\n📦 **Package:** {pkg['name']} (₹{pkg['price']})",
                )
            clear_previous_bot_messages(target_chat_id, anchor_id=pending_msg_id)
            send_message(
                target_chat_id,
                "❌ **𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃!** ❌\n━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📦 **Package:** {pkg['name']} (₹{pkg['price']})\n"
                "⚠️ Aapka payment screenshot verify nahi ho paya.",
                reply_markup={"inline_keyboard": [[btn("📸 𝐒𝐞𝐧𝐝 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", "primary", callback_data=f"send_ss_{req_item['pkg_key']}")]] + nav_footer_rows()},
            )
            if msg_id:
                edit_message_caption(chat_id, msg_id, (msg.get("caption") or "") + f"\n\n❌ **REJECTED** — User notified for *{pkg['name']}*.")
        return

    if data.startswith("demo_"):
        try:
            index = max(1, min(10, int(data.replace("demo_", ""))))
        except ValueError:
            index = 1
        rows: List[List[Dict[str, Any]]] = []
        nav_row = []
        if index > 1:
            nav_row.append(btn("⬅️ Previous", "primary", callback_data=f"demo_{index - 1}"))
        if index < 10:
            nav_row.append(btn("Next Preview ➡️", "success", callback_data=f"demo_{index + 1}"))
        if nav_row:
            rows.append(nav_row)
        if index == 10:
            rows.append([btn("👑 Get Full Access", "success", callback_data="file_1")])
        rows.append([btn("🏠 Main Menu", "primary", callback_data="main_menu")])
        rows.append([btn("Join Creator Channel", "success", url=PERMANENT_CHANNEL_LINK)])

        vid = DEMO_CLIPS.get(str(index))
        if vid:
            res = send_video_file_id(chat_id, vid, get_demo_frame_caption(index, False), reply_markup={"inline_keyboard": rows})
        else:
            res = send_photo_url_or_id(chat_id, DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO), get_demo_frame_caption(index, True), reply_markup={"inline_keyboard": rows})
        new_mid = (res.get("result") or {}).get("message_id")
        if res.get("ok"):
            clear_previous_bot_messages(chat_id, keep_ids=[new_mid] if new_mid else None, anchor_id=msg_id)
        return

    if data in PACKAGES:
        pkg = PACKAGES[data]
        st_map = load_json_dict(USER_STATE_FILE)
        st_entry = st_map.get(str(chat_id)) or {}
        st_entry["last_pkg"] = data
        st_map[str(chat_id)] = st_entry
        save_json_dict(USER_STATE_FILE, st_map)
        text = (
            "👑💎 **𝐒𝐄𝐋𝐄𝐂𝐓𝐄𝐃 𝐕𝐈𝐏 𝐏𝐀𝐂𝐊𝐀𝐆𝐄** 💎👑\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **VIP Price:** **₹{pkg['price']}** *(One-Time Access)*\n\n"
            f"{pkg['details']}\n\n"
            "⚡ Payment complete karne ke liye niche **Pay Now** par click karein 👇"
        )
        rows = [
            [btn(f"💳 𝐏𝐚𝐲 𝐍𝐨𝐰 ₹{pkg['price']} ⚡", "success", callback_data=f"pay_{data}")],
            [btn("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", "primary", callback_data="main_menu")],
        ]
        photo_src = get_active_package_photo()
        res = send_photo_url_or_id(chat_id, photo_src, text, reply_markup={"inline_keyboard": rows})
        if not res.get("ok"):
            logger.warning("Package photo failed (%s), falling back to DEFAULT_PHOTO", photo_src)
            res = send_photo_url_or_id(chat_id, DEFAULT_PHOTO, text, reply_markup={"inline_keyboard": rows})
            if not res.get("ok"):
                res = send_message(chat_id, text, reply_markup={"inline_keyboard": rows})
        new_mid = (res.get("result") or {}).get("message_id")
        if res.get("ok"):
            clear_previous_bot_messages(chat_id, keep_ids=[new_mid] if new_mid else None, anchor_id=msg_id)
        return

    if data.startswith("send_ss_"):
        file_key = data.replace("send_ss_", "", 1)
        pkg = PACKAGES.get(file_key)
        if not pkg:
            return
        clear_pending_payment(chat_id)
        set_pending_payment(chat_id, file_key)
        res_ss = send_message(
            chat_id,
            "📸💎 **𝐒𝐄𝐍𝐃 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓** 💎📸\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n💰 **Amount:** **₹{pkg['price']}**\n\n"
            "👇 Kripya apne payment ka **Screenshot Photo** isi chat mein bhejein.",
            reply_markup={"inline_keyboard": nav_footer_rows()},
        )
        new_mid = (res_ss.get("result") or {}).get("message_id")
        if res_ss.get("ok"):
            clear_previous_bot_messages(chat_id, keep_ids=[new_mid] if new_mid else None, anchor_id=msg_id)
        return

    if data.startswith("pay_"):
        file_key = data.replace("pay_", "", 1)
        pkg = PACKAGES.get(file_key)
        if not pkg:
            return
        clear_pending_payment(chat_id)
        set_pending_payment(chat_id, file_key)
        caption = (
            "💎📲 **𝐈𝐍𝐒𝐓𝐀𝐍𝐓 𝐔𝐏𝐈 𝐐𝐑 𝐂𝐇𝐄𝐂𝐊𝐎𝐔𝐓** 📲💎\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **Payable Amount:** **₹{pkg['price']}**\n"
            f"🏦 **UPI ID:** `{UPI_ID}`\n\n"
            f"1️⃣ QR Code scan karke **₹{pkg['price']}** pay karein.\n"
            "2️⃣ Payment ke baad **Send Payment Screenshot** dabayein ya photo bhejein! ⚡"
        )
        rows = [
            [btn("✅ 𝐕𝐞𝐫𝐢𝐟𝐲 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 / 𝐒𝐞𝐧𝐝 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", "success", callback_data=f"send_ss_{file_key}")],
            [btn("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", "primary", callback_data="main_menu")],
        ]
        # Fast path: send cached Telegram file_id if available
        cached_qr_id = QR_FILE_ID_CACHE.get(file_key)
        if cached_qr_id:
            res = send_photo_url_or_id(chat_id, cached_qr_id, caption, reply_markup={"inline_keyboard": rows})
            if res.get("ok"):
                new_mid = (res.get("result") or {}).get("message_id")
                clear_previous_bot_messages(chat_id, keep_ids=[new_mid] if new_mid else None, anchor_id=msg_id)
                return
            logger.warning("Cached QR file_id failed for %s, regenerating...", file_key)

        # First-time generation & upload, then cache file_id
        qr_bytes = generate_upi_qr_bytes(pkg["price"], file_key)
        fields = {
            "chat_id": str(chat_id),
            "caption": caption,
            "parse_mode": "Markdown",
            "reply_markup": json.dumps(_apply_style_policy({"reply_markup": {"inline_keyboard": rows}})["reply_markup"]),
        }
        res = tg_multipart("sendPhoto", fields, {"photo": ("qr.png", io.BytesIO(qr_bytes), "image/png")})
        if not res.get("ok"):
            logger.warning("QR multipart sendPhoto failed: %s", res)
            res_fb = send_message(chat_id, caption, reply_markup={"inline_keyboard": rows})
            if res_fb.get("ok"):
                new_mid = (res_fb.get("result") or {}).get("message_id")
                clear_previous_bot_messages(chat_id, keep_ids=[new_mid] if new_mid else None, anchor_id=msg_id)
        else:
            result = res.get("result") or {}
            mid = result.get("message_id")
            if mid:
                track_bot_message(chat_id, mid)
            photos = result.get("photo") or []
            if photos:
                save_qr_cache(file_key, photos[-1]["file_id"])
            clear_previous_bot_messages(chat_id, keep_ids=[mid] if mid else None, anchor_id=msg_id)


# ==================== FLASK ROUTES ====================
@app.route("/", methods=["GET", "HEAD"])
def home():
    return jsonify({"status": "ok", "style_enabled": ENABLE_BUTTON_STYLE, "packages": len(PACKAGES)}), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "packages": len(PACKAGES)}), 200


@app.route("/setwebhook", methods=["GET", "POST"])
def set_webhook_route():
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


@app.route("/webhook", methods=["POST"])
def webhook():
    if WEBHOOK_SECRET:
        header_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if header_secret != WEBHOOK_SECRET:
            return jsonify({"ok": False, "error": "unauthorized"}), 401
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"ok": True}), 200
    def _dispatch(upd: Dict[str, Any]) -> None:
        try:
            if "message" in upd:
                handle_message(upd["message"])
            elif "edited_message" in upd:
                handle_message(upd["edited_message"])
            elif "callback_query" in upd:
                handle_callback(upd["callback_query"])
        except Exception as exc:
            logger.exception("Unhandled error while processing update: %s", exc)

    threading.Thread(target=_dispatch, args=(payload,), daemon=True).start()
    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    logger.info("Starting Flask webhook server on port %s", port)
    app.run(host="0.0.0.0", port=port)
