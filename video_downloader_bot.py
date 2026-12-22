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
==========================================
ڕێکخستنی تۆمارکردنی هەڵەکان (Logging)
==========================================
logging.basicConfig(
format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
level=logging.INFO
)
logger = logging.getLogger(name)
تۆکنی بۆتەکەت لێرە دابنێ (لە شوێنی YOUR_TELEGRAM_BOT_TOKEN_HERE)
BOT_TOKEN = os.getenv("9159563628:AAEhN8hsVJgXj-6rsklQj_m_16L-BTZtx5E")
سنووری قەبارەی فایل بۆ تێلیگرام (50MB بۆ بۆتی ئاسایی)
MAX_FILE_SIZE = 50 * 1024 * 1024
فەرهەنگێکی کاتی بۆ هەڵگرتنی لینکەکان بۆ دوگمەکان (Inline Buttons)
URL_CACHE = {}
==========================================
فەرمانی دەستپێکردن (/start)
==========================================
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
==========================================
فەنکشنی دابەزاندنی ڤیدیۆ یان دەنگ لە ڕێگەی yt-dlp
==========================================
def download_media_sync(url: str, output_dir: str, quality: str) -> str:
"""
ئەم فەنکشنە ڤیدیۆ یان دەنگ دادەبەزێنێت بۆ ناو فۆڵدەرێکی کاتی
بەبێ لۆگۆ (No Watermark) و ناوی فایلەکە دەگەڕێنێتەوە.
"""
ydl_opts = {
"outtmpl": os.path.join(output_dir, "%(title).50s.%(ext)s"),
"noplaylist": True,
"quiet": True,
"no_warnings": True,
"max_filesize": MAX_FILE_SIZE,
"http_headers": {
"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
},
# ڕێکخستنی تایبەت بۆ دابەزاندنی بێ لۆگۆ لە تیکتۆک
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
==========================================
مامەڵەکردن لەگەڵ لینکە نێردراوەکان (پیشاندانی دوگمەکان)
==========================================
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
text = update.message.text.strip()
if not (text.startswith("http://") or text.startswith("https://")):
    await update.message.reply_text("تکایە لینکێکی دروست بنێرە کە بە http یان https دەست پێ بکات.")
    return

url_id = uuid.uuid4().hex[:8]
URL_CACHE[url_id] = text

keyboard = [
    [
