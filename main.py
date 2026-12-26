import os
import io
import json
import uuid
import time
import hmac
import hashlib
import logging
import asyncio
import urllib.parse
import httpx
import qrcode
from PIL import Image
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from telegram.request import HTTPXRequest

# ==================== CONFIGURATION ====================

import threading
import urllib.request

ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "").strip()
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "").strip()


def send_phone_push_alert(title: str, message: str):
    """
    Sends an optional external push notification (e.g., ntfy.sh or webhook)
    without blocking the Telegram webhook thread.
    """
    target_url = None
    body_bytes = None
    headers = {}

    if NTFY_TOPIC:
        target_url = f"https://ntfy.sh/{urllib.parse.quote(NTFY_TOPIC)}"
        body_bytes = message.encode("utf-8")
        headers = {
            "Title": title[:120],
            "Priority": "urgent",
            "Tags": "money_with_wings,rotating_light",
        }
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

TELEGRAM_BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable set nahi hai!")

UPI_ID = os.getenv("UPI_ID", "Puja6489@ptyes")
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "All Max Content Bot")

SUPPORT_LINK = "https://t.me/+T_Rwn6XiNPsyMDg9"
YOUTUBER_VIP_WEBSITE_LINK = os.getenv("YOUTUBER_VIP_WEBSITE_LINK", "https://sarkarrahul68341-blip.github.io/youtuber-membership-collection/")
ADMIN_USER_ID = 8776203848

# Permanent Channel Button Link & Name
PERMANENT_CHANNEL_LINK = "https://t.me/+w4MJrYfZ2zIyMTQ1"
PERMANENT_BUTTON_NAME = "👑 𝐉𝐨𝐢𝐧 𝐎𝐟𝐟𝐢𝐜𝐢𝐚𝐥 𝐕𝐈𝐏 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 💎"

# Welcome (Main Menu) ki photo
DEFAULT_PHOTO = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe"

# Ek hi photo jo saare packages par hamesha set rahegi (URL, File ID, ya repo file name)
SHARED_PACKAGE_PHOTO = "VIP New.jpg"

# Data files
DEMO_CLIPS_FILE = "demo_clips.json"
USER_STATE_FILE = "user_state.json"
PENDING_APPROVALS_FILE = "pending_approvals.json"


CHAT_BOT_MSGS_FILE = "chat_bot_msgs.json"


def _load_chat_bot_msgs():
    return load_json_dict(CHAT_BOT_MSGS_FILE)


def _save_chat_bot_msgs(data):
    save_json_dict(CHAT_BOT_MSGS_FILE, data)


def track_bot_message(chat_id, message_id):
    if not chat_id or not message_id:
        return
    data = _load_chat_bot_msgs()
    key = str(chat_id)
    ids = data.get(key, [])
    if not isinstance(ids, list):
        ids = []
    if message_id not in ids:
        ids.append(message_id)
    data[key] = ids[-25:]
    _save_chat_bot_msgs(data)


async def clear_previous_bot_messages(bot, chat_id, keep_message_ids=None, anchor_message_id=None):
    keep_set = set(keep_message_ids or [])
    data = _load_chat_bot_msgs()
    key = str(chat_id)
    ids = data.get(key, [])
    if not isinstance(ids, list):
        ids = []

    candidate_ids = list(ids)
    if anchor_message_id and isinstance(anchor_message_id, int):
        for offset in range(1, 7):
            candidate_ids.append(anchor_message_id - offset)

    # Deduplicate preserving order
    seen = set()
    ordered_candidates = []
    for mid in candidate_ids:
        if isinstance(mid, int) and mid > 0 and mid not in keep_set and mid not in seen:
            seen.add(mid)
            ordered_candidates.append(mid)

    for mid in ordered_candidates:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=mid)
            await asyncio.sleep(0.04)
        except Exception:
            pass

    data[key] = [mid for mid in ids if mid in keep_set]
    _save_chat_bot_msgs(data)

# ==================== DEFAULT 10 DEMO CLIPS ====================
DEFAULT_DEMO_CLIPS = {str(i): None for i in range(1, 11)}


