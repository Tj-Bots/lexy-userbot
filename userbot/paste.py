import os
import requests
from pyrogram import Client, filters
from pyrogram.types import LinkPreviewOptions, ReplyParameters
from pyrogram.enums import MessageEntityType

def extract_code_from_entities(message):
    content = message.text or message.caption
    if not content:
        return None
    if not message.entities:
        return None
    for entity in message.entities:
        if entity.type == MessageEntityType.PRE:
            code = content[entity.offset:entity.offset + entity.length]
            return code.strip()
    return None

def p_paste(message):
    siteurl = "https://spaceb.in/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    files = {
        "content": ("file.txt", message, "text/plain")
    }
    try:
        response = requests.post(url=siteurl, files=files, headers=headers)
        if response.ok:
            paste_url = response.url.rstrip('/')
            paste_id = paste_url.split('/')[-1]
            if paste_id and paste_id != "spaceb.in":
                return {
                    "url": f"https://spaceb.in/{paste_id}",
                    "raw": f"https://spaceb.in/{paste_id}/raw",
                    "status": True
                }
        return {"status": False, "error": f"Server returned status {response.status_code}"}
    except Exception as e:
        return {"status": False, "error": str(e)}

@Client.on_message(filters.command(["paste"], prefixes=["!", "."]) & filters.me)
async def paste_handler(client, message):
    status_msg = message
    await status_msg.edit("[<tg-emoji emoji-id='5220046725493828505'>✍️</tg-emoji>] Processing...")
    
    content = ""
    
    if len(message.command) > 1:
        content = message.text.split(None, 1)[1]
    elif message.reply_to_message:
        if message.reply_to_message.document:
            if message.reply_to_message.document.file_size > 1048576:
                return await status_msg.edit("[✘] File too large (max 1MB).")
            try:
                file_path = await message.reply_to_message.download()
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                os.remove(file_path)
            except Exception as e:
                return await status_msg.edit(f"[✘] Error: {e}")
        else:
            code_content = extract_code_from_entities(message.reply_to_message)
            if code_content:
                content = code_content
            else:
                content = message.reply_to_message.text or message.reply_to_message.caption
    
    if not content:
        return await status_msg.edit("[✘] No content found.")
    
    result = p_paste(content)
    
    if result["status"]:
        text = (
            f"**[<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji>] Uploaded to Spaceb.in**\n\n"
            f"**➲ Link:** <blockquote>{result['url']}</blockquote>\n"
            f"**➲ RAW:** <blockquote>{result['raw']}</blockquote>"
        )
        await status_msg.edit(text, link_preview_options=LinkPreviewOptions(is_disabled=True))
        await message.react("⚡")
    else:
        await status_msg.edit(f"[✘] Error: {result['error']}")