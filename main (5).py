import os
import json
import asyncio
import urllib.parse
import qrcode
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
PERMANENT_BUTTON_NAME = "Join Channel"

# Welcome (Main Menu) ki photo
DEFAULT_PHOTO = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe"

# Saare 8 packages par VIP New.jpg set rahegi
PACKAGE_PHOTO = "VIP New.jpg"

# Demo clips ki file save karne ke liye path (agar server restart ho toh json se load ho)
DEMO_CLIPS_FILE = "demo_clips.json"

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

DYNAMIC_STORAGE = {
    "welcome_photo": DEFAULT_PHOTO
}

# ==================== 8 FILES CONFIGURATION ====================
PACKAGES = {
    "file_1": {"name": "⭐ 01 All mix content VIP Access", "price": 249, "link": "https://t.me/+s4Zzmwni59diNjU1", "photo": PACKAGE_PHOTO},
    "file_2": {"name": "🔑 02 Rap & Big File VD", "price": 89, "link": "https://t.me/+_AILkUGhVnVkMzBl", "photo": PACKAGE_PHOTO},
    "file_3": {"name": "🔑 03 Mom and Son Real Sex", "price": 45, "link": "https://t.me/+qjTxEmHC-z4wMzE1", "photo": PACKAGE_PHOTO},
    "file_4": {"name": "🔞 04 Insta viral reels and sex", "price": 40, "link": "https://t.me/+LmzeU14SK_I0MGY9", "photo": PACKAGE_PHOTO},
    "file_5": {"name": "🔥 05 Ganga bath group join", "price": 199, "link": "https://t.me/+jMs1EZ3RLSc1Yjhl", "photo": PACKAGE_PHOTO},
    "file_6": {"name": "🔥 06 Bath camera hidden", "price": 55, "link": "https://t.me/+G4yBWASYMzYzOTc9", "photo": PACKAGE_PHOTO},
    "file_7": {"name": "🔥 07 CP girl real fuke", "price": 65, "link": "https://t.me/+f9i3BlsoUeZiZmY1", "photo": PACKAGE_PHOTO},
    "file_8": {"name": "❤️ 08 Sister and brother sex", "price": 30, "link": "https://t.me/+BYOIdmg4w3c2MjQ1", "photo": PACKAGE_PHOTO},
}

app = Flask(__name__)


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
            InlineKeyboardButton(f"{pkg['name']} 🌟 ─── Rs.{pkg['price']}", callback_data=key)
        ])

    keyboard.append([InlineKeyboardButton("✨ ── 𝘾𝙡𝙞𝙘𝙠 𝙣𝙤𝙬 𝘿𝙚𝙢𝙤 ── ✨", callback_data="demo_1")])
    keyboard.append([InlineKeyboardButton("🆘 ── Help & 𝒔𝒖𝒑𝒑𝒐𝒓𝒕 ── 💬", url=SUPPORT_LINK)])

    return InlineKeyboardMarkup(keyboard)


def get_demo_frame_caption(index: int, is_missing: bool = False) -> str:
    status_line = "⏳ *Is slot mein abhi video clip set nahi hai.*" if is_missing else "✅ *HD Preview Frame Active*"
    header = (
        "╔═════════════════════════╗
"
        f"║   🎬 **DEMO FRAME {index} / 10**   ║
"
        "╚═════════════════════════╝"
    )
    if index == 10:
        body = (
            f"{status_line}
"
            "✨ Yeh **Demo Clip 10 / 10 (Final Frame)** hai.
"
            "🔥 Full VIP collection ke liye niche button par click karein!"
        )
    else:
        body = (
            f"{status_line}
"
            f"✨ Yeh **Demo Clip {index} / 10** hai.
"
            "🎥 Next clip dekhne ke liye niche **Next Clip** dabaye."
        )
    return f"{header}
{body}"


# ==================== HANDLERS ====================
async def start(update: Update, context):
    context.user_data.pop("awaiting_demo_slot", None)
    caption = (
        "❤️ **Welcome to All Max Content Bot!** ❤️

"
        "✨ Aapka yahan swagat hai! Niche diye gaye files mein se apna pasandida option select karein:
"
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

    # Agar user ne `/setdemo 3` likh kar sath video bheji ho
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
            f"✅ **Demo {slot_num} / 10 video clip set ho gayi hai!**

"
            f"📋 **File ID:**
`{video_file_id}`",
            parse_mode="Markdown"
        )
        return

    context.user_data["awaiting_demo_slot"] = True
    await update.message.reply_text(
        "🎬 **10 Demo Clips Set Mode**
"
        "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
"
        "1️⃣ Apne phone se **video clip** bhejein (ya `/setdemo 1` ke sath video bhejein).
"
        "2️⃣ Video bhejne ke baad yahan likhkar batayein: **`demo 1`** se **`demo 10`** tak (jaise `demo 1`, `demo 5`, `demo 10`).
"
        "3️⃣ Aapki video usi number ke Demo Frame mein set ho jayegi!",
        parse_mode="Markdown"
    )