def load_json_dict(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def save_json_dict(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def load_demo_clips():
    clips = dict(DEFAULT_DEMO_CLIPS)
    saved = load_json_dict(DEMO_CLIPS_FILE)
    for i in range(1, 11):
        key = str(i)
        if key in saved and saved[key]:
            clips[key] = saved[key]
    return clips


def save_demo_clips(clips):
    save_json_dict(DEMO_CLIPS_FILE, clips)


DEMO_CLIPS = load_demo_clips()


def set_pending_payment(context, chat_id, pkg_key):
    context.user_data["pending_pkg"] = pkg_key
    state = load_json_dict(USER_STATE_FILE)
    state[str(chat_id)] = {
        "pkg": pkg_key,
        "awaiting_screenshot": True,
    }
    save_json_dict(USER_STATE_FILE, state)


def get_pending_payment(context, chat_id):
    state = load_json_dict(USER_STATE_FILE)
    entry = state.get(str(chat_id))
    if isinstance(entry, dict) and entry.get("awaiting_screenshot"):
        pkg_key = entry.get("pkg")
        if pkg_key in PACKAGES:
            return pkg_key
    return None


def clear_pending_payment(context, chat_id):
    context.user_data.pop("pending_pkg", None)
    state = load_json_dict(USER_STATE_FILE)
    if str(chat_id) in state:
        del state[str(chat_id)]
        save_json_dict(USER_STATE_FILE, state)


def save_approval_request(req_id, payload):
    approvals = load_json_dict(PENDING_APPROVALS_FILE)
    approvals[req_id] = payload
    save_json_dict(PENDING_APPROVALS_FILE, approvals)


def pop_approval_request(req_id):
    approvals = load_json_dict(PENDING_APPROVALS_FILE)
    item = approvals.pop(req_id, None)
    save_json_dict(PENDING_APPROVALS_FILE, approvals)
    return item


def _contains_qr_code(image: Image.Image) -> bool:
    # 1. pyzbar check on full image and center/main crop
    crops = [image]
    w, h = image.size
    if w > 200 and h > 200:
        crops.append(image.crop((0, int(h * 0.1), w, int(h * 0.85))))

    try:
        from pyzbar.pyzbar import decode as decode_qr
        for crop in crops:
            if decode_qr(crop):
                return True
    except ImportError:
        pass

    # 2. OpenCV QRCodeDetector check
    try:
        import cv2
        import numpy as np
        for crop in crops:
            arr = cv2.cvtColor(np.array(crop), cv2.COLOR_RGB2BGR)
            detector = cv2.QRCodeDetector()
            data_qr, points, _ = detector.detectAndDecode(arr)
            if data_qr or (points is not None and len(points) > 0):
                return True
    except Exception:
        pass

    # 3. Heuristic check for high-contrast black/white grid blocks
    gray = image.convert("L").resize((200, 200))
    pixels = list(gray.getdata())
    dark_count = sum(1 for p in pixels if p < 45)
    light_count = sum(1 for p in pixels if p > 210)
    bw_ratio = (dark_count + light_count) / len(pixels)
    if bw_ratio > 0.88:
        return True

    # Check if a large square sub-region is predominantly black/white QR-like block pattern
    sub_gray = image.convert("L").crop((int(w * 0.1), int(h * 0.15), int(w * 0.9), int(h * 0.75))).resize((120, 120))
    sub_px = list(sub_gray.getdata())
    sub_dark = sum(1 for p in sub_px if p < 45)
    sub_light = sum(1 for p in sub_px if p > 210)
    if (sub_dark + sub_light) / len(sub_px) > 0.90 and 0.15 < (sub_dark / len(sub_px)) < 0.75:
        return True

    return False


async def is_valid_payment_screenshot(bot, photo_obj):
    try:
        tg_file = await bot.get_file(photo_obj.file_id)
        img_bytes = await tg_file.download_as_bytearray()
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


DYNAMIC_STORAGE = {
    "welcome_photo": DEFAULT_PHOTO,
    "shared_package_photo": SHARED_PACKAGE_PHOTO,
}

# ==================== 8 PREMIUM VIP PACKAGES ====================
PACKAGES = {
    "file_1": {"name": "👑 01 All Mix Content VIP Access", "price": 249, "link": "https://t.me/+s4Zzmwni59diNjU1"},
    "file_2": {"name": "🔥 02 Rap & Big File HD Vault", "price": 89, "link": "https://t.me/+_AILkUGhVnVkMzBl"},
    "file_3": {"name": "❤️ 03 Mom & Son Exclusive Pack", "price": 45, "link": "https://t.me/+qjTxEmHC-z4wMzE1"},
    "file_4": {"name": "🥵 04 Insta Viral Reels & Clips", "price": 40, "link": "https://t.me/+LmzeU14SK_I0MGY9"},
    "file_5": {"name": "🌊💦 05 Ganga Bath VIP Group", "price": 199, "link": "https://t.me/+jMs1EZ3RLSc1Yjhl"},
    "file_6": {"name": "🎥 06 Bath Camera Hidden Collection", "price": 55, "link": "https://t.me/+G4yBWASYMzYzOTc9"},
    "file_7": {"name": "⚡🔥 07 CP Girl Special Vault", "price": 65, "link": "https://t.me/+f9i3BlsoUeZiZmY1"},
    "file_8": {"name": "🌟 08 Sister & Brother Special Pack", "price": 30, "link": "https://t.me/+BYOIdmg4w3c2MjQ1"},
}

app = Flask(__name__)


def get_active_package_photo():
    photo = DYNAMIC_STORAGE.get("shared_package_photo") or SHARED_PACKAGE_PHOTO
    if photo and os.path.exists(photo):
        return photo
    return photo or DEFAULT_PHOTO


def generate_upi_qr(amount, pkg_name, order_id):
    encoded_name = urllib.parse.quote(BUSINESS_NAME)
    encoded_note = urllib.parse.quote(f"Order_{order_id}")
    upi_uri = f"upi://pay?pa={UPI_ID}&pn={encoded_name}&am={amount}&cu=INR&tn={encoded_note}"

    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(upi_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    filename = f"qr_{order_id}.png"
    img.save(filename)
    return filename


def get_main_menu_keyboard():
    keyboard = []
    for key, pkg in PACKAGES.items():
        keyboard.append([
            InlineKeyboardButton(f"{pkg['name']}  ━━  ₹{pkg['price']}", callback_data=key)
        ])

    keyboard.append([InlineKeyboardButton("🎬 🅵🆁🅴🅴 ..🅳🅴🅼🅾.. 🅽🅾🆆 ", callback_data="demo_1")])
    keyboard.append([InlineKeyboardButton("💎 ━━ 𝟐𝟒/𝟕 𝐕𝐈𝐏 𝐇𝐞𝐥𝐩 & 𝐒𝐮𝐩𝐩𝐨𝐫𝐭 ━━ 💬", url=SUPPORT_LINK)])

    return InlineKeyboardMarkup(keyboard)


def get_demo_frame_caption(index: int, is_missing: bool = False) -> str:
    if is_missing:
        status_line = "⏳ *Is demo slot mein abhi video clip upload nahi hui hai.*"
    else:
        status_line = "💎 *Ultra-HD VIP Preview • Instant Access*"

    if index == 10:
        body = (
            f"{status_line}\n\n"
            "🏆 Yeh **Final Demo Clip (10 / 10)** hai!\n"
            "👑 Saari premium collections unlock karne ke liye niche **Get Full VIP Access** par click karein."
        )
    else:
        body = (
            f"{status_line}\n\n"
            f"✨ Aap abhi **VIP Demo #{index}** dekh rahe hain.\n"
            "▶️ Agli preview clip dekhne ke liye niche **Next Clip** dabaye!"
        )
    return f"🎬 **𝐕𝐈𝐏 𝐃𝐄𝐌𝐎 𝐒𝐇𝐎𝐖𝐂𝐀𝐒𝐄  •  {index} / 10** 💎\n━━━━━━━━━━━━━━━━━━━━━━\n{body}"


# ==================== HANDLERS ====================
async def start(update: Update, context):
    context.user_data.pop("awaiting_demo_slot", None)
    caption = (
        "👑✨ **𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐓𝐎 𝐀𝐋𝐋 𝐌𝐀𝐗 𝐕𝐈𝐏 𝐂𝐋𝐔𝐁** ✨👑\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "💎 *Exclusive HD Collections • Instant Automated Delivery*\n\n"
        "🔥 Niche diye gaye **Premium VIP Packages** mein se apna pasandida pack chunein ya pehle **Demo** dekhein 👇"
    )
    current_photo = DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO)

    if update.callback_query:
        query = update.callback_query
        cid = query.message.chat_id
        clicked_mid = query.message.message_id
        track_bot_message(cid, clicked_mid)
        await clear_previous_bot_messages(context.bot, cid, anchor_message_id=query.message.message_id if update.callback_query else (update.message.message_id if update.message else None))
        sent = await context.bot.send_photo(
            chat_id=cid,
            photo=current_photo,
            caption=caption,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="Markdown"
        )
        track_bot_message(cid, sent.message_id)
    else:
        cid = update.effective_chat.id
        await clear_previous_bot_messages(context.bot, cid)
        sent = await update.message.reply_photo(
            photo=current_photo,
            caption=caption,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="Markdown"
        )
        track_bot_message(cid, sent.message_id)


async def set_demo_command(update: Update, context):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ Sirf admin hi demo clips set kar sakta hai.")
        return

    args = context.args if context.args else []
    slot_num = None
    if args:
        cleaned = args[0].lower().replace("demo", "").strip()
        if cleaned.isdigit() and 1 <= int(cleaned) <= 10:
            slot_num = int(cleaned)

    if update.message.video and slot_num:
        video_file_id = update.message.video.file_id
        DEMO_CLIPS[str(slot_num)] = video_file_id
        save_demo_clips(DEMO_CLIPS)
        await update.message.reply_text(
            f"✅💎 **Demo {slot_num} / 10 VIP Clip Set Ho Gayi Hai!**\n\n"
            f"📋 **Saved File ID:**\n`{video_file_id}`",
            parse_mode="Markdown"
        )
        return

    context.user_data["awaiting_demo_slot"] = True
    await update.message.reply_text(
        "🎬✨ **𝐕𝐈𝐏 𝐃𝐄𝐌𝐎 𝐌𝐀𝐍𝐀𝐆𝐄𝐑 (𝟏 – 𝟏𝟎)** ✨🎬\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "1️⃣ Apne phone se **video clip** bhejein (ya `/setdemo 1` ke sath video bhejein).\n"
        "2️⃣ Video bhejne ke baad yahan likhein: **`demo 1`** se **`demo 10`** tak (jaise `demo 1`, `demo 5`, `demo 10`).\n"
        "3️⃣ Aapki clip turant us VIP Demo slot mein set ho jayegi! 💎",
        parse_mode="Markdown"
    )


async def handle_demo_slot_text(update: Update, context):
    if not update.message or not update.message.text:
        return

    if update.effective_user.id != ADMIN_USER_ID:
        return

    raw_text = update.message.text.strip().lower()
    slot_num = None
    if raw_text.startswith("demo"):
        part = raw_text.replace("demo", "", 1).strip()
        if part.isdigit() and 1 <= int(part) <= 10:
            slot_num = int(part)
    elif context.user_data.get("awaiting_demo_slot") and raw_text.isdigit() and 1 <= int(raw_text) <= 10:
        slot_num = int(raw_text)

    if slot_num is None:
        return

    pending_video_id = context.user_data.get("pending_demo_video_id")
    if not pending_video_id:
        await update.message.reply_text(
            f"⚠️ Pehle apne phone se **Demo {slot_num}** ke liye ek **video clip** bhejein, phir **`demo {slot_num}`** likhein! 🎬",
            parse_mode="Markdown"
        )
        return

    DEMO_CLIPS[str(slot_num)] = pending_video_id
    save_demo_clips(DEMO_CLIPS)
    context.user_data.pop("pending_demo_video_id", None)
    context.user_data.pop("awaiting_demo_slot", None)

    await update.message.reply_text(
        f"✅👑 **Demo {slot_num} / 10 Successfully Set!**\n\n"
        f"🎬 Ab jab koi **Demo Clip {slot_num}** kholega toh yeh video premium showcase mein play hogi! 💎",
        parse_mode="Markdown"
    )


async def process_photo_setting(update: Update, context):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ Sirf admin hi photo update kar sakta hai.")
        return

    if not update.message.photo:
        await update.message.reply_text("⚠️ Kripya photo ke sath `/setphoto` likhein.")
        return

    photo_file = update.message.photo[-1].file_id
    DYNAMIC_STORAGE["welcome_photo"] = photo_file

    await update.message.reply_text(
        f"✅👑 **Welcome Main Banner Photo Update Ho Gayi Hai!**\n\n"
        f"📋 **Is File ID ko copy karke `DEFAULT_PHOTO` par daal sakte hain:**\n\n`{photo_file}`",
        parse_mode="Markdown"
    )


async def process_shared_package_photo(update: Update, context):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ Sirf admin hi package photo update kar sakta hai.")
        return

    if not update.message.photo:
        await update.message.reply_text("⚠️ Kripya photo ke sath `/setpkgphoto` likhein.")
        return

    photo_file = update.message.photo[-1].file_id
    DYNAMIC_STORAGE["shared_package_photo"] = photo_file

    await update.message.reply_text(
        f"✅👑 **Saare 8 Packages Par Ek Hi Photo Set Ho Gayi Hai!**\n\n"
        f"📋 **Is File ID ko copy karke `SHARED_PACKAGE_PHOTO` par daal dein taaki hamesha yahi photo rahe:**\n\n`{photo_file}`",
        parse_mode="Markdown"
    )


async def handle_admin_video(update: Update, context):
    if not update.message or not update.message.video:
        return

    if update.effective_user.id != ADMIN_USER_ID:
        return

    caption_text = (update.message.caption or "").strip().lower()
    video_file_id = update.message.video.file_id

    if caption_text.startswith("/setdemo") or caption_text.startswith("setdemo") or caption_text.startswith("demo"):
        cleaned = caption_text.replace("/setdemo", "").replace("setdemo", "").replace("demo", "").strip()
        if cleaned.isdigit() and 1 <= int(cleaned) <= 10:
            slot_num = int(cleaned)
            DEMO_CLIPS[str(slot_num)] = video_file_id
            save_demo_clips(DEMO_CLIPS)
            await update.message.reply_text(
                f"✅💎 **Demo {slot_num} / 10 Clip Direct Set Ho Gayi!**\n\n"
                f"📋 **File ID:**\n`{video_file_id}`",
                parse_mode="Markdown"
            )
            return

    context.user_data["pending_demo_video_id"] = video_file_id
    context.user_data["awaiting_demo_slot"] = True

    await update.message.reply_text(
        "🎥✨ **Video Clip Receive Ho Gayi Hai!**\n\n"
        "Ab is clip ko kaunse slot par set karna hai, woh likhkar bhejein:\n"
        "👉 **`demo 1`** se **`demo 10`** tak (jaise **`demo 1`** ya **`demo 2`**) 💎",
        parse_mode="Markdown"
    )


async def button_handler(update: Update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "main_menu":
        await start(update, context)
        return

    # ==================== ADMIN APPROVE / REJECT ====================
    if data.startswith("adm_approve_") or data.startswith("adm_reject_"):
        if user_id != ADMIN_USER_ID:
            await query.message.reply_text("⛔ Sirf admin hi payment approve ya reject kar sakta hai.")
            return

        is_approve = data.startswith("adm_approve_")
        req_id = data.replace("adm_approve_", "", 1) if is_approve else data.replace("adm_reject_", "", 1)
        req_item = pop_approval_request(req_id)

        if not req_item:
            try:
                await query.edit_message_caption(
                    caption=(query.message.caption or "") + "\n\n⚠️ *Yeh request pehle hi process ho chuki hai.*",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
            return

        target_chat_id = req_item.get("chat_id")
        pending_msg_id = req_item.get("user_pending_msg_id")
        sent_time = req_item.get("submitted_at", "")
        pkg_key = req_item.get("pkg_key")
        pkg = PACKAGES.get(pkg_key)

        if not pkg or not target_chat_id:
            await query.message.reply_text("⚠️ Package ya user chat info missing hai.")
            return

        if is_approve:
            unlock_text = (
                "✅👑 **𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃!** 👑✅\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💎 **Unlocked Package:** {pkg['name']}\n"
                "⚡ Aapka payment verify ho gaya hai! Niche diye gaye button par click karke VIP Access Link kholein 👇"
            )
            unlock_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("👑 𝐎𝐩𝐞𝐧 𝐕𝐈𝐏 𝐀𝐜𝐜𝐞𝐬𝐬 𝐋𝐢𝐧𝐤 💎", url=pkg["link"])],
                [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
            ])
            if pending_msg_id:
                try:
                    await context.bot.edit_message_text(
                        chat_id=target_chat_id,
                        message_id=pending_msg_id,
                        text=(
                            "✅🟢 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃** 🟢✅\n"
                            "━━━━━━━━━━━━━━━━━━━━━━\n"
                            f"📌 **Status:** `APPROVED`\n"
                            + (f"🕒 **Sent Time:** `{sent_time}`\n" if sent_time else "")
                            + f"💎 **Unlocked Package:** {pkg['name']}"
                        ),
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass
            await clear_previous_bot_messages(context.bot, target_chat_id, anchor_message_id=pending_msg_id)
            app_sent = await context.bot.send_message(
                chat_id=target_chat_id,
                text=unlock_text,
                reply_markup=unlock_kb,
                parse_mode="Markdown"
            )
            if app_sent:
                track_bot_message(target_chat_id, app_sent.message_id)
            try:
                await query.edit_message_caption(
                    caption=(query.message.caption or "") + f"\n\n✅ **APPROVED** — Link sent for *{pkg['name']}*.",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
        else:
            reject_text = (
                "❌ **𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃!** ❌\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📦 **Package:** {pkg['name']} (₹{pkg['price']})\n"
                "⚠️ Aapka payment screenshot verify nahi ho paya. Kripya sahi payment screenshot bhejein ya support se sampark karein."
            )
            reject_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("📸 𝐒𝐞𝐧𝐝 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", callback_data=f"send_ss_{pkg_key}")],
                [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
            ])
            if pending_msg_id:
                try:
                    await context.bot.edit_message_text(
                        chat_id=target_chat_id,
                        message_id=pending_msg_id,
                        text=(
                            "❌🔴 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃** 🔴❌\n"
                            "━━━━━━━━━━━━━━━━━━━━━━\n"
                            f"📌 **Status:** `REJECTED`\n"
                            + (f"🕒 **Sent Time:** `{sent_time}`\n" if sent_time else "")
                            + f"📦 **Package:** {pkg['name']} (₹{pkg['price']})"
                        ),
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass
            await clear_previous_bot_messages(context.bot, target_chat_id, anchor_message_id=pending_msg_id)
            rej_sent = await context.bot.send_message(
                chat_id=target_chat_id,
                text=reject_text,
                reply_markup=reject_kb,
                parse_mode="Markdown"
            )
            if rej_sent:
                track_bot_message(target_chat_id, rej_sent.message_id)
            try:
                await query.edit_message_caption(
                    caption=(query.message.caption or "") + f"\n\n❌ **REJECTED** — User notified for *{pkg['name']}*.",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
        return

    if data.startswith("demo_"):
        try:
            index = int(data.replace("demo_", ""))
        except ValueError:
            index = 1
        index = max(1, min(10, index))

        nav_buttons = []
        row = []
        if index > 1:
            row.append(InlineKeyboardButton("⬅️ 𝐏𝐫𝐞𝐯𝐢𝐨𝐮𝐬", callback_data=f"demo_{index - 1}"))
        if index < 10:
            row.append(InlineKeyboardButton("𝐍𝐞𝐱𝐭 𝐂𝐥𝐢𝐩 ➡️", callback_data=f"demo_{index + 1}"))

        if row:
            nav_buttons.append(row)

        if index == 10:
            nav_buttons.append([
                InlineKeyboardButton("👑 𝐆𝐞𝐭 𝐅𝐮𝐥𝐥 𝐕𝐈𝐏 𝐀𝐜𝐜𝐞𝐬𝐬 💎", callback_data="file_1")
            ])

        nav_buttons.append([InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")])
        nav_buttons.append([InlineKeyboardButton(PERMANENT_BUTTON_NAME, url=PERMANENT_CHANNEL_LINK)])

        keyboard = InlineKeyboardMarkup(nav_buttons)

        cid = query.message.chat_id
        track_bot_message(cid, query.message.message_id)
        await clear_previous_bot_messages(context.bot, cid)

        video_file_id = DEMO_CLIPS.get(str(index))
        current_photo = DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO)
        sent_msg = None

        if video_file_id:
            caption = get_demo_frame_caption(index, is_missing=False)
            try:
                sent_msg = await context.bot.send_video(
                    chat_id=cid,
                    video=video_file_id,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
            except Exception as e:
                sent_msg = await context.bot.send_message(
                    chat_id=cid,
                    text=get_demo_frame_caption(index, is_missing=True) + f"\n\n❌ Video error: `{str(e)}`",
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
        else:
            caption = get_demo_frame_caption(index, is_missing=True)
            sent_msg = await context.bot.send_photo(
                chat_id=cid,
                photo=current_photo,
                caption=caption,
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
        if sent_msg:
            track_bot_message(cid, sent_msg.message_id)
        return

    if data in PACKAGES:
        pkg = PACKAGES[data]
        shared_photo = get_active_package_photo()

        text = (
            "👑💎 **𝐒𝐄𝐋𝐄𝐂𝐓𝐄𝐃 𝐕𝐈𝐏 𝐏𝐀𝐂𝐊𝐀𝐆𝐄** 💎👑\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **VIP Price:** **₹{pkg['price']}** *(One-Time Access)*\n"
            "⚡ **Delivery:** Instant Automated Link\n\n"
            "✨ Payment complete karne ke liye niche **Pay Now** par click karein 👇"
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"💳 𝐏𝐚𝐲 𝐍𝐨𝐰 ₹{pkg['price']} ⚡", callback_data=f"pay_{data}")],
            [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
        ])

        cid = query.message.chat_id
        track_bot_message(cid, query.message.message_id)
        await clear_previous_bot_messages(context.bot, cid)
        sent_msg = None

        try:
            if shared_photo and os.path.exists(shared_photo):
                with open(shared_photo, "rb") as photo_file:
                    sent_msg = await context.bot.send_photo(
                        chat_id=cid,
                        photo=photo_file,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode="Markdown"
                    )
            else:
                sent_msg = await context.bot.send_photo(
                    chat_id=cid,
                    photo=shared_photo,
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
        except Exception as e:
            sent_msg = await context.bot.send_message(
                chat_id=cid,
                text=text + f"\n\n*(Error: {str(e)})*",
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
        if sent_msg:
            track_bot_message(cid, sent_msg.message_id)
        return

    elif data.startswith("send_ss_"):
        file_key = data.replace("send_ss_", "", 1)
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.")
            return

        clear_pending_payment(context, query.message.chat_id)
        set_pending_payment(context, query.message.chat_id, file_key)
        prompt_text = (
            "📸💎 **𝐒𝐄𝐍𝐃 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓** 💎📸\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **Amount:** **₹{pkg['price']}**\n\n"
            "👇 Kripya apne payment ka **Screenshot Photo** (gallery se image) isi chat mein bhejein. "
            "Admin approve karte hi aapko **VIP Access Link** mil jayega!"
        )
        prompt_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
        ])
        cid = query.message.chat_id
        track_bot_message(cid, query.message.message_id)
        await clear_previous_bot_messages(context.bot, cid)
        sent_msg = await context.bot.send_message(
            chat_id=cid,
            text=prompt_text,
            reply_markup=prompt_kb,
            parse_mode="Markdown"
        )
        if sent_msg:
            track_bot_message(cid, sent_msg.message_id)
        return

    elif data.startswith("pay_"):
        file_key = data.replace("pay_", "", 1)
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.")
            return

        clear_pending_payment(context, query.message.chat_id)
        set_pending_payment(context, query.message.chat_id, file_key)
        qr_file_path = None

        try:
            qr_file_path = generate_upi_qr(pkg["price"], pkg["name"], user_id)
            caption = (
                "💎📲 **𝐈𝐍𝐒𝐓𝐀𝐍𝐓 𝐔𝐏𝐈 𝐐𝐑 𝐂𝐇𝐄𝐂𝐊𝐎𝐔𝐓** 📲💎\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📦 **Package:** {pkg['name']}\n"
                f"💰 **Payable Amount:** **₹{pkg['price']}**\n"
                f"🏦 **UPI ID:** `{UPI_ID}`\n\n"
                f"1️⃣ Upar diye gaye QR Code ko scan karke **₹{pkg['price']}** pay karein.\n"
                "2️⃣ Payment ke baad niche **Send Payment Screenshot** button dabayein ya seedha screenshot isi chat mein bhejein! ⚡"
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("📷 𝐒𝐞𝐧𝐝 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", callback_data=f"send_ss_{file_key}")],
                [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
            ])

            cid = query.message.chat_id
            track_bot_message(cid, query.message.message_id)
            await clear_previous_bot_messages(context.bot, cid)

            with open(qr_file_path, "rb") as photo:
                sent_msg = await context.bot.send_photo(
                    chat_id=cid,
                    photo=photo,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
            if sent_msg:
                track_bot_message(cid, sent_msg.message_id)
        except Exception as e:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=f"❌ Error generating QR code: {str(e)}"
            )
        finally:
            if qr_file_path and os.path.exists(qr_file_path):
                try:
                    os.remove(qr_file_path)
                except Exception:
                    pass
        return


async def handle_media(update: Update, context):
    if not update.message or not update.message.photo:
        return

    caption_text = (update.message.caption or "").lower()

    if "setpkgphoto" in caption_text or "pkgphoto" in caption_text:
        await process_shared_package_photo(update, context)
        return

    if "setphoto" in caption_text:
        await process_photo_setting(update, context)
        return

    pending_pkg_key = get_pending_payment(context, update.message.chat_id)
    if not pending_pkg_key or pending_pkg_key not in PACKAGES:
        r_msg = await update.message.reply_text(
            "❌ **REJECTED!** Kripya pehle package chunein aur **Pay Now** par click karke QR checkout open karein, uske baad payment screenshot bhejein.",
            parse_mode="Markdown"
        )
        if r_msg:
            track_bot_message(update.message.chat_id, r_msg.message_id)
        return

    best_photo = update.message.photo[-1]
    is_valid, reject_reason = await is_valid_payment_screenshot(context.bot, best_photo)
    if not is_valid:
        r_msg2 = await update.message.reply_text(
            f"❌ **PAYMENT SCREENSHOT REJECTED!**\n━━━━━━━━━━━━━━━━━━━━━━\n⚠️ {reject_reason}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
            ]),
            parse_mode="Markdown"
        )
        if r_msg2:
            track_bot_message(update.message.chat_id, r_msg2.message_id)
        return

    pkg = PACKAGES[pending_pkg_key]
    clear_pending_payment(context, update.message.chat_id)

    req_id = uuid.uuid4().hex[:10]
    sender = update.effective_user
    username_str = f"@{sender.username}" if sender and sender.username else "No Username"
    full_name_str = sender.full_name if sender and sender.full_name else "User"

    from datetime import datetime, timezone, timedelta
    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %I:%M %p IST")

    save_approval_request(req_id, {
        "chat_id": update.message.chat_id,
        "user_id": sender.id if sender else None,
        "pkg_key": pending_pkg_key,
        "photo_file_id": best_photo.file_id,
        "submitted_at": ist_now,
    })

    admin_caption = (
        "🔔🚨 **𝐍𝐄𝐖 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓 𝐀𝐋𝐄𝐑𝐓!** 🚨🔔\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 **User:** {full_name_str} ({username_str})\n"
        f"🆔 **User ID:** `{sender.id if sender else 'N/A'}`\n"
        f"🕒 **Sent Time:** `{ist_now}`\n"
        f"📦 **Package:** {pkg['name']}\n"
        f"💰 **Amount:** **₹{pkg['price']}**\n"
        f"🔑 **Request ID:** `{req_id}`\n\n"
        "👇 Niche se **Approve** ya **Reject** chunein:"
    )
    admin_kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ 𝐀𝐩𝐩𝐫𝐨𝐯𝐞", callback_data=f"adm_approve_{req_id}"),
            InlineKeyboardButton("❌ 𝐑𝐞𝐣𝐞𝐜𝐭", callback_data=f"adm_reject_{req_id}"),
        ]
    ])

    await context.bot.send_photo(
        chat_id=ADMIN_USER_ID,
        photo=best_photo.file_id,
        caption=admin_caption,
        reply_markup=admin_kb,
        parse_mode="Markdown",
        disable_notification=False
    )

    send_phone_push_alert(
        title=f"New Payment Screenshot - ₹{pkg['price']}",
        message=f"{full_name_str} ({username_str}) sent screenshot for {pkg['name']} (₹{pkg['price']}) at {ist_now}. Req ID: {req_id}"
    )

    cid = update.message.chat_id
    await clear_previous_bot_messages(context.bot, cid)
    pending_msg = await update.message.reply_text(
        "⏳🟡 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐏𝐄𝐍𝐃𝐈𝐍𝐆 𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍** 🟡⏳\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 **Status:** `PENDING` *(Awaiting Admin Approval)*\n"
        f"🕒 **Sent Time:** `{ist_now}`\n"
        f"📦 **Package:** {pkg['name']}\n"
        f"💰 **Amount:** **₹{pkg['price']}**\n"
        f"🔑 **Request ID:** `{req_id}`\n\n"
        "⏳ Aapka screenshot review ke liye bhej diya gaya hai. **Approve** hote hi yahan **VIP Access Link** unlock ho jayega!",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
        ]),
        parse_mode="Markdown"
    )

    track_bot_message(cid, pending_msg.message_id)
    # Save pending_msg_id so it can be updated when admin approves or rejects
    approvals = load_json_dict(PENDING_APPROVALS_FILE)
    if req_id in approvals:
        approvals[req_id]["user_pending_msg_id"] = pending_msg.message_id
        save_json_dict(PENDING_APPROVALS_FILE, approvals)


