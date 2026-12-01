import os
import asyncio
import base64
import requests
from pyrogram import Client, filters

IBB_API_KEY = os.environ.get("IMGBB_API_KEY", "")

def upload_to_imgbb(file_path):
    url = "https://api.imgbb.com/1/upload"
    try:
        with open(file_path, "rb") as file:
            img_base64 = base64.b64encode(file.read()).decode('utf-8')
            payload = {"key": IBB_API_KEY, "image": img_base64}
            res = requests.post(url, data=payload, timeout=30)
            data = res.json()
            if res.status_code == 200 and data.get("success"):
                return data["data"]["url"]
            return None
    except:
        return None

@Client.on_message(filters.regex(r"^[!.]\s*telegraph$") & filters.me)
async def telegraph_handler(client, message):
    if not message.reply_to_message:
        return
    
    reply = message.reply_to_message
    if not reply.photo and not (reply.document and reply.document.mime_type and reply.document.mime_type.startswith("image/")):
        return
    
    await message.edit("**<tg-emoji emoji-id='5821116867309210830'>⏳</tg-emoji> Uploading...**")
    
    file_path = await reply.download()
    try:
        loop = asyncio.get_event_loop()
        url = await loop.run_in_executor(None, upload_to_imgbb, file_path)
        
        if url:
            await message.edit(
                f"**[<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji>] Uploaded to ImgBB**\n\n"
                f"**➲ Link:** <blockquote>{url}</blockquote>"
            )
        else:
            await message.edit("**<tg-emoji emoji-id='5465665476971471368'>❌</tg-emoji> Upload failed**")
    except:
        await message.edit("**<tg-emoji emoji-id='5465665476971471368'>❌</tg-emoji> Error**")
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)