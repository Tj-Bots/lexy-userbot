"""YouTube/social downloader: .ytdl <url> [-a audio] [-k keep file] [-d download only]. Uses yt-dlp + a cookies file."""
import asyncio
import os
import time

import yt_dlp
from pyrogram import Client

from ubcommon import (DOWNLOAD_DIR, Progress, parse_flags, bar, cmd, human_size, human_time, is_cancelled, rel_path, safe_edit,
                      task_end, task_start)

COOKIES = os.environ.get("YT_COOKIES") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cookies.txt")

HELP = ("**• YouTube / social downloader**\n\n"
        "**Usage :-** `.ytdl <url> [tags]` (alias `.yl`) (or reply to a message with a link)\n\n"
        "**Tags**\n"
        "• `-a` — download as **audio** (mp3) instead of video\n"
        "• `-k` — **keep** the file on the server (by default it is deleted after sending)\n"
        "• `-d` — download only, **don't send** (the file is kept, implies `-k`)\n"
        "• `-f` — image posts only: send the pictures as **files** (no compression)\n\n"
        "**Image posts** (Instagram, TikTok photos, Pinterest, Reddit...) are sent as a photo or an album.\n\n"
        "**Examples**\n"
        "• `.ytdl https://youtu.be/xxxx` — video, sent and deleted\n"
        "• `.ytdl -a https://youtu.be/xxxx` — mp3, sent and deleted\n"
        "• `.ytdl -k https://youtu.be/xxxx` — video, sent and kept")


