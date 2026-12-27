import os
import io
import json
import uuid
import asyncio
import urllib.parse
import threading
import urllib.request
from datetime import datetime, timezone, timedelta

import qrcode
from PIL import Image
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

# ==================== CONFIGURATION ====================

ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "").strip()
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "").strip()

TELEGRAM_BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable set nahi hai!")

UPI_ID = os.getenv("UPI_ID", "Puja6489@ptyes")
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "All Max Content VIP")

SUPPORT_LINK = "https://t.me/+T_Rwn6XiNPsyMDg9"
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "8776203848"))

PERMANENT_CHANNEL_LINK = "https://t.me/+w4MJrYfZ2zIyMTQ1"
PERMANENT_BUTTON_NAME = "👑 𝐉𝐨𝐢𝐧 𝐎𝐟𝐟𝐢𝐜𝐢𝐚𝐥 𝐕𝐈𝐏 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 💎"

DEFAULT_PHOTO = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe"
SHARED_PACKAGE_PHOTO = "VIP New.jpg"

# Persistent JSON files
DEMO_CLIPS_FILE = "demo_clips.json"
USER_STATE_FILE = "user_state.json"
PENDING_APPROVALS_FILE = "pending_approvals.json"
CHAT_BOT_MSGS_FILE = "chat_bot_msgs.json"
SETTINGS_FILE = "bot_settings.json"

# ==================== 8 PREMIUM VIP PACKAGES ====================
PACKAGES = {
    "file_1": {
        "name": "👑 01 All Mix Content VIP Access",
        "price": 249,
        "link": "https://t.me/+s4Zzmwni59diNjU1",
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
        "details": (
            "• Budget Starter Special Pack\n"
            "• Organized HD Video Collection\n"
            "• Instant Link Delivery After Verify\n"
            "• One-Time Payment, Lifetime Access"
        ),
    },
}

DEFAULT_DEMO_CLIPS = {str(i): None for i in range(1, 11)}