async def handle_demo_slot_text(update: Update, context):
    if not update.message or not update.message.text:
        return

    if update.effective_user.id != ADMIN_USER_ID:
        return

    raw_text = update.message.text.strip().lower()
    # Accept formats like "demo 1", "demo1", "1" when in demo setup mode or starting with "demo "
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
            f"⚠️ Pehle apne phone se **Demo {slot_num}** ke liye ek **video clip** bhejein, phir **`demo {slot_num}`** likhein!",
            parse_mode="Markdown"
        )
        return

    DEMO_CLIPS[str(slot_num)] = pending_video_id
    save_demo_clips(DEMO_CLIPS)
    context.user_data.pop("pending_demo_video_id", None)
    context.user_data.pop("awaiting_demo_slot", None)

    await update.message.reply_text(
        f"✅ **Demo {slot_num} / 10 successfully set ho gaya!**

"
        f"🎬 Ab jab koi **Demo Clip {slot_num}** kholega toh yeh video **Demo Frame {slot_num} / 10** ke andar play hogi.",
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
        f"✅ **Welcome (Main Menu) ki photo update ho gayi hai!**

"
        f"📋 **Is File ID ko copy karke code mein `DEFAULT_PHOTO` par daal sakte hain:**

`{photo_file}`",
        parse_mode="Markdown"
    )


async def handle_admin_video(update: Update, context):
    if not update.message or not update.message.video:
        return

    if update.effective_user.id != ADMIN_USER_ID:
        return

    # Agar `/setdemo 1` jaisa caption saath ho toh direct set kar dein
    caption_text = (update.message.caption or "").strip().lower()
    video_file_id = update.message.video.file_id

    if caption_text.startswith("/setdemo") or caption_text.startswith("setdemo") or caption_text.startswith("demo"):
        cleaned = caption_text.replace("/setdemo", "").replace("setdemo", "").replace("demo", "").strip()
        if cleaned.isdigit() and 1 <= int(cleaned) <= 10:
            slot_num = int(cleaned)
            DEMO_CLIPS[str(slot_num)] = video_file_id
            save_demo_clips(DEMO_CLIPS)
            await update.message.reply_text(
                f"✅ **Demo {slot_num} / 10 clip direct set ho gayi!**

"
                f"📋 **File ID:**
`{video_file_id}`",
                parse_mode="Markdown"
            )
            return

    context.user_data["pending_demo_video_id"] = video_file_id
    context.user_data["awaiting_demo_slot"] = True

    await update.message.reply_text(
        "🎥 **Video clip mil gayi!**

"
        "Ab is clip ko kaunse number par set karna hai, woh likhkar bhejein:
"
        "👉 **`demo 1`** se **`demo 10`** tak (jaise **`demo 1`** ya **`demo 2`**).",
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
            row.append(InlineKeyboardButton("⬅️ Back", callback_data=f"demo_{index - 1}"))
        if index < 10:
            row.append(InlineKeyboardButton("➡️ Next Clip", callback_data=f"demo_{index + 1}"))

        if row:
            nav_buttons.append(row)

        if index == 10:
            nav_buttons.append([
                InlineKeyboardButton("🔥 Get Full VIP Access", callback_data="file_1")
            ])

        nav_buttons.append([InlineKeyboardButton("🔙 Back to Main Menu", callback_data="main_menu")])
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
                    text=get_demo_frame_caption(index, is_missing=True) + f"

❌ Video error: `{str(e)}`",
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
        context.user_data["last_pkg"] = data
        pkg_photo_path = pkg["photo"]

        text = (
            "🔥💎 **SELECTED VIP FILE** 💎🔥
"
            "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
"
            f"📦 **{pkg['name']}**
"
            f"💰 Price: **Rs.{pkg['price']}**

"
            "✨ **Payment karne ke liye niche diye gaye button par click karein:** 👇"
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("💳 Pay Now (UPI QR)", callback_data=f"pay_{data}")],
            [InlineKeyboardButton("🔙 Back to Main Menu", callback_data="main_menu")]
        ])

        try:
            await query.message.delete()
        except Exception:
            pass

        try:
            if pkg_photo_path and os.path.exists(pkg_photo_path):
                with open(pkg_photo_path, "rb") as photo_file:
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
                    photo=DEFAULT_PHOTO,
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode="Markdown"
                )
        except Exception as e:
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=text + f"

*(Error: {str(e)})*",
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
        return

    elif data.startswith("pay_"):
        file_key = data.replace("pay_", "")
        pkg = PACKAGES.get(file_key)
        if not pkg:
            await query.message.reply_text("⚠️ Package nahi mila.")
            return

        context.user_data["last_pkg"] = file_key
        qr_file_path = None

        try:
            qr_file_path = generate_upi_qr(pkg["price"], pkg["name"], user_id)
            caption = (
                "🚨📱 **SCAN & PAY INSTRUCTIONS** 📱🚨
"
                "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
"
                f"📦 **{pkg['name']}**
"
                f"💰 Price: **Rs.{pkg['price']}**

"
                f"1️⃣ Is QR Code ko scan karke **Rs.{pkg['price']}** pay karein (`{UPI_ID}`).
"
                f"2️⃣ Payment karne ke baad is chat mein **Payment ka Screenshot** bhejien taaki aapko turant link mil sake."
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Back to Main Menu", callback_data="main_menu")]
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
    if not update.message.photo:
        return

    caption_text = (update.message.caption or "").lower()

    if "setphoto" in caption_text:
        await process_photo_setting(update, context)
        return

    last_file_key = context.user_data.get("last_pkg", "file_1")
    pkg = PACKAGES.get(last_file_key, PACKAGES["file_1"])

    text = (
        "📸 **Screenshot Received Successfully!**

"
        f"🎉 File: **{pkg['name']}**
"
        "✨ Aapka payment screenshot mil gaya hai. Niche diye gaye button se apna VIP Access link kholen:"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔗 Access VIP Content Link", url=pkg["link"])],
        [InlineKeyboardButton("🔙 Back to Main Menu", callback_data="main_menu")]
    ])
    await update.message.reply_text(text, reply_markup=keyboard, parse_mode="Markdown")


def create_bot_application():
    bot_app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(CommandHandler("setphoto", process_photo_setting))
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
