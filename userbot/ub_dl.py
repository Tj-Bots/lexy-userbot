"""Transfer commands: dl (download to workspace/downloads), ul (upload a file), files (list downloads)."""
import asyncio
import os
import re
import time

from pyrogram import Client

from ubcommon import (DOWNLOAD_DIR, TASKS, parse_flags, WORKSPACE, Progress, cmd, human_size, is_cancelled, rel_path, safe_edit,
                      task_cancel, task_end, task_start)

IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VID = {".mp4", ".mkv", ".mov", ".webm", ".avi"}
AUD = {".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus"}


def _media_name(m):
    for k in ("document", "video", "audio", "voice", "animation", "video_note", "sticker", "photo"):
        o = getattr(m, k, None)
        if o:
            return getattr(o, "file_name", None) or k
    return "file"


@Client.on_message(cmd("dl", "download"))
async def dl_cmd(client, message):
    r = message.reply_to_message
    if not r or not r.media:
        return await message.edit("**Usage :-** reply to a file/photo/video with `.dl` (optional: `.dl new_name.ext`)")
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    custom = message.text.split(None, 1)[1].strip() if len(message.command) > 1 else None
    target = os.path.join(DOWNLOAD_DIR, os.path.basename(custom)) if custom else DOWNLOAD_DIR + "/"
    name = _media_name(r)
    msg = await message.edit(f"**• Downloading...**\n**• File :-** `{name}`")
    prog = Progress(msg, "Downloading", name)

    async def cb(cur, tot):
        await prog(cur, tot)

    task_start(msg)
    t0 = time.time()
    try:
        path = await client.download_media(r, file_name=target, progress=cb)
    except Exception as e:
        task_end(msg)
        return await safe_edit(msg, f"**❌ Download failed :-** `{type(e).__name__}: {e}`")
    cancelled = is_cancelled(msg)
    task_end(msg)
    if cancelled:
        if path and os.path.exists(str(path)):
            os.remove(str(path))
        return await safe_edit(msg, "**🚫 Download cancelled.**")
    if not path or not os.path.exists(str(path)):
        return await safe_edit(msg, "**❌ Download failed :-** nothing was saved")
    el = int(time.time() - t0)
    size = human_size(os.path.getsize(str(path)))
    await safe_edit(msg, f"**• Downloaded in {el} seconds.**\n"
                         f"**• Downloaded to :- **`{rel_path(path)}`\n"
                         f"**• Size :-** `{size}`")


UL_HELP = ("**• Upload a file from** `downloads/`\n\n"
           "**Usage :-** `.ul [tag] <number | name | path>` (number = from `.files`)\n\n"
           "**Tags** (default: by extension)\n"
           "• `-f` — as a **file** (document, no compression/preview)\n"
           "• `-v` — as a **video** (streamable, with thumbnail)\n"
           "• `-a` — as **audio**\n"
           "• `-p` — as a **photo**\n"
           "• `-n <name>` — send under a **different file name** (extension is added if missing)\n"
           "• `-t <link>` — custom **thumbnail** from a `t.me` message link with a photo, an image URL, or a web page\n"
           "  (works with `-v`, `-a`, `-f`; put values with spaces in quotes)\n\n"
           "**Examples**\n"
           "• `.ul 1` — first file in `.files`, type by extension\n"
           "• `.ul -f 1` — same file, but as a document\n"
           "• `.ul -v movie.mkv` — force video\n"
           "• `.ul -v -n \"My Movie\" -t https://t.me/channel/123 1` — video 1, renamed, thumbnail from that post")


async def _atags(path):
    """(title, artist, duration) of an audio file from its tags (ffprobe); title falls back to the file name."""
    import json as _json
    title = artist = None
    dur = 0
    try:
        pr = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=title,artist", "-of", "json", path,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(pr.communicate(), 30)
        f = _json.loads(out).get("format", {})
        tg = {k.lower(): v for k, v in (f.get("tags") or {}).items()}
        title, artist, dur = tg.get("title"), tg.get("artist"), int(float(f.get("duration") or 0))
    except Exception:
        pass
    return (title or os.path.splitext(os.path.basename(path))[0])[:60], (artist or "")[:60], dur


