import os
import logging
import asyncio
import tempfile
import uuid
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)
import yt_dlp

# ==========================================
# ڕێکخستنی تۆمارکردنی هەڵەکان (Logging)
# ==========================================
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# تۆکنی بۆتەکە لێرەدا لە Environment Variable دەخوێندرێتەوە
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN_HERE")

# سنووری قەبارەی فایل بۆ تێلیگرام (50MB بۆ بۆتی ئاسایی)
MAX_FILE_SIZE = 50 * 1024 * 1024

# فەرهەنگێکی کاتی بۆ هەڵگرتنی لینکەکان بۆ دوگمەکان (Inline Buttons)
URL_CACHE = {}


# ==========================================
# فەرمانی دەستپێکردن (/start)
# ==========================================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    welcome_text = (
        "سڵاو! بەخێربێیت بۆ بەهێزترین بۆتی دابەزاندنی ڤیدیۆ.\n\n"
        "✨ تایبەتمەندییەکان:\n"
        "• دابەزاندن بەبێ لۆگۆ (بەتایبەت بۆ TikTok و Reels)\n"
        "• هەڵبژاردنی کوالێتی (1080p, 720p, باشترین کوالێتی)\n"
        "• دابەزاندن بە شێوەی دەنگ (MP3)\n\n"
        "تەنها لینکی ڤیدیۆکەم بۆ بنێرە!"
    )
    await update.message.reply_text(welcome_text)


# ==========================================
# فەنکشنی دابەزاندنی ڤیدیۆ یان دەنگ لە ڕێگەی yt-dlp
# ==========================================
def download_media_sync(url: str, output_dir: str, quality: str) -> str:
    ydl_opts = {
        "outtmpl": os.path.join(output_dir, "%(title).50s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_FILE_SIZE,
        "http_headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        },
        "extractor_args": {
            "tiktok": {
                "api_hostname": "api16-normal-c-useast1a.tiktokv.com",
            }
        },
    }

    if quality == "mp3":
        ydl_opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
    elif quality == "1080":
        ydl_opts.update({
            "format": "bestvideo[height<=1080][ext=mp4][filesize<45M]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4][filesize<45M]/best[filesize<45M]",
            "merge_output_format": "mp4",
        })
    elif quality == "720":
        ydl_opts.update({
            "format": "bestvideo[height<=720][ext=mp4][filesize<45M]+bestaudio[ext=m4a]/best[height<=720][ext=mp4][filesize<45M]/best[filesize<45M]",
            "merge_output_format": "mp4",
        })
    else:
        ydl_opts.update({
            "format": "bestvideo[ext=mp4][filesize<45M]+bestaudio[ext=m4a]/best[ext=mp4][filesize<45M]/best[filesize<45M]",
            "merge_output_format": "mp4",
        })

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)

        if quality == "mp3":
            base, _ = os.path.splitext(filename)
            mp3_file = f"{base}.mp3"
            if os.path.exists(mp3_file):
                return mp3_file
        elif not os.path.exists(filename):
            base, _ = os.path.splitext(filename)
            mp4_file = f"{base}.mp4"
            if os.path.exists(mp4_file):
                return mp4_file

        return filename


# ==========================================
# مامەڵەکردن لەگەڵ لینکە نێردراوەکان
# ==========================================
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text.strip()

    if not (text.startswith("http://") or text.startswith("https://")):
        await update.message.reply_text("تکایە لینکێکی دروست بنێرە کە بە http یان https دەست پێ بکات.")
        return

    url_id = uuid.uuid4().hex[:8]
    URL_CACHE[url_id] = text

    keyboard = [
        [
            InlineKeyboardButton("🎬 باشترین (بێ لۆگۆ)", callback_data=f"dl|best|{url_id}"),
        ],
        [
            InlineKeyboardButton("📺 1080p", callback_data=f"dl|1080|{url_id}"),
            InlineKeyboardButton("📱 720p", callback_data=f"dl|720|{url_id}"),
        ],
        [
            InlineKeyboardButton("🎵 دەنگ (MP3)", callback_data=f"dl|mp3|{url_id}"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "لینکەکەت وەرگیرا! تکایە کوالێتی دابەزاندن هەڵبژێرە:",
        reply_markup=reply_markup,
    )


# ==========================================
# مامەڵەکردن لەگەڵ کرتەکردن لە دوگمەکان
# ==========================================
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    data = query.data.split("|")
    if len(data) != 3 or data[0] != "dl":
        return

    quality = data[1]
    url_id = data[2]
    url = URL_CACHE.get(url_id)

    if not url:
        await query.edit_message_text("ببورە، کاتی ئەم لینکە بەسەرچووە. تکایە لینکەکە دووبارە بنێرەرەوە.")
        return

    status_label = "دەنگ (MP3)" if quality == "mp3" else f"ڤیدیۆ ({quality})"
    await query.edit_message_text(f"خەریکی دابەزاندنی {status_label} بەبێ لۆگۆ... تکایە کەمێک چاوەڕوان بە.")

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = await asyncio.to_thread(download_media_sync, url, tmp_dir, quality)

            if not os.path.exists(file_path):
                raise FileNotFoundError("فایلەکە نەدۆزرایەوە دوای دابەزاندن.")

            file_size = os.path.getsize(file_path)
            if file_size > MAX_FILE_SIZE:
                await query.edit_message_text("ببورە، قەبارەی ئەم فایلە لە 50 مێگابایت زیاترە و تێلیگرام ڕێگە بە ناردنی نادات.")
                return

            await query.edit_message_text("دابەزاندن تەواو بوو! خەریکی ناردنیم بۆت...")

            with open(file_path, "rb") as media_file:
                if quality == "mp3":
                    await query.message.reply_audio(
                        audio=media_file,
                        caption="لە ڕێگەی بۆتی دابەزاندنەوە نێردراوە (MP3).",
                    )
                else:
                    await query.message.reply_video(
                        video=media_file,
                        caption="لە ڕێگەی بۆتی دابەزاندنەوە نێردراوە (بەبێ لۆگۆ).",
                        supports_streaming=True,
                    )

            await query.message.delete()

    except yt_dlp.utils.DownloadError as e:
        logger.error(f"DownloadError: {e}")
        await query.edit_message_text("نەتوانرا ئەم لینکە دابەزێندرێت. لەوانەیە لینکەکە هەڵە بێت یان کوالێتی هەڵبژێردراو بەردەست نەبێت.")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        await query.edit_message_text("هەڵەیەک ڕوویدا لە کاتی کارکردندا. تکایە دووبارە هەوڵ بدەرەوە.")


# ==========================================
# فەنکشنی سەرەکی بۆ کارپێکردنی بۆتەکە
# ==========================================
def main() -> None:
    if BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        print("تکایە سەرەتا تۆکنی بۆتەکەت (BOT_TOKEN) لە Environment Variables دابنێ!")
        return

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(button_callback))

    print("بۆتەکە بە سەرکەوتوویی دەستی بە کارکردن کرد...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