# ==================== COMMON FOOTER BUTTONS ====================
def nav_footer_rows():
    return [
        [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")],
        [InlineKeyboardButton("🆘 𝐒𝐮𝐩𝐩𝐨𝐫𝐭", url=SUPPORT_LINK)],
    ]


# ==================== HELPERS & STORAGE ====================
def send_phone_push_alert(title: str, message: str):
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


def load_settings():
    saved = load_json_dict(SETTINGS_FILE)
    return {
        "welcome_photo": saved.get("welcome_photo") or DEFAULT_PHOTO,
        "shared_package_photo": saved.get("shared_package_photo") or SHARED_PACKAGE_PHOTO,
    }


def save_setting(key, value):
    data = load_json_dict(SETTINGS_FILE)
    data[key] = value
    save_json_dict(SETTINGS_FILE, data)
    DYNAMIC_STORAGE[key] = value


DYNAMIC_STORAGE = load_settings()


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


def track_bot_message(chat_id, message_id):
    if not chat_id or not message_id:
        return
    data = load_json_dict(CHAT_BOT_MSGS_FILE)
    key = str(chat_id)
    ids = data.get(key, [])
    if not isinstance(ids, list):
        ids = []
    if message_id not in ids:
        ids.append(message_id)
    data[key] = ids[-25:]
    save_json_dict(CHAT_BOT_MSGS_FILE, data)


async def clear_previous_bot_messages(bot, chat_id, keep_message_ids=None, anchor_message_id=None):
    keep_set = set(keep_message_ids or [])
    data = load_json_dict(CHAT_BOT_MSGS_FILE)
    key = str(chat_id)
    ids = data.get(key, [])
    if not isinstance(ids, list):
        ids = []

    candidate_ids = list(ids)
    if anchor_message_id and isinstance(anchor_message_id, int):
        for offset in range(1, 7):
            candidate_ids.append(anchor_message_id - offset)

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
    save_json_dict(CHAT_BOT_MSGS_FILE, data)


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

    gray = image.convert("L").resize((200, 200))
    pixels = list(gray.getdata())
    dark_count = sum(1 for p in pixels if p < 45)
    light_count = sum(1 for p in pixels if p > 210)
    if (dark_count + light_count) / len(pixels) > 0.88:
        return True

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

    keyboard.append([InlineKeyboardButton("🎬 🅵🆁🅴🅴 ..🅳🅴🅼🅾.. 🅽🅾🆆", callback_data="demo_1")])
    keyboard.append([InlineKeyboardButton("🆘 ━━ 𝟐𝟒/𝟕 𝐕𝐈𝐏 𝐒𝐮𝐩𝐩𝐨𝐫𝐭 ━━ 💬", url=SUPPORT_LINK)])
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
        "👑✨ **𝐖𝐄𝐋𝐂𝐎𝐌𝐄 𝐓𝐎 𝐀𝐋𝐋 𝐌𝐀𝐗 𝐂𝐎𝐍𝐓𝐄𝐍𝐓 𝐕𝐈𝐏** ✨👑\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "💎 *Exclusive HD Collections • Instant Automated Delivery*\n\n"
        "🔥 Niche diye gaye **8 Premium VIP Packages** mein se apna pasandida pack chunein ya pehle **Demo** dekhein 👇"
    )
    current_photo = DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO)

    if update.callback_query:
        query = update.callback_query
        cid = query.message.chat_id
        track_bot_message(cid, query.message.message_id)
        await clear_previous_bot_messages(context.bot, cid, anchor_message_id=query.message.message_id)
        sent = await context.bot.send_photo(
            chat_id=cid,
            photo=current_photo,
            caption=caption,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="Markdown",
        )
        track_bot_message(cid, sent.message_id)
    else:
        cid = update.effective_chat.id
        await clear_previous_bot_messages(context.bot, cid)
        sent = await update.message.reply_photo(
            photo=current_photo,
            caption=caption,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="Markdown",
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
            reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
            parse_mode="Markdown",
        )
        return

    context.user_data["awaiting_demo_slot"] = True
    await update.message.reply_text(
        "🎬✨ **𝐕𝐈𝐏 𝐃𝐄𝐌𝐎 𝐌𝐀𝐍𝐀𝐆𝐄𝐑 (𝟏 – 𝟏𝟎)** ✨🎬\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "1️⃣ Apne phone se **video clip** bhejein (ya `/setdemo 1` ke sath video bhejein).\n"
        "2️⃣ Video bhejne ke baad yahan likhein: **`demo 1`** se **`demo 10`** tak.\n"
        "3️⃣ Aapki clip turant us VIP Demo slot mein set ho jayegi! 💎",
        reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
        parse_mode="Markdown",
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
            reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
            parse_mode="Markdown",
        )
        return

    DEMO_CLIPS[str(slot_num)] = pending_video_id
    save_demo_clips(DEMO_CLIPS)
    context.user_data.pop("pending_demo_video_id", None)
    context.user_data.pop("awaiting_demo_slot", None)

    await update.message.reply_text(
        f"✅👑 **Demo {slot_num} / 10 Successfully Set!**\n\n"
        f"🎬 Ab jab koi **Demo Clip {slot_num}** kholega toh yeh video showcase mein play hogi! 💎",
        reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
        parse_mode="Markdown",
    )


async def process_photo_setting(update: Update, context):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ Sirf admin hi welcome banner photo update kar sakta hai.")
        return

    if not update.message.photo:
        await update.message.reply_text("⚠️ Kripya photo ke sath `/setphoto` likhein.")
        return

    photo_file = update.message.photo[-1].file_id
    save_setting("welcome_photo", photo_file)

    await update.message.reply_text(
        f"✅👑 **Welcome Banner Photo Update & Save Ho Gayi Hai!**\n\n"
        f"📋 **File ID:**\n`{photo_file}`",
        reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
        parse_mode="Markdown",
    )