async def _vmeta(path, first=False):
    """(duration, width, height, thumb_path|None) of a video via ffprobe/ffmpeg."""
    dur = w = h = 0
    try:
        pr = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
            "-of", "default=nw=1", path, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(pr.communicate(), 30)
        for ln in out.decode().splitlines():
            k, _, v = ln.partition("=")
            try:
                if k == "width": w = int(v)
                elif k == "height": h = int(v)
                elif k == "duration": dur = int(float(v))
            except ValueError:
                pass
    except Exception:
        pass
    thumb = os.path.splitext(path)[0] + ".thumb.jpg"
    try:
        at = 0.0 if first else (min(max(dur * 0.1, 1.0), 30.0) if dur > 2 else 0.0)
        pr = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", path, "-frames:v", "1", "-vf",
            "scale='min(320,iw)':'min(320,ih)':force_original_aspect_ratio=decrease", "-q:v", "4", thumb)
        await asyncio.wait_for(pr.wait(), 60)
    except Exception:
        pass
    return dur, w, h, (thumb if os.path.exists(thumb) and os.path.getsize(thumb) > 0 else None)


_TOK = re.compile(r'"([^"]*)"|\u201c([^\u201d]*)\u201d|(\S+)')


def _parse_ul(body):
    """-> (type tags, -n name, -t thumbnail source, file selector); tags in any order, any case, glued or long."""
    flags, vals, rest = parse_flags(body, valued="nt")
    bad = flags - set("fvap")
    if bad:
        raise ValueError("Unknown tag " + " ".join(f"`-{x}`" for x in sorted(bad)))
    return flags, vals.get("n"), vals.get("t"), " ".join(rest)


