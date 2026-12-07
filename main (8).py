import os
import io
import json
import asyncio
import urllib.parse
import qrcode
from PIL import Image, ImageStat
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters

# ==================== CONFIGURATION ====================
TELEGRAM_BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable set nahi hai!")

UPI_ID = os.getenv("UPI_ID", "Puja6489@ptyes")
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "All Max Content Bot")

SUPPORT_LINK = "https://t.me/+T_Rwn6XiNPsyMDg9"
ADMIN_USER_ID = 8776203848

# Permanent Channel Button Link & Name
PERMANENT_CHANNEL_LINK = "https://t.me/+w4MJrYfZ2zIyMTQ1"
PERMANENT_BUTTON_NAME = "👑 𝐉𝐨𝐢𝐧 𝐎𝐟𝐟𝐢𝐜𝐢𝐚𝐥 𝐕𝐈𝐏 𝐂𝐡𝐚𝐧𝐧𝐞𝐥 💎"

# Welcome (Main Menu) ki photo
DEFAULT_PHOTO = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe"

# Ek hi photo jo saare packages par hamesha set rahegi (URL, File ID, ya repo file name)
SHARED_PACKAGE_PHOTO = "VIP New.jpg"

# Demo clips ki file save karne ke liye path
DEMO_CLIPS_FILE = "demo_clips.json"
USER_STATE_FILE = "user_state.json"

# ==================== DEFAULT 10 DEMO CLIPS ====================
DEFAULT_DEMO_CLIPS = {str(i): None for i in range(1, 11)}