async def process_shared_package_photo(update: Update, context):
    if update.effective_user.id != ADMIN_USER_ID:
        await update.message.reply_text("⛔ Sirf admin hi package photo update kar sakta hai.")
        return

    if not update.message.photo:
        await update.message.reply_text("⚠️ Kripya photo ke sath `/setpkgphoto` likhein.")
        return

    photo_file = update.message.photo[-1].file_id
    save_setting("shared_package_photo", photo_file)

    await update.message.reply_text(
        f"✅👑 **Saare 8 Packages Par Ek Hi Photo Set & Save Ho Gayi Hai!**\n\n"
        f"📋 **File ID:**\n`{photo_file}`",
        reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
        parse_mode="Markdown",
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
                reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
                parse_mode="Markdown",
            )
            return

    context.user_data["pending_demo_video_id"] = video_file_id
    context.user_data["awaiting_demo_slot"] = True

    await update.message.reply_text(
        "🎥✨ **Video Clip Receive Ho Gayi Hai!**\n\n"
        "Ab is clip ko kaunse slot par set karna hai, woh likhkar bhejein:\n"
        "👉 **`demo 1`** se **`demo 10`** tak (jaise **`demo 1`** ya **`demo 2`**) 💎",
        reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
        parse_mode="Markdown",
    )