def create_bot_application():
    # retries covers failures while connecting (TCP and TLS), before anything is
    # sent, so a retry can never deliver a message twice.
    transport = httpx.AsyncHTTPTransport(
        retries=3,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=20),
    )
    telegram_request = HTTPXRequest(httpx_kwargs={"transport": transport})
    bot_app = Application.builder().token(TELEGRAM_BOT_TOKEN).request(telegram_request).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(CommandHandler("setphoto", process_photo_setting))
    bot_app.add_handler(CommandHandler("setpkgphoto", process_shared_package_photo))
    bot_app.add_handler(CommandHandler("setdemo", set_demo_command))
    bot_app.add_handler(CallbackQueryHandler(button_handler))
    bot_app.add_handler(MessageHandler(filters.VIDEO, handle_admin_video))
    bot_app.add_handler(MessageHandler(filters.PHOTO, handle_media))
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_demo_slot_text))
    return bot_app


# ==================== BOT RUNTIME ====================
# One bot per worker process, on one event loop that lives as long as the process,
# so connections and context.user_data survive between updates.
_loop = None
_loop_lock = threading.Lock()
_bot_app = None
_bot_app_lock = None


def run_in_bot_loop(coro):
    global _loop
    with _loop_lock:
        if _loop is None:
            _loop = asyncio.new_event_loop()
            threading.Thread(target=_loop.run_forever, daemon=True).start()
    return asyncio.run_coroutine_threadsafe(coro, _loop).result()