def load_demo_clips():
    clips = dict(DEFAULT_DEMO_CLIPS)
    if os.path.exists(DEMO_CLIPS_FILE):
        try:
            with open(DEMO_CLIPS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                for i in range(1, 11):
                    key = str(i)
                    if key in saved and saved[key]:
                        clips[key] = saved[key]
        except Exception:
            pass
    return clips


def save_demo_clips(clips):
    try:
        with open(DEMO_CLIPS_FILE, "w", encoding="utf-8") as f:
            json.dump(clips, f, indent=2)
    except Exception:
        pass


DEMO_CLIPS = load_demo_clips()


def load_user_state():
    if os.path.exists(USER_STATE_FILE):
        try:
            with open(USER_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def save_user_state(state):
    try:
        with open(USER_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
    except Exception:
        pass


def set_pending_payment(context, chat_id, pkg_key):
    context.user_data["pending_pkg"] = pkg_key
    state = load_user_state()
    state[str(chat_id)] = {
        "pkg": pkg_key,
        "awaiting_screenshot": True,
    }
    save_user_state(state)


def get_pending_payment(context, chat_id):
    state = load_user_state()
    entry = state.get(str(chat_id))
    if isinstance(entry, dict) and entry.get("awaiting_screenshot"):
        pkg_key = entry.get("pkg")
        if pkg_key in PACKAGES:
            return pkg_key
    if context.user_data.get("pending_pkg") in PACKAGES:
        return context.user_data["pending_pkg"]
    return None


def clear_pending_payment(context, chat_id):
    context.user_data.pop("pending_pkg", None)
    state = load_user_state()
    if str(chat_id) in state:
        del state[str(chat_id)]
        save_user_state(state)


async def is_valid_payment_screenshot(bot, photo_obj):
    """
    Rejects:
    1) QR code images (using pyzbar/cv2 if installed, or high-contrast square/QR-like patterns)
    2) Random non-screenshot photos (e.g. square/landscape/tiny photos or high-saturation/smooth photos)
    """
    try:
        tg_file = await bot.get_file(photo_obj.file_id)
        img_bytes = await tg_file.download_as_bytearray()
        image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        width, height = image.size

        # 1. Check if pyzbar is available to detect QR codes directly
        try:
            from pyzbar.pyzbar import decode as decode_qr
            decoded = decode_qr(image)
            if decoded:
                return False, "QR Code bhejna mana hai! Kripya payment karne ke baad **Payment Screenshot** bhejein."
        except ImportError:
            pass

        # 2. Check if OpenCV QRCodeDetector is available
        try:
            import cv2
            import numpy as np
            arr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            detector = cv2.QRCodeDetector()
            data_qr, points, _ = detector.detectAndDecode(arr)
            if data_qr or (points is not None and len(points) > 0):
                return False, "QR Code image accept nahi hogi! Kripya **Payment Success Screenshot** bhejein."
        except Exception:
            pass

        # 3. Phone screenshots are typically portrait (height > width) and reasonably sized
        if width <= 0 or height <= 0:
            return False, "Galat image format! Kripya valid **Payment Screenshot** bhejein."

        aspect_ratio = height / width
        if aspect_ratio < 1.25 or height < 500:
            return False, "Yeh payment screenshot nahi lag raha hai! Kripya phone ka **Payment Screenshot** bhejein."

        # 4. Detect QR-like / high-contrast black-and-white grid images
        gray = image.convert("L").resize((200, 200))
        pixels = list(gray.getdata())
        dark_count = sum(1 for p in pixels if p < 45)
        light_count = sum(1 for p in pixels if p > 210)
        bw_ratio = (dark_count + light_count) / len(pixels)
        if bw_ratio > 0.88:
            return False, "QR Code ya black-and-white code image rejected hai! Kripya **Payment Screenshot** bhejein."

        # 5. Check color saturation (photos/selfies/nature often have high saturation across large areas)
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
    "file_2": {"name": "💎 02 Rap & Big File HD Vault", "price": 89, "link": "https://t.me/+_AILkUGhVnVkMzBl"},
    "file_3": {"name": "🔥 03 Mom & Son Exclusive Pack", "price": 45, "link": "https://t.me/+qjTxEmHC-z4wMzE1"},
    "file_4": {"name": "✨ 04 Insta Viral Reels & Clips", "price": 40, "link": "https://t.me/+LmzeU14SK_I0MGY9"},
    "file_5": {"name": "💫 05 Ganga Bath VIP Group", "price": 199, "link": "https://t.me/+jMs1EZ3RLSc1Yjhl"},
    "file_6": {"name": "🎥 06 Bath Camera Hidden Collection", "price": 55, "link": "https://t.me/+G4yBWASYMzYzOTc9"},
    "file_7": {"name": "⚡ 07 CP Girl Special Vault", "price": 65, "link": "https://t.me/+f9i3BlsoUeZiZmY1"},
    "file_8": {"name": "💖 08 Sister & Brother Special Pack", "price": 30, "link": "https://t.me/+BYOIdmg4w3c2MjQ1"},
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
            InlineKeyboardButton(f"{pkg['name']}  ✨ ━━ ₹{pkg['price']}", callback_data=key)
        ])

    keyboard.append([InlineKeyboardButton("🎬 ━━ 𝐖𝐚𝐭𝐜𝐡 𝐅𝐫𝐞𝐞 𝐇𝐃 𝐃𝐞𝐦𝐨 (𝟏–𝟏𝟎) ━━ 🔥", callback_data="demo_1")])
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
        "🔥 Niche diye gaye **Premium VIP Packages** mein se apna pasandida pack chunein ya pehle **Free HD Demo** dekhein 👇"
    )
    current_photo = DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO)

    if update.callback_query:
        query = update.callback_query
        try:
            await query.message.delete()
        except Exception:
            pass
        await context.bot.send_photo(
            chat_id=query.message.chat_id,
            photo=current_photo,
            caption=caption,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_photo(
            photo=current_photo,
            caption=caption,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="Markdown"
        )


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

        try:
            await query.message.delete()
        except Exception:
            pass

        video_file_id = DEMO_CLIPS.get(str(index))
        current_photo = DYNAMIC_STORAGE.get("welcome_photo", DEFAULT_PHOTO)

        if video_file_id:
            caption = get_demo_frame_caption(index, is_missing=False)
            try:
                await context.bot.send_video(
                    chat_id=query.message.chat_id,
                    video=video_file_id,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
            except Exception as e:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=get_demo_frame_caption(index, is_missing=True) + f"\n\n❌ Video error: `{str(e)}`",
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
        else:
            caption = get_demo_frame_caption(index, is_missing=True)
            await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=current_photo,
                caption=caption,
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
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

        try:
            await query.message.delete()
        except Exception:
            pass

        try:
            if shared_photo and os.path.exists(shared_photo):
                with open(shared_photo, "rb") as photo_file:
                    await context.bot.send_photo(
                        chat_id=query.message.chat_id,
                        photo=photo_file,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode="Markdown"
                    )
            else:
                await context.bot.send_photo(
                    chat_id=query.message.chat_id,
                    photo=shared_photo,
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
        except Exception as e:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=text + f"\n\n*(Error: {str(e)})*",
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
        return

    elif data.startswith("send_ss_"):
        file_key = data.replace("send_ss_", "")
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.")
            return

        set_pending_payment(context, query.message.chat_id, file_key)
        prompt_text = (
            "📸💎 **𝐒𝐄𝐍𝐃 𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓** 💎📸\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📦 **Package:** {pkg['name']}\n"
            f"💰 **Amount:** **₹{pkg['price']}**\n\n"
            "👇 Kripya apne payment ka **Screenshot Photo** (gallery se image) isi chat mein bhejein. "
            "Verify hote hi aapko **VIP Access Link** mil jayega!"
        )
        prompt_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
        ])
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=prompt_text,
            reply_markup=prompt_kb,
            parse_mode="Markdown"
        )
        return

    elif data.startswith("pay_"):
        file_key = data.replace("pay_", "")
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.")
            return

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
                [InlineKeyboardButton("📸 𝐒𝐞𝐧𝐝 𝐏𝐚𝐲𝐦𝐞𝐧𝐭 𝐒𝐜𝐫𝐞𝐞𝐧𝐬𝐡𝐨𝐭 ⚡", callback_data=f"send_ss_{file_key}")],
                [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
            ])

            try:
                await query.message.delete()
            except Exception:
                pass

            with open(qr_file_path, "rb") as photo:
                await context.bot.send_photo(
                    chat_id=query.message.chat_id,
                    photo=photo,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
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
        await update.message.reply_text(
            "❌ **REJECTED!** Kripya pehle package chunein aur **Pay Now** par click karke QR checkout open karein, uske baad payment screenshot bhejein.",
            parse_mode="Markdown"
        )
        return

    best_photo = update.message.photo[-1]
    is_valid, reject_reason = await is_valid_payment_screenshot(context.bot, best_photo)
    if not is_valid:
        await update.message.reply_text(
            f"❌ **PAYMENT SCREENSHOT REJECTED!**\n━━━━━━━━━━━━━━━━━━━━━━\n⚠️ {reject_reason}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
            ]),
            parse_mode="Markdown"
        )
        return

    pkg = PACKAGES[pending_pkg_key]
    clear_pending_payment(context, update.message.chat_id)

    text = (
        "✅👑 **𝐏𝐀𝐘𝐌𝐄𝐍𝐓 𝐒𝐂𝐑𝐄𝐄𝐍𝐒𝐇𝐎𝐓 𝐕𝐄𝐑𝐈𝐅𝐈𝐄𝐃!** 👑✅\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💎 **Unlocked Package:** {pkg['name']}\n"
        "⚡ Aapka VIP access taiyar hai! Niche diye gaye button par click karke turant join karein 👇"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("👑 𝐎𝐩𝐞𝐧 𝐕𝐈𝐏 𝐀𝐜𝐜𝐞𝐬𝐬 𝐋𝐢𝐧𝐤 💎", url=pkg["link"])],
        [InlineKeyboardButton("🏠 𝐁𝐚𝐜𝐤 𝐭𝐨 𝐌𝐚𝐢𝐧 𝐌𝐞𝐧𝐮", callback_data="main_menu")]
    ])
    await update.message.reply_text(text, reply_markup=keyboard, parse_mode="Markdown")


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


# ==================== FLASK ROUTES ====================
@app.route("/")
def home():
    return "Telegram Bot Webhook Server is Running!"


@app.route(f"/{TELEGRAM_BOT_TOKEN}", methods=["POST"])
def webhook():
    json_data = request.get_json(force=True)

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