async def _fetch_thumb(client, src, out):
    """Thumbnail from a t.me message link, an image URL or a web page (og:image) -> JPEG <=320px, <=200KB at `out`."""
    import io
    from urllib.parse import urljoin

    import aiohttp
    from PIL import Image
    m = re.match(r"https?://t\.me/(?:c/(\d+)|([A-Za-z0-9_]+))/(?:\d+/)?(\d+)", src)
    if m:
        chat = int("-100" + m.group(1)) if m.group(1) else m.group(2)
        msg = await client.get_messages(chat, int(m.group(3)))
        media = None
        if msg and not getattr(msg, "empty", False):
            media = msg.photo
            for k in ("video", "animation", "document", "audio", "sticker"):
                o = getattr(msg, k, None)
                if not media and o and getattr(o, "thumbs", None):
                    media = o.thumbs[-1]
            wp = getattr(msg, "web_page", None)
            if not media and wp and getattr(wp, "photo", None):
                media = wp.photo
        if not media:
            raise ValueError("that message has no photo")
        data = (await client.download_media(media, in_memory=True)).getvalue()
    else:
        if not src.startswith("http"):
            raise ValueError("give a t.me message link or an http(s) URL")
        async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"},
                                         timeout=aiohttp.ClientTimeout(total=30)) as ses:
            async def get(u):
                async with ses.get(u) as r:
                    r.raise_for_status()
                    return r.headers.get("content-type", ""), await r.content.read(15_000_000)
            ctype, data = await get(src)
            if not ctype.startswith("image/"):
                html = data.decode("utf-8", "ignore")
                pat = r'(?:property|name)=["\'](?:og:image|twitter:image)["\']'
                mm = (re.search(r'<meta[^>]+' + pat + r'[^>]*content=["\']([^"\']+)', html, re.I)
                      or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+' + pat, html, re.I))
                if not mm:
                    raise ValueError("no image found on that page")
                ctype, data = await get(urljoin(src, mm.group(1).replace("&amp;", "&")))
                if not ctype.startswith("image/"):
                    raise ValueError("the page image could not be downloaded")
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((320, 320))
    for q in (90, 80, 70, 55, 40):
        img.save(out, "JPEG", quality=q)
        if os.path.getsize(out) <= 200 * 1024:
            break
    return out


@Client.on_message(cmd("ul", "upload"))
async def ul_cmd(client, message):
    parts = message.text.split(None, 1)
    body = parts[1] if len(parts) > 1 else ""
    try:
        tags, cname, tsrc, raw = _parse_ul(body)
    except ValueError as e:
        return await message.edit(f"**❌ {e}**\n\n" + UL_HELP)
    if not raw or len(tags) > 1:
        return await message.edit(UL_HELP if not raw else "**❌ Use only one type tag** (`-f`, `-v`, `-a` or `-p`).")
    if raw.isdigit():
        items = _listing()
        if not 1 <= int(raw) <= len(items):
            return await message.edit(f"**❌ No file number** `{raw}` — run `.files` first.")
        raw = os.path.join(DOWNLOAD_DIR, items[int(raw) - 1][0])
    path = os.path.realpath(raw if os.path.isabs(raw) else os.path.join(WORKSPACE, raw))
    if not os.path.isfile(path) and not os.path.isabs(raw):  # bare file name inside downloads/
        path = os.path.realpath(os.path.join(DOWNLOAD_DIR, raw))
    if not path.startswith(DOWNLOAD_DIR + os.sep):
        return await message.edit("**❌ Only files inside** `downloads/` **can be uploaded.**")
    if not os.path.isfile(path):
        return await message.edit(f"**❌ File not found :-** `{rel_path(path)}`")
    ext = os.path.splitext(path)[1].lower()
    kind = {"f": "doc", "v": "video", "a": "audio", "p": "photo"}[next(iter(tags))] if tags else \
        ("photo" if ext in IMG else "video" if ext in VID else "audio" if ext in AUD else "doc")
    if kind == "photo" and (cname or tsrc):
        return await message.edit("**❌ `-n` and `-t` do not work with** `-p` **(photos have no name or thumbnail).**")
    name = os.path.basename(path)
    send_name = None
    if cname:
        send_name = os.path.basename(cname)
        if not os.path.splitext(send_name)[1]:
            send_name += ext
    msg = await message.edit(f"**• Uploading...**\n**• File :-** `{name}`\n**• As :-** `{kind}`"
                             + (f"\n**• Name :-** `{send_name}`" if send_name else ""))
    prog = Progress(msg, "Uploading", name)

    async def cb(cur, tot):
        await prog(cur, tot)

    reply_to = message.reply_to_message.id if message.reply_to_message else None
    kw = {"progress": cb}
    if reply_to:
        from pyrogram.types import ReplyParameters
        kw["reply_parameters"] = ReplyParameters(message_id=reply_to)
    thumb = None
    custom = None
    if tsrc:
        try:
            custom = await _fetch_thumb(client, tsrc, os.path.join(DOWNLOAD_DIR, f".thumb_{msg.id}.jpg"))
        except Exception as e:
            return await safe_edit(msg, f"**❌ Thumbnail failed :-** `{str(e)[:200]}`")
    if send_name:
        kw["file_name"] = send_name
    task_start(msg)
    t0 = time.time()
    try:
        if kind == "photo":
            await client.send_photo(message.chat.id, path, **kw)
        elif kind == "video":
            dur, w, h, thumb = await _vmeta(path)
            await client.send_video(message.chat.id, path, duration=dur, width=w, height=h, thumb=custom or thumb,
                                    supports_streaming=True, **kw)
        elif kind == "audio":
            ad = await _atags(path)
            await client.send_audio(message.chat.id, path, thumb=custom, title=ad[0], performer=ad[1],
                                    duration=ad[2], **kw)
        else:
            await client.send_document(message.chat.id, path, force_document=True, thumb=custom, **kw)
    except Exception as e:
        task_end(msg)
        return await safe_edit(msg, f"**❌ Upload failed :-** `{type(e).__name__}: {e}`")
    finally:
        for tmp in (thumb, custom):
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
    cancelled = is_cancelled(msg)
    task_end(msg)
    if cancelled:
        return await safe_edit(msg, "**🚫 Upload cancelled.**")
    el = int(time.time() - t0)
    await safe_edit(msg, f"**• Uploaded in {el} seconds.**\n**• File :-** `{rel_path(path)}`\n**• As :-** `{kind}`")


@Client.on_message(cmd("cancel", "stop"))
async def cancel_cmd(client, message):
    r = message.reply_to_message
    if r:
        ok = task_cancel(message.chat.id, r.id)
    else:  # no reply: cancel every running transfer in this chat
        keys = [k for k in TASKS if k[0] == message.chat.id]
        ok = bool(keys)
        for k in keys:
            task_cancel(*k)
    await safe_edit(message, "**🚫 Cancelling...**" if ok else
                    "**Usage :-** reply to a running download/upload status with `.cancel` (no reply cancels all in this chat)\n"
                    "**• Nothing is running here.**" if not r and not ok else "**• That message is not a running transfer.**")
    await asyncio.sleep(3)
    try:
        await message.delete()
    except Exception:
        pass


LRM, LRI, PDI = "\u200e", "\u2066", "\u2069"  # keep every line left-to-right, even with Hebrew file names


def _listing():
    items = []
    for n in os.listdir(DOWNLOAD_DIR):
        p = os.path.join(DOWNLOAD_DIR, n)
        if os.path.isfile(p):
            items.append((os.path.getmtime(p), n, os.path.getsize(p)))
    items.sort(reverse=True)
    return [(n, sz) for _, n, sz in items]


def _safe_path(name):
    p = os.path.realpath(os.path.join(DOWNLOAD_DIR, name))
    return p if p.startswith(DOWNLOAD_DIR + os.sep) and os.path.isfile(p) else None


def _ltr(text):
    return LRM + LRI + text + PDI


@Client.on_message(cmd("files", "downloads"))
async def files_cmd(client, message):
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    items = _listing()
    args = message.text.split(None, 2)[1:]
    sub = args[0].lower() if args else ""
    if sub in ("rm", "del", "delete") and len(args) > 1:
        rest = args[1].strip().strip("`")
        toks = rest.replace(",", " ").split()
        if toks and all(t.isdigit() for t in toks):
            names = [items[int(t) - 1][0] for t in toks if 1 <= int(t) <= len(items)]
        else:
            names = [rest]
        if TASKS:
            return await safe_edit(message, "**❌ A transfer is running.** Cancel it first with `.cancel`.")
        done, bad = [], []
        for n in names:
            p = _safe_path(n)
            if p:
                done.append((n, os.path.getsize(p)))
                os.remove(p)
            else:
                bad.append(n)
        lines = [_ltr(f"**☞ Deleted** `{len(done)}` file(s), `{human_size(sum(x[1] for x in done))}` freed")]
        lines += [_ltr(f"➥ `{n}`") for n, _ in done]
        lines += [_ltr(f"✗ not found: `{n}`") for n in bad]
        return await safe_edit(message, "\n".join(lines))
    if sub in ("clean", "clear", "purge"):
        if not items:
            return await safe_edit(message, "**☞ downloads/ is already empty**")
        total = sum(sz for _, sz in items)
        if "-y" not in args[1:] and "-y" not in message.text.split():
            return await safe_edit(message, _ltr(f"**☞ This deletes** `{len(items)}` files, `{human_size(total)}`") + "\n"
                                   + _ltr("Confirm with `.files clean -y`"))
        if TASKS:
            return await safe_edit(message, "**❌ A transfer is running.** Cancel it first with `.cancel`.")
        for n, _ in items:
            p = _safe_path(n)
            p and os.remove(p)
        return await safe_edit(message, _ltr(f"**☞ Cleaned** — `{len(items)}` files, `{human_size(total)}` freed"))
    if not items:
        return await message.edit("**☞ downloads/ is empty**")
    total = sum(sz for _, sz in items)
    lines = [_ltr(f"**☞ downloads/** — `{len(items)}` files, `{human_size(total)}`")]
    for i, (n, sz) in enumerate(items[:15], 1):
        lines.append(_ltr(f"➥ {i}. `{n}` ({human_size(sz)})"))
    if len(items) > 15:
        lines.append(_ltr(f"…and {len(items) - 15} more"))
    lines.append(_ltr("`.files rm <n|name>` · `.files clean -y`"))
    await message.edit("\n".join(lines))


RN_HELP = ("**• Rename a Telegram file and upload it again**\n\n"
           "**Usage :-** reply to a video / audio / file with `.rename <new name> [tags]`\n\n"
           "**Tags** (any order, any case)\n"
           "• `-f` — upload as a **file** (default for a video is **video** with a first-frame thumbnail)\n"
           "• `-v` — as a **video**  ·  `-a` — as **audio** (title/artist from its tags)\n"
           "• `-t <link>` — custom thumbnail: `t.me` message link, image URL or page URL\n\n"
           "**Examples**\n"
           "• `.rename test` — keeps the original extension\n"
           "• `.rename test.mkv` — new extension too\n"
           "• `.rename -f My Movie.mkv` — as a file\n"
           "• `.rename test -t https://t.me/channel/123` — thumbnail from that post")


@Client.on_message(cmd("rename", "rn"))
async def rename_cmd(client, message):
    import mimetypes
    import shutil
    r = message.reply_to_message
    parts = message.text.split(None, 1)
    try:
        flags, vals, rest = parse_flags(parts[1] if len(parts) > 1 else "", valued="t")
    except ValueError as e:
        return await message.edit(f"**❌ {e}**\n\n" + RN_HELP)
    media = next((getattr(r, k) for k in ("video", "document", "audio", "voice", "animation", "video_note")
                  if r and getattr(r, k, None)), None)
    if media is None or not rest or flags - set("fva") or len(flags) > 1:
        return await message.edit(RN_HELP)
    orig = getattr(media, "file_name", None) or ""
    mime = getattr(media, "mime_type", None) or ""
    oext = os.path.splitext(orig)[1] or mimetypes.guess_extension(mime) or (".mp4" if r.video or r.animation else "")
    new = os.path.basename(" ".join(rest).replace("\x00", "")).strip().strip(".") or "file"
    if not os.path.splitext(new)[1]:
        new += oext
    ext = os.path.splitext(new)[1].lower()
    if "f" in flags:
        kind = "doc"
    elif "v" in flags:
        kind = "video"
    elif "a" in flags:
        kind = "audio"
    else:
        kind = "video" if (r.video or ext in VID or mime.startswith("video/")) else \
            "audio" if (r.audio or ext in AUD or mime.startswith("audio/")) else "doc"
    wd = os.path.join(DOWNLOAD_DIR, f".rn_{message.id}")
    os.makedirs(wd, exist_ok=True)
    msg = await message.edit(f"**• Downloading...**\n**• File :-** `{orig or 'file'}`\n**• New name :-** `{new}`")
    task_start(msg)
    prog = Progress(msg, "Downloading", new)

    async def cb(cur, tot):
        await prog(cur, tot)

    thumb_dl = None
    try:
        src = await client.download_media(r, file_name=os.path.join(wd, "src"), progress=cb)
        if is_cancelled(msg) or not src or not os.path.exists(str(src)):
            return await safe_edit(msg, "**🚫 Cancelled.**" if is_cancelled(msg) else "**❌ Download failed.**")
        final = os.path.join(wd, new)
        os.replace(str(src), final)
        custom = None
        if vals.get("t"):
            try:
                thumb_dl = os.path.join(DOWNLOAD_DIR, f".thumb_{msg.id}.jpg")
                custom = await _fetch_thumb(client, vals["t"], thumb_dl)
            except Exception as e:
                return await safe_edit(msg, f"**❌ Thumbnail failed :-** `{str(e)[:200]}`")
        await safe_edit(msg, f"**• Uploading...**\n**• File :-** `{new}`\n**• As :-** `{kind}`")
        up = Progress(msg, "Uploading", new)

        async def ucb(cur, tot):
            await up(cur, tot)

        kw = {"progress": ucb}
        from pyrogram.types import ReplyParameters
        kw["reply_parameters"] = ReplyParameters(message_id=r.id)
        t0 = time.time()
        if kind == "video":
            dur, w, h, auto = await _vmeta(final, first=True)
            await client.send_video(message.chat.id, final, duration=dur or getattr(media, "duration", 0) or 0,
                                    width=w, height=h, thumb=custom or auto, supports_streaming=True, **kw)
        elif kind == "audio":
            ad = await _atags(final)
            await client.send_audio(message.chat.id, final, thumb=custom, title=ad[0], performer=ad[1], duration=ad[2], **kw)
        else:
            await client.send_document(message.chat.id, final, force_document=True, thumb=custom, **kw)
        if is_cancelled(msg):
            return await safe_edit(msg, "**🚫 Upload cancelled.**")
        await safe_edit(msg, f"**• Renamed and uploaded in {int(time.time() - t0)} seconds.**\n**• Name :-** `{new}`")
        await asyncio.sleep(4)
        try:
            await msg.delete()
        except Exception:
            pass
    except Exception as e:
        await safe_edit(msg, f"**❌ Failed :-** `{type(e).__name__}: {str(e)[:200]}`")
    finally:
        task_end(msg)
        shutil.rmtree(wd, ignore_errors=True)
        if thumb_dl and os.path.exists(thumb_dl):
            os.remove(thumb_dl)