async def button_handler(update: Update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "main_menu":
        await start(update, context)
        return

    if data.startswith("adm_setdemo_"):
        if user_id != ADMIN_USER_ID:
            await query.message.reply_text("⛔ Sirf admin hi demo clips set kar sakta hai.")
            return
        slot = data.replace("adm_setdemo_", "", 1)
        context.user_data["awaiting_demo_slot"] = True
        await query.message.reply_text(
            f"🎬 **Admin Mode — Set Demo {slot} / 10**\n"
            f"Apni video clip is chat mein bhejein (caption mein `/setdemo {slot}` likhein ya video bhejne ke baad `demo {slot}` reply karein).",
            reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
            parse_mode="Markdown",
        )
        return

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
                    parse_mode="Markdown",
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
                f"🔗 **Direct Channel Link:** {pkg['link']}\n"
                "⚡ Aapka payment verify ho gaya hai! Direct channel open karne ke liye niche button dabayein 👇"
            )
            unlock_kb = InlineKeyboardMarkup(
                [[InlineKeyboardButton("👑 𝐃𝐢𝐫𝐞𝐜𝐭 𝐕𝐈𝐏 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 💎", url=pkg["link"])]]
                + nav_footer_rows()
            )
            if pending_msg_id:
                try:
                    await context.bot.edit_message_text(
                        chat_id=target_chat_id,
                        message_id=pending_msg_id,
                        text=(
                            "✅🟢 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃** 🟢✅\n"
                            "━━━━━━━━━━━━━━━━━━━━━━\n"
                            "📌 **Status:** `APPROVED`\n"
                            + (f"🕒 **Sent Time:** `{sent_time}`\n" if sent_time else "")
                            + f"💎 **Unlocked Package:** {pkg['name']}"
                        ),
                        parse_mode="Markdown",
                    )
                except Exception:
                    pass
            await clear_previous_bot_messages(context.bot, target_chat_id, anchor_message_id=pending_msg_id)
            app_sent = await context.bot.send_message(
                chat_id=target_chat_id,
                text=unlock_text,
                reply_markup=unlock_kb,
                parse_mode="Markdown",
            )
            if app_sent:
                track_bot_message(target_chat_id, app_sent.message_id)
            try:
                await query.edit_message_caption(
                    caption=(query.message.caption or "") + f"\n\n✅ **APPROVED** — Link sent for *{pkg['name']}*.",
                    parse_mode="Markdown",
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
            reject_kb = InlineKeyboardMarkup(
                [[InlineKeyboardButton("📸 𝐒𝐞𝐧𝐝 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", callback_data=f"send_ss_{pkg_key}")]]
                + nav_footer_rows()
            )
            if pending_msg_id:
                try:
                    await context.bot.edit_message_text(
                        chat_id=target_chat_id,
                        message_id=pending_msg_id,
                        text=(
                            "❌🔴 **𝐒𝐓𝐀𝐓𝐔𝐒: 𝐑𝐄𝐉𝐄𝐂𝐓𝐄𝐃** 🔴❌\n"
                            "━━━━━━━━━━━━━━━━━━━━━━\n"
                            "📌 **Status:** `REJECTED`\n"
                            + (f"🕒 **Sent Time:** `{sent_time}`\n" if sent_time else "")
                            + f"📦 **Package:** {pkg['name']} (₹{pkg['price']})"
                        ),
                        parse_mode="Markdown",
                    )
                except Exception:
                    pass
            await clear_previous_bot_messages(context.bot, target_chat_id, anchor_message_id=pending_msg_id)
            rej_sent = await context.bot.send_message(
                chat_id=target_chat_id,
                text=reject_text,
                reply_markup=reject_kb,
                parse_mode="Markdown",
            )
            if rej_sent:
                track_bot_message(target_chat_id, rej_sent.message_id)
            try:
                await query.edit_message_caption(
                    caption=(query.message.caption or "") + f"\n\n❌ **REJECTED** — User notified for *{pkg['name']}*.",
                    parse_mode="Markdown",
                )
            except Exception:
                pass
        return

    # Demo showcase (1 - 10)
    if data.startswith("demo_"):
        try:
            index = int(data.replace("demo_", ""))
        except ValueError:
            index = 1
        index = max(1, min(10, index))
        next_vip_index = 1 if index >= 10 else index + 1

        nav_buttons = []
        row = []
        if index > 1:
            row.append(InlineKeyboardButton("⬅️ 𝐏𝐫𝐞𝐯𝐢𝐨𝐮𝐬", callback_data=f"demo_{index - 1}"))
        if index < 10:
            row.append(InlineKeyboardButton("𝐍𝐞𝐱𝐭 𝐂𝐥𝐢𝐩 ➡️", callback_data=f"demo_{index + 1}"))
        if row:
            nav_buttons.append(row)

        # Extra VIP Demo button right below the clip showcase controls
        nav_buttons.append([
            InlineKeyboardButton("💎 𝐕𝐈𝐏 𝐃𝐞𝐦𝐨 ✨", callback_data=f"demo_{next_vip_index}")
        ])

        if user_id == ADMIN_USER_ID:
            nav_buttons.append([
                InlineKeyboardButton(f"🛠 Set/Replace Demo {index} Clip", callback_data=f"adm_setdemo_{index}")
            ])

        if index == 10:
            nav_buttons.append([
                InlineKeyboardButton("👑 𝐆𝐞𝐭 𝐅𝐮𝐥𝐥 𝐕𝐈𝐏 𝐀𝐜𝐜𝐞𝐬𝐬 💎", callback_data="file_1")
            ])

        nav_buttons.extend(nav_footer_rows())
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
                    parse_mode="Markdown",
                )
            except Exception as e:
                sent_msg = await context.bot.send_message(
                    chat_id=cid,
                    text=get_demo_frame_caption(index, is_missing=True) + f"\n\n❌ Video error: `{str(e)}`",
                    reply_markup=keyboard,
                    parse_mode="Markdown",
                )
        else:
            caption = get_demo_frame_caption(index, is_missing=True)
            sent_msg = await context.bot.send_photo(
                chat_id=cid,
                photo=current_photo,
                caption=caption,
                reply_markup=keyboard,
                parse_mode="Markdown",
            )
        if sent_msg:
            track_bot_message(cid, sent_msg.message_id)
        return

    # Package details screen (uses shared package photo)
    if data in PACKAGES:
        pkg = PACKAGES[data]
        shared_photo = get_active_package_photo()

        text = (
            "👑💎 **𝐒𝐄𝐋𝐄𝐂𝐓𝐄𝐃 𝐕𝐈𝐏 𝐏𝐀𝐂𝐊𝐀𝐆𝐄** 💎👑\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **VIP Price:** **₹{pkg['price']}** *(One-Time Access)*\n\n"
            "✨ **Is Package Mein Kya Milega:**\n"
            f"{pkg['details']}\n\n"
            "⚡ Payment complete karne ke liye niche **Pay Now** par click karein 👇"
        )
        keyboard = InlineKeyboardMarkup(
            [[InlineKeyboardButton(f"💳 𝐏𝐚𝐲 𝐍𝐨𝐰 ₹{pkg['price']} ⚡", callback_data=f"pay_{data}")]]
            + nav_footer_rows()
        )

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
                        parse_mode="Markdown",
                    )
            else:
                sent_msg = await context.bot.send_photo(
                    chat_id=cid,
                    photo=shared_photo,
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode="Markdown",
                )
        except Exception as e:
            sent_msg = await context.bot.send_message(
                chat_id=cid,
                text=text + f"\n\n*(Error: {str(e)})*",
                reply_markup=keyboard,
                parse_mode="Markdown",
            )
        if sent_msg:
            track_bot_message(cid, sent_msg.message_id)
        return

    if data.startswith("send_ss_"):
        file_key = data.replace("send_ss_", "", 1)
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.", reply_markup=InlineKeyboardMarkup(nav_footer_rows()))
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
        prompt_kb = InlineKeyboardMarkup(nav_footer_rows())
        cid = query.message.chat_id
        track_bot_message(cid, query.message.message_id)
        await clear_previous_bot_messages(context.bot, cid)
        sent_msg = await context.bot.send_message(
            chat_id=cid,
            text=prompt_text,
            reply_markup=prompt_kb,
            parse_mode="Markdown",
        )
        if sent_msg:
            track_bot_message(cid, sent_msg.message_id)
        return

    if data.startswith("pay_"):
        file_key = data.replace("pay_", "", 1)
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.", reply_markup=InlineKeyboardMarkup(nav_footer_rows()))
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
            keyboard = InlineKeyboardMarkup(
                [[InlineKeyboardButton("📷 𝐒𝐞𝐧𝐝 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", callback_data=f"send_ss_{file_key}")]]
                + nav_footer_rows()
            )

            cid = query.message.chat_id
            track_bot_message(cid, query.message.message_id)
            await clear_previous_bot_messages(context.bot, cid)

            with open(qr_file_path, "rb") as photo:
                sent_msg = await context.bot.send_photo(
                    chat_id=cid,
                    photo=photo,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode="Markdown",
                )
            if sent_msg:
                track_bot_message(cid, sent_msg.message_id)
        except Exception as e:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=f"❌ Error generating QR code: {str(e)}",
                reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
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

    if "setpkgphoto" in caption_text:
        await process_shared_package_photo(update, context)
        return

    if "setphoto" in caption_text:
        await process_photo_setting(update, context)
        return

    pending_pkg_key = get_pending_payment(context, update.message.chat_id)
    if not pending_pkg_key or pending_pkg_key not in PACKAGES:
        r_msg = await update.message.reply_text(
            "❌ **𝐆𝐀𝐋𝐀𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓!** ❌\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💎 *Abhi aapne koi payment nahi kiya hai!*\n"
            "Pehle niche menu se apna package chunein, **Pay Now** par click karke QR code se payment karein — uske baad hi hum aapka payment screenshot verify kar payenge. ⚡",
            reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
            parse_mode="Markdown",
        )
        if r_msg:
            track_bot_message(update.message.chat_id, r_msg.message_id)
        return

    best_photo = update.message.photo[-1]
    is_valid, reject_reason = await is_valid_payment_screenshot(context.bot, best_photo)
    if not is_valid:
        r_msg2 = await update.message.reply_text(
            f"❌ **𝐆𝐀𝐋𝐀𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓!** ❌\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💎 *Abhi aapne koi valid payment nahi kiya hai!*\n"
            f"⚠️ {reject_reason}\n"
            "Pehle QR scan karke payment complete karein, uske baad hi screenshot verify hoga. ⚡",
            reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
            parse_mode="Markdown",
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
        disable_notification=False,
    )

    send_phone_push_alert(
        title=f"New Payment Screenshot - ₹{pkg['price']}",
        message=f"{full_name_str} ({username_str}) sent screenshot for {pkg['name']} (₹{pkg['price']}) at {ist_now}. Req ID: {req_id}",
    )

    cid = update.message.chat_id
    await clear_previous_bot_messages(context.bot, cid)
    pending_msg = await update.message.reply_text(
        "✅💎 **𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓 𝐑𝐄𝐂𝐄𝐈𝐕𝐄𝐃 — 𝐕𝐄𝐑𝐈𝐅𝐈𝐂𝐀𝐓𝐈𝐎𝐍 𝐈𝐍 𝐏𝐑𝐎𝐆𝐑𝐄𝐒𝐒** 💎✅\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "📌 **Status:** `PENDING` *(Real Payment Screenshot Under Review)*\n"
        f"🕒 **Sent Time:** `{ist_now}`\n"
        f"📦 **Package:** {pkg['name']}\n"
        f"💰 **Amount:** **₹{pkg['price']}**\n"
        f"🔑 **Request ID:** `{req_id}`\n\n"
        "⚡ Dhanyawad! Aapka payment screenshot team ke paas verification ke liye bhej diya gaya hai. **Approve** hote hi aapka **Direct VIP Channel Link** yahan unlock ho jayega! 👑",
        reply_markup=InlineKeyboardMarkup(nav_footer_rows()),
        parse_mode="Markdown",
    )

    track_bot_message(cid, pending_msg.message_id)
    approvals = load_json_dict(PENDING_APPROVALS_FILE)
    if req_id in approvals:
        approvals[req_id]["user_pending_msg_id"] = pending_msg.message_id
        save_json_dict(PENDING_APPROVALS_FILE, approvals)