async def get_bot_application():
    global _bot_app, _bot_app_lock
    if _bot_app_lock is None:
        _bot_app_lock = asyncio.Lock()
    async with _bot_app_lock:
        if _bot_app is None:
            bot_app = create_bot_application()
            try:
                await bot_app.initialize()
            except Exception:
                await bot_app.shutdown()
                raise
            _bot_app = bot_app
    return _bot_app


async def process_update_async(json_data):
    bot_app = await get_bot_application()
    await bot_app.process_update(Update.de_json(json_data, bot_app.bot))


# ==================== WEBHOOK REGISTRATION ====================
WEBHOOK_PATH = "/webhook"
# Telegram sends this back in a header, which proves a request really came from it.
# Derived from the token so there is no extra variable to configure.
WEBHOOK_SECRET = hmac.new(TELEGRAM_BOT_TOKEN.encode(), b"telegram-webhook", hashlib.sha256).hexdigest()


async def register_webhook(domain):
    bot = (await get_bot_application()).bot
    current_url = (await bot.get_webhook_info()).url
    # Another deployment using the same token (a preview, a local run) must not
    # take the webhook away from the one that owns it.
    if current_url and urllib.parse.urlsplit(current_url).hostname != domain.lower():
        logging.warning("Webhook belongs to another host; leaving it unchanged.")
        return
    await bot.set_webhook(url=f"https://{domain}{WEBHOOK_PATH}", secret_token=WEBHOOK_SECRET)
    logging.warning("Telegram webhook registered at https://%s%s", domain, WEBHOOK_PATH)


def _register_webhook_until_done(domain):
    delay = 2
    while True:
        try:
            run_in_bot_loop(register_webhook(domain))
            return
        except Exception as e:
            # Only the class name: error text could include the token.
            logging.error("Webhook registration failed (%s); retrying in %ss", type(e).__name__, delay)
            time.sleep(delay)
            delay = min(delay * 2, 300)


# WEBHOOK_DOMAIN overrides Railway's domain, for a webhook on a custom domain.
_webhook_domain = os.getenv("WEBHOOK_DOMAIN") or os.getenv("RAILWAY_PUBLIC_DOMAIN")
if _webhook_domain and os.getenv("RAILWAY_SERVICE_ID"):
    threading.Thread(target=_register_webhook_until_done, args=(_webhook_domain,), daemon=True).start()


# ==================== FLASK ROUTES ====================
@app.route("/")
def home():
    return "Telegram Bot Webhook Server is Running!"


@app.route(WEBHOOK_PATH, methods=["POST"])
def webhook():
    received = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(received.encode(), WEBHOOK_SECRET.encode()):
        return "Forbidden", 403
    run_in_bot_loop(process_update_async(request.get_json(force=True)))
    return "OK", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