async def _make_thumb(path, info, audio):
    """JPEG thumbnail (<=320px): a video frame via ffmpeg, or the cover image for audio. None on failure."""
    out = os.path.splitext(path)[0] + ".thumb.jpg"
    scale = "scale='min(320,iw)':'min(320,ih)':force_original_aspect_ratio=decrease"
    try:
        if not audio:
            dur = float(info.get("duration") or 0)
            at = min(max(dur * 0.1, 1.0), 30.0) if dur > 2 else 0.0
            cmd_ = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", path,
                    "-frames:v", "1", "-vf", scale, "-q:v", "4", out]
            p = await asyncio.create_subprocess_exec(*cmd_)
            await asyncio.wait_for(p.wait(), 60)
        else:
            url = info.get("thumbnail")
            if not url:
                return None
            raw = out + ".src"
            p = await asyncio.create_subprocess_exec("curl", "-sL", "-m", "30", "-o", raw, url)
            await asyncio.wait_for(p.wait(), 40)
            p = await asyncio.create_subprocess_exec("ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                                                     "-vf", scale, "-q:v", "4", out)
            await asyncio.wait_for(p.wait(), 30)
            os.path.exists(raw) and os.remove(raw)
        return out if os.path.exists(out) and os.path.getsize(out) > 0 else None
    except Exception as e:
        print(f"[ytdl] thumbnail failed: {type(e).__name__}: {e}")
        return None


def _opts(audio, hook):
    o = {"outtmpl": DOWNLOAD_DIR + "/%(title).80B [%(id)s].%(ext)s", "quiet": True, "no_warnings": True,
         "noplaylist": True, "progress_hooks": [hook], "js_runtimes": {"node": {}}, "socket_timeout": 30,
         "merge_output_format": "mp4", "restrictfilenames": False, "max_filesize": 2000 * 1024 * 1024}
    if audio:
        o["format"] = "bestaudio/best"
        o["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    else:
        o["format"] = ("bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/b[ext=mp4][height<=1080]/"
                       "bv*[height<=1080]+ba/b[height<=1080]/b")
    return o


def _download(url, audio, hook):
    last = None
    for use_cookies in (True, False):
        o = _opts(audio, hook)
        if use_cookies and os.path.exists(COOKIES):
            o["cookiefile"] = COOKIES
        elif use_cookies:
            continue
        try:
            with yt_dlp.YoutubeDL(o) as y:
                info = y.extract_info(url, download=True)
            path = (info.get("requested_downloads") or [{}])[0].get("filepath")
            return info, path
        except yt_dlp.utils.DownloadCancelled:
            raise
        except Exception as e:  # retry once without cookies
            last = e
    raise last


IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
VID_EXT = {".mp4", ".mkv", ".mov", ".webm", ".m4v"}


async def _gallery_flow(client, message, msg, url, keep, only, as_file):
    """Fallback for image posts (Instagram, TikTok photos, Pinterest, Reddit...): gallery-dl, then send photos
    (album when several) and videos. True when it handled the URL, False when it found nothing."""
    import shutil
    import sys

    from pyrogram.types import InputMediaDocument, InputMediaPhoto
    wd = os.path.join(DOWNLOAD_DIR, f".gd_{msg.id}")
    os.makedirs(wd, exist_ok=True)
    task_start(msg)
    t_start = time.time()
    try:
        await safe_edit(msg, "**• No video found, trying images...**")
        proc = await asyncio.create_subprocess_exec(sys.executable, "-m", "gallery_dl", "-q", "--no-mtime", "-D", wd, url,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        comm = asyncio.create_task(proc.communicate())
        waited = 0
        while True:
            done, _ = await asyncio.wait({comm}, timeout=1)
            if done:
                break
            waited += 1
            if is_cancelled(msg) or waited > 300:
                proc.kill()
                await comm
                break
        err = (comm.result()[1] or b"").decode("utf-8", "ignore").strip()[-300:] if comm.done() else ""
        if is_cancelled(msg):
            await safe_edit(msg, "**🚫 Download cancelled.**")
            return True
        files = sorted(os.path.join(r, f) for r, _, fs in os.walk(wd) for f in fs)
        imgs = [f for f in files if os.path.splitext(f)[1].lower() in IMG_EXT]
        vids = [f for f in files if os.path.splitext(f)[1].lower() in VID_EXT]
        if not imgs and not vids:
            print(f"[ytdl] gallery-dl found nothing for {url}: {err}")
            return False
        total = sum(os.path.getsize(f) for f in imgs + vids)
        dl_s = time.time() - t_start
        print(f"[ytdl] gallery-dl: {len(imgs)} images, {len(vids)} videos, {human_size(total)} in {dl_s:.1f}s")
        info = (f"**• Downloaded :-** `{len(imgs)}` image(s)" + (f", `{len(vids)}` video(s)" if vids else "")
                + f" · `{human_size(total)}` · `{dl_s:.1f}s`")
        if only:
            for f in imgs + vids:
                shutil.move(f, os.path.join(DOWNLOAD_DIR, os.path.basename(f)))
            await safe_edit(msg, info + "\n**• Kept in** `downloads/`")
            return True
        await safe_edit(msg, info + "\n**• Uploading...**")
        cid = message.chat.id
        t_up = time.time()
        if as_file:
            for i in range(0, len(imgs), 10):
                await safe_edit(msg, info + f"\n**• Uploading {i + 1}-{min(i + 10, len(imgs))} / {len(imgs)}...**")
                grp = [InputMediaDocument(f) for f in imgs[i:i + 10]]
                await (client.send_media_group(cid, grp) if len(grp) > 1 else client.send_document(cid, imgs[i], force_document=True))
        else:
            for i in range(0, len(imgs), 10):
                chunk = imgs[i:i + 10]
                if is_cancelled(msg):
                    return await safe_edit(msg, "**🚫 Upload cancelled.**") or True
                await safe_edit(msg, info + f"\n**• Uploading {i + 1}-{i + len(chunk)} / {len(imgs)}...**")
                try:
                    if len(chunk) == 1:
                        await client.send_photo(cid, chunk[0])
                    else:
                        await client.send_media_group(cid, [InputMediaPhoto(f) for f in chunk])
                except Exception as e:  # too big or odd size for a photo: send as files
                    print(f"[ytdl] photo send failed ({type(e).__name__}: {e}), sending as files")
                    for f in chunk:
                        await client.send_document(cid, f, force_document=True)
        for f in vids:
            await client.send_video(cid, f, supports_streaming=True)
        if keep:
            for f in imgs + vids:
                shutil.move(f, os.path.join(DOWNLOAD_DIR, os.path.basename(f)))
        print(f"[ytdl] gallery upload took {time.time() - t_up:.1f}s")
        await safe_edit(msg, info + ("\n**• Sent. Files kept in** `downloads/`" if keep else "\n**• Sent and deleted from the server.**"))
        return True
    except Exception as e:
        await safe_edit(msg, f"**❌ Images failed :-** `{type(e).__name__}: {str(e)[:200]}`")
        return True
    finally:
        task_end(msg)
        shutil.rmtree(wd, ignore_errors=True)


@Client.on_message(cmd("ytdl", "yl", "yt"))
async def ytdl_cmd(client, message):
    parts = message.text.split(None, 1)
    try:
        flags, _vals, rest = parse_flags(parts[1] if len(parts) > 1 else "", valued="")
    except ValueError as e:
        return await message.edit(f"**❌ {e}**\n\n" + HELP)
    bad = flags - set("akdf")
    if bad:
        return await message.edit("**❌ Unknown tag :-** " + " ".join(f"`-{b}`" for b in sorted(bad)) + "\n\n" + HELP)
    audio = "a" in flags
    only = "d" in flags
    keep = only or "k" in flags
    urls = [a for a in rest if a.startswith("http")]
    if not urls and message.reply_to_message:
        t = message.reply_to_message.text or message.reply_to_message.caption or ""
        urls = [w for w in t.split() if w.startswith("http")]
    if not urls:
        return await message.edit(HELP)
    url = urls[0]
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    msg = await message.edit("**• Fetching info...**")
    loop = asyncio.get_running_loop()
    st = {"last": 0.0}

    def hook(d):
        if is_cancelled(msg):
            raise yt_dlp.utils.DownloadCancelled()
        if d.get("status") != "downloading":
            return
        now = time.time()
        if now - st["last"] < 5:
            return
        st["last"] = now
        cur = d.get("downloaded_bytes") or 0
        tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
        pct = cur * 100 / tot if tot else 0
        text = (f"**• Downloading...**\n**• Progress :-** `[{bar(pct)}] {pct:.1f}%`\n"
                f"**• Done :-** `{human_size(cur)} / {human_size(tot)}`\n"
                f"**• Speed :-** `{human_size(d.get('speed') or 0)}/s`\n**• ETA :-** `{human_time(d.get('eta') or 0)}`")
        asyncio.run_coroutine_threadsafe(safe_edit(msg, text), loop)

    task_start(msg)
    t0 = time.time()
    try:
        info, path = await loop.run_in_executor(None, _download, url, audio, hook)
    except Exception as e:
        cancelled = is_cancelled(msg)
        task_end(msg)
        if cancelled:
            for f in os.listdir(DOWNLOAD_DIR):  # partial files of this download
                if f.endswith((".part", ".ytdl")):
                    os.remove(os.path.join(DOWNLOAD_DIR, f))
            return await safe_edit(msg, "**🚫 Download cancelled.**")
        if not audio and not any(h in url for h in ("youtube.com", "youtu.be")):
            if await _gallery_flow(client, message, msg, url, keep, only, "f" in flags):  # image post fallback
                return
        return await safe_edit(msg, f"**❌ Download failed :-** `{str(e)[:300]}`")
    if audio and path:
        path = os.path.splitext(path)[0] + ".mp3"
    if not path or not os.path.exists(path):
        return await safe_edit(msg, "**❌ Download failed :-** file not found after download")
    title = info.get("title", "")
    took = int(time.time() - t0)
    done = (f"**• Downloaded in {took} seconds.**\n**• Title :-** `{title[:80]}`\n"
            + (f"**• Downloaded to :- **`{rel_path(path)}`\n" if keep else "")
            + f"**• Size :-** `{human_size(os.path.getsize(path))}`")
    if only:
        return await safe_edit(msg, done)
    await safe_edit(msg, done + "\n**• Uploading...**")
    _p = Progress(msg, "Uploading", os.path.basename(path)[:60])

    async def prog(cur, tot):
        await _p(cur, tot)

    thumb = await _make_thumb(path, info, audio)
    try:
        if audio:
            artist = (info.get("artist") or info.get("creator") or info.get("uploader") or info.get("channel") or "")
            artist = artist.replace(" - Topic", "").strip()[:60]
            await client.send_audio(message.chat.id, path, title=(info.get("track") or title)[:60], performer=artist,
                                    duration=int(info.get("duration") or 0), thumb=thumb, progress=prog)
        else:
            await client.send_video(message.chat.id, path, caption=f"**{title[:200]}**",
                                    duration=int(info.get("duration") or 0), width=info.get("width") or 0,
                                    height=info.get("height") or 0, supports_streaming=True, thumb=thumb, progress=prog)
    except Exception as e:
        task_end(msg)
        return await safe_edit(msg, done + f"\n**❌ Upload failed :-** `{type(e).__name__}: {e}`\n"
                                          f"**• File kept :-** `{rel_path(path)}`")
    finally:
        if thumb and os.path.exists(thumb):
            os.remove(thumb)
    cancelled = is_cancelled(msg)
    task_end(msg)
    if cancelled:
        if not keep:
            os.path.exists(path) and os.remove(path)
        return await safe_edit(msg, "**🚫 Upload cancelled.**" + ("\n**• File kept.**" if keep else ""))
    if keep:
        return await safe_edit(msg, done + "\n**• Sent. File kept on the server.**")
    try:
        os.remove(path)
    except OSError:
        pass
    await safe_edit(msg, done + "\n**• Sent and deleted from the server.**")