def create_bot_application():
    bot_app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(CommandHandler("setphoto", process_photo_setting))
    bot_app.add_handler(CommandHandler("setpkgphoto", process_shared_package_photo))
    bot_app.add_handler(CommandHandler("setdemo", set_demo_command))
    bot_app.add_handler(CallbackQueryHandler(button_handler))
    bot_app.add_handler(MessageHandler(filters.VIDEO, handle_admin_video))
    bot_app.add_handler(MessageHandler(filters.PHOTO, handle_media))
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_demo_slot_text))
    return bot_app


WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
app = Flask(__name__)


# ==================== FLASK ROUTES ====================
@app.route("/", methods=["GET", "HEAD"])
def home():
    return "Telegram Bot Webhook Server is Running!", 200


@app.route("/health", methods=["GET"])
def health():
    return {"status": "ok", "packages": len(PACKAGES)}, 200


@app.route("/setwebhook", methods=["GET"])
def set_webhook_route():
    base_url = os.getenv("RENDER_EXTERNAL_URL") or request.host_url.rstrip("/")
    webhook_url = f"{base_url}/webhook"
    params = {"url": webhook_url}
    if WEBHOOK_SECRET:
        params["secret_token"] = WEBHOOK_SECRET
    tg_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/setWebhook?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(tg_url, timeout=10) as resp:
        result = json.loads(resp.read().decode("utf-8"))
    return {"target_url": webhook_url, "telegram_response": result}, 200


@app.route("/webhook", methods=["POST"])
def webhook():
    if WEBHOOK_SECRET:
        incoming_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if incoming_secret != WEBHOOK_SECRET:
            return "Forbidden", 403

    json_data = request.get_json(force=True, silent=True)
    if not json_data:
        return "Bad Request", 400

    async def process_update_async():
        bot_app = create_bot_application()
        async with bot_app:
            update = Update.de_json(json_data, bot_app.bot)
            await bot_app.process_update(update)

    asyncio.run(process_update_async())
    return "OK", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
