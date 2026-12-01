"""Utility commands: short, reverse, qr, ip, weather, b64, upper/lower, spoiler."""
import base64
import io
import urllib.parse

import aiohttp
from pyrogram import Client

from ubcommon import cmd, safe_edit


def _arg(message):
    if len(message.command) > 1:
        return message.text.split(None, 1)[1].strip()
    r = message.reply_to_message
    if r:
        return (r.text or r.caption or "").strip()
    return ""


async def _get(url, **kw):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as s:
        async with s.get(url, **kw) as r:
            return r.status, await r.text()


@Client.on_message(cmd("short"))
async def short_cmd(client, message):
    url = _arg(message)
    if not url:
        return await message.edit("**Usage :-** `.short https://example.com/long`")
    st, body = await _get("https://tinyurl.com/api-create.php?url=" + urllib.parse.quote(url, safe=""))
    if st != 200:
        return await message.edit(f"**❌ Failed :-** HTTP `{st}`")
    await message.edit(f"**☞ Short link**\n<blockquote>{body.strip()}</blockquote>")


@Client.on_message(cmd("reverse"))
async def reverse_cmd(client, message):
    text = _arg(message)
    if not text:
        return await message.edit("**Usage :-** `.reverse text` or reply to a message")
    await message.edit(text[::-1])


def _decode_qr(path):
    import cv2
    img = cv2.imread(path)
    if img is None:
        return None
    det = cv2.QRCodeDetector()
    txt, _, _ = det.detectAndDecode(img)
    if txt:
        return txt
    for scale in (2.0, 0.5):  # small or huge codes sometimes need rescaling
        r = cv2.resize(img, None, fx=scale, fy=scale)
        txt, _, _ = det.detectAndDecode(r)
        if txt:
            return txt
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    txt, _, _ = det.detectAndDecode(cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 5))
    return txt or None


@Client.on_message(cmd("qr"))
async def qr_cmd(client, message):
    r = message.reply_to_message
    is_img = r and (r.photo or (r.document and (r.document.mime_type or "").startswith("image/")) or r.sticker)
    if is_img:  # reply to a picture: read the QR code in it
        msg = await message.edit("**☞ Reading QR...**")
        import os
        from ubcommon import DOWNLOAD_DIR
        os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        path = await client.download_media(r, file_name=DOWNLOAD_DIR + "/qr_tmp_")
        try:
            import asyncio
            text = await asyncio.get_running_loop().run_in_executor(None, _decode_qr, str(path))
        finally:
            try:
                os.remove(str(path))
            except Exception:
                pass
        if not text:
            return await safe_edit(msg, "**❌ No QR code found in that image.**")
        return await safe_edit(msg, f"**☞ QR content**\n<blockquote>{text}</blockquote>")
    text = _arg(message)
    if not text:
        return await message.edit("**Usage :-** `.qr text` to create, or reply to a QR image to read it")
    import qrcode
    buf = io.BytesIO()
    qrcode.make(text).save(buf, format="PNG")
    buf.name = "qr.png"
    buf.seek(0)
    await client.send_photo(message.chat.id, buf, caption=f"**☞ QR**\n`{text[:200]}`")
    await message.delete()


@Client.on_message(cmd("ip"))
async def ip_cmd(client, message):
    q = _arg(message)
    st, body = await _get(f"http://ip-api.com/json/{urllib.parse.quote(q)}?fields=status,message,country,regionName,city,isp,org,query,timezone")
    import json
    d = json.loads(body)
    if d.get("status") != "success":
        return await message.edit(f"**❌ Failed :-** `{d.get('message', 'lookup error')}`")
    await message.edit(
        f"**☞ IP lookup**\n➥ **IP :-** `{d['query']}`\n➥ **Location :-** {d['city']}, {d['regionName']}, {d['country']}\n"
        f"➥ **ISP :-** {d['isp']}\n➥ **Timezone :-** `{d['timezone']}`")


@Client.on_message(cmd("weather", "w"))
async def weather_cmd(client, message):
    city = _arg(message)
    if not city:
        return await message.edit("**Usage :-** `.weather Tel Aviv`")
    st, body = await _get(f"https://wttr.in/{urllib.parse.quote(city)}?format=%l:+%c+%t+(feels+%f),+humidity+%h,+wind+%w")
    if st != 200:
        return await message.edit(f"**❌ Failed :-** HTTP `{st}`")
    await message.edit(f"**☞ Weather**\n➥ {body.strip()}")


@Client.on_message(cmd("b64"))
async def b64_cmd(client, message):
    text = _arg(message)
    if not text:
        return await message.edit("**Usage :-** `.b64 text` (encode) or `.b64 d <base64>` (decode)")
    try:
        if text.startswith("d "):
            out = base64.b64decode(text[2:].strip()).decode("utf-8", "replace")
            return await message.edit(f"**☞ Decoded**\n<pre>{out[:3500]}</pre>")
        out = base64.b64encode(text.encode()).decode()
        await message.edit(f"**☞ Base64**\n<pre>{out[:3500]}</pre>")
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("upper", "lower"))
async def case_cmd(client, message):
    text = _arg(message)
    if not text:
        return await message.edit("**Usage :-** `.upper text` / `.lower text`")
    await message.edit(text.upper() if message.command[0].lower() == "upper" else text.lower())


@Client.on_message(cmd("save", "sv"))
async def save_cmd(client, message):
    """Copy the replied message (or N messages: .save 3) to Saved Messages, keeping media and formatting."""
    r = message.reply_to_message
    if not r:
        return await safe_edit(message, "**Usage :-** reply to a message with `.save` (`.save 3` saves 3 messages from it)")
    n = int(message.command[1]) if len(message.command) > 1 and message.command[1].isdigit() else 1
    n = max(1, min(n, 20))
    ids = [m.id for m in await client.get_messages(message.chat.id, list(range(r.id, r.id + n))) if m and not getattr(m, "empty", False)]
    saved = 0
    for mid in ids:
        try:
            await client.copy_message("me", message.chat.id, mid)
            saved += 1
        except Exception as e:
            try:
                await client.forward_messages("me", message.chat.id, mid)
                saved += 1
            except Exception as e2:
                print(f"[save] failed for {mid}: {type(e).__name__}: {e} | {type(e2).__name__}: {e2}")
    await safe_edit(message, f"**☞ Saved** `{saved}` message(s) to Saved Messages" if saved else "**❌ Could not save** (protected chat?)")
    await asyncio.sleep(3)
    try:
        await message.delete()
    except Exception:
        pass
