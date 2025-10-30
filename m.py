#!/usr/bin/env python3
import os
import sys
import subprocess
import time
import aiohttp
import asyncio
import aiofiles
from pyrogram import Client, filters
from pyrogram.types import Message

# ---------------------- AUTO-INSTALL DEPENDENCIES ----------------------
REQUIRED = ["pyrogram", "tgcrypto", "aiohttp"]
for pkg in REQUIRED:
    try:
        __import__(pkg)
    except ImportError:
        print(f"📦 Installing {pkg} ...")
        subprocess.run([sys.executable, "-m", "pip", "install", "--no-cache-dir", pkg, "-U"], check=True)

# ---------------------- CONFIG ----------------------
API_ID = 14029127
API_HASH = "72cac79d6c73536769b2f5ed08cebe4f"
BOT_TOKEN = "8061451292:AAGh3GCxLKRjEKSIjIRNrqKqTzE91--WAK0"

CATBOX_API = "https://catbox.moe/user/api.php"
DOWNLOAD_DIR = "./downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
# ----------------------------------------------------


def human(size):
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.2f}{unit}"
        size /= 1024
    return f"{size:.2f}TB"


def bar(p, width=20):
    f = int(p * width)
    return "█" * f + "-" * (width - f)


# ------------------ DOWNLOAD WITH PROGRESS ------------------
async def download_with_progress(client, msg, path):
    total = getattr(msg.document or msg.video or msg.photo or msg.audio, "file_size", 0)
    done = await msg.reply_text(f"📥 Downloading 0% [{bar(0)}]")
    start = time.time()

    async def cb(current, total_bytes):
        percent = current / total_bytes if total_bytes else 0
        speed = current / (time.time() - start + 0.1)
        txt = (f"📥 Downloading {percent*100:.1f}% [{bar(percent)}]\n"
               f"{human(current)} / {human(total_bytes)} • {human(speed)}/s")
        try:
            await done.edit_text(txt)
        except Exception:
            pass

    await client.download_media(msg, file_name=path, progress=cb)
    await done.edit_text(f"✅ Download complete ({human(total)})")
    return path


# ------------------ UPLOAD TO CATBOX (FIXED) ------------------
async def upload_catbox_fixed(file_path, msg):
    stat = os.stat(file_path)
    total = stat.st_size
    done = await msg.reply_text(f"📤 Uploading 0% [{bar(0)}]")
    start = time.time()

    uploaded = 0
    buffer = bytearray()

    # Read file fully with live progress display
    async with aiofiles.open(file_path, "rb") as f:
        while True:
            chunk = await f.read(1024 * 64)
            if not chunk:
                break
            buffer.extend(chunk)
            uploaded += len(chunk)
            percent = uploaded / total
            speed = uploaded / (time.time() - start + 0.1)
            try:
                await done.edit_text(
                    f"📤 Uploading {percent*100:.1f}% [{bar(percent)}]\n"
                    f"{human(uploaded)} / {human(total)} • {human(speed)}/s"
                )
            except Exception:
                pass

    # ✅ Upload binary file to Catbox
    data = aiohttp.FormData()
    data.add_field("reqtype", "fileupload")
    data.add_field(
        "fileToUpload",
        bytes(buffer),
        filename=os.path.basename(file_path),
        content_type="application/octet-stream",
    )

    async with aiohttp.ClientSession() as ses:
        async with ses.post(CATBOX_API, data=data) as resp:
            txt = await resp.text()
            if resp.status == 200 and txt.startswith("http"):
                await done.edit_text(f"✅ Uploaded to Catbox!\n🔗 {txt.strip()}")
                return txt.strip()
            else:
                await done.edit_text(f"❌ Upload failed:\n{txt}")
                return None


# ------------------ BOT MAIN ------------------
app = Client("catbox_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)


@app.on_message(filters.private & (filters.document | filters.video | filters.photo | filters.audio))
async def handle_all(client, msg: Message):
    media = msg.document or msg.video or msg.photo or msg.audio
    file_name = getattr(media, "file_name", None) or f"file_{int(time.time())}.bin"
    safe = "".join(c for c in file_name if c.isalnum() or c in "._- ")[:200]
    path = os.path.join(DOWNLOAD_DIR, safe)

    await msg.reply_text("📦 Starting document process...")
    try:
        await download_with_progress(client, msg, path)
        url = await upload_catbox_fixed(path, msg)
        if url:
            await msg.reply_document(document=path, caption=f"✅ Uploaded to Catbox\n🔗 {url}")
        else:
            await msg.reply_text("⚠️ Upload failed.")
    except Exception as e:
        await msg.reply_text(f"❌ Error: {e}")
    finally:
        if os.path.exists(path):
            os.remove(path)


if __name__ == "__main__":
    print("🚀 Catbox Uploader Bot (Fixed Upload Stream) Started ✅")
    app.run()
