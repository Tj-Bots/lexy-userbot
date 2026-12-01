"""Quote sticker: reply with .q [N] -> QuotLy-style sticker (avatar, real name, emoji status, reply block)."""
import asyncio
import hashlib
import io
import os

from PIL import Image, ImageDraw
from pyrogram import Client

import ub_qrender as R
import ub_qrich as Q
from ubcommon import DOWNLOAD_DIR, cmd, safe_edit

COLORS = [(255, 132, 94), (154, 209, 100), (229, 202, 119), (92, 175, 250), (182, 148, 249), (255, 138, 172), (79, 209, 197)]
TIME_STRIP = 78  # transparent strip at the bottom: Telegram's time stamp sits here, not on the text


def _color(key):
    return COLORS[int(hashlib.md5(str(key).encode()).hexdigest(), 16) % len(COLORS)]


def _row_layout(it):
    chars = it.get("chars") or [(c, 0) for c in ((it["text"] or "…").strip())]
    lines = Q.wrap(chars, R.MAX_W - 10)
    nw = R.width(R.runs(it["name"], 700, R.NAME_PX)) + (R.EMOJI_PX + 12 if it.get("status") else 0)
    tw = max([Q.width(x) + (Q.QI if Q.isq(x) else 0) for x in lines] + [nw])
    rep = None
    if it.get("reply"):
        rn, rt = it["reply"]
        rl = R.wrap(rt.replace("\n", " "), 400, 30, R.MAX_W - 50)
        rep = (rn, rl[0] + ("…" if len(rl) > 1 else ""))
        tw = max(tw, R.width(R.runs(rep[1], 400, 30)) + 40)
    bw = int(min(R.MAX_W, max(tw, 200))) + R.PAD * 2
    bh = R.PAD + R.NAME_PX + 14 + (76 if rep else 0) + len(lines) * R.LINE_H + 2 * Q.QP * sum(1 for g in Q.groups(lines) if g[0]) + 8 * sum(1 for g in Q.groups(lines) if g[0]) + R.PAD - 6
    return lines, rep, bw, bh


def render(items):
    rows = [(it,) + _row_layout(it) for it in items]
    width = R.AV + R.GAP + max(r[3] for r in rows) + 10
    height = sum(r[4] for r in rows) + 12 * (len(rows) + 1)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    y = 12
    for it, lines, rep, bw, bh in rows:
        x0 = R.AV + R.GAP
        d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=R.RADIUS, fill=R.BG)
        d.polygon([(x0, y + bh - 34), (x0 - 14, y + bh), (x0 + 28, y + bh - 2)], fill=R.BG)
        av = it["avatar"] or R.initial_avatar(it["name"], it["color"])
        canvas.alpha_composite(av, (0, y + bh - R.AV))
        col = tuple(it["color"]) + (255,)
        end = R.draw_line(canvas, d, it["name"], 700, R.NAME_PX, x0 + R.PAD, 0, y + R.PAD - 6, False, col)
        if it.get("status"):
            canvas.alpha_composite(it["status"], (int(end) + 12, y + R.PAD - 2))
        ty = y + R.PAD + R.NAME_PX + 12
        if rep:
            d.rounded_rectangle((x0 + R.PAD, ty, x0 + bw - R.PAD, ty + 68), radius=14, fill=(0, 0, 0, 70))
            d.rounded_rectangle((x0 + R.PAD, ty, x0 + R.PAD + 7, ty + 68), radius=3, fill=col)
            R.draw_line(canvas, d, rep[0], 700, 26, x0 + R.PAD + 20, 0, ty + 3, False, col)
            R.draw_line(canvas, d, rep[1], 400, 28, x0 + R.PAD + 20, 0, ty + 33, False, (230, 230, 230, 255))
            ty += 76
        for kind, grp in Q.groups(lines):
            isq = bool(kind)
            bl, br = x0 + R.PAD - 4, x0 + bw - R.PAD + 4
            lx, rx, gy = x0 + R.PAD, x0 + bw - R.PAD, ty
            if isq:
                h = len(grp) * R.LINE_H + 2 * Q.QP
                d.rounded_rectangle((bl, ty, br, ty + h), radius=10, fill=(0, 0, 0, 70))
                d.rounded_rectangle((bl, ty, bl + 6, ty + h), radius=3, fill=col)
                if kind & Q.QUOTE:
                    d.text((br - 12, ty + 2), "\u201D", font=Q.F.font(0, 700, 44), fill=col[:3] + (150,), anchor="ra")
                lx, rx, gy = bl + 20, br - 44, ty + Q.QP
            for ln in grp:
                rtl = bool(R._RE_HEB.search("".join(c for c, _ in ln)))
                Q.draw_line(canvas, d, ln, lx, rx, gy, rtl)
                gy += R.LINE_H
            ty += len(grp) * R.LINE_H + (2 * Q.QP + 8 if isq else 0)
        y += bh + 12
    m = 14
    out = Image.new("RGBA", (canvas.width + 2 * m, canvas.height + m + TIME_STRIP), (0, 0, 0, 0))
    out.alpha_composite(canvas, (m, m))
    s = 512 / max(out.size)
    return out.resize((max(1, int(out.width * s)), max(1, int(out.height * s))), Image.LANCZOS)


async def _download_img(client, media, tag):
    path = None
    try:
        path = await client.download_media(media, file_name=f"{DOWNLOAD_DIR}/{tag}_")
        if not path:
            return None
        try:
            return Image.open(str(path)).convert("RGBA").copy()
        except Exception:  # animated (video) profile photo: take one frame with ffmpeg
            frame = str(path) + ".frame.png"
            p = await asyncio.create_subprocess_exec("ffmpeg", "-y", "-loglevel", "error", "-i", str(path),
                                                     "-frames:v", "1", frame)
            await asyncio.wait_for(p.wait(), 30)
            try:
                return Image.open(frame).convert("RGBA").copy()
            finally:
                os.path.exists(frame) and os.remove(frame)
    finally:
        if path:
            try:
                os.remove(str(path))
            except OSError:
                pass


async def _avatar(client, user):
    errs = []
    for how in ("chat", "photos"):
        try:
            if how == "chat":
                ph = getattr(await client.get_chat(user.id), "photo", None)
            else:
                ph = None
                async for x in client.get_chat_photos(user.id, limit=1):
                    ph = x
                    break
            if not ph:
                errs.append(f"{how}: no photo")
                continue
            img = await _download_img(client, ph, "q_av")
            if img:
                return R.circle(img, R.AV)
            errs.append(f"{how}: empty download")
        except Exception as e:
            errs.append(f"{how}: {type(e).__name__}: {e}")
    print(f"[quote] avatar failed for {user.id}: " + " | ".join(errs))
    return None


async def _status(client, user):
    """Emoji status as an image; static sticker/thumbnail if possible, else its plain emoji char; None when unset."""
    try:
        full = await client.get_users(user.id)
        cid = getattr(getattr(full, "emoji_status", None), "custom_emoji_id", None)
        if not cid:
            return None
        sts = await client.get_custom_emoji_stickers([int(cid)])
        if not sts:
            return None
        st = sts[0]
        src = None if (st.is_animated or st.is_video) else st
        if src is None and getattr(st, "thumbs", None):
            src = st.thumbs[0]
        if src is not None:
            img = await _download_img(client, src, "q_st")
            if img:
                return img.resize((R.EMOJI_PX, R.EMOJI_PX), Image.LANCZOS)
        return R._emoji_img(st.emoji) if st.emoji else None
    except Exception as e:
        print(f"[quote] status failed for {user.id}: {type(e).__name__}: {e}")
        return None


def _label(m):
    if m.text or m.caption:
        return m.text or m.caption
    if m.sticker:
        return m.sticker.emoji or "[sticker]"
    return "[" + (str(m.media).split(".")[-1].lower() if m.media else "message") + "]"


def _chars(m):
    """Message text with its Telegram formatting as [(char, flags)]."""
    text = m.text or m.caption
    if not text:
        return [(c, 0) for c in _label(m)]
    return Q.parse(text, m.entities if m.text else m.caption_entities)


def _full_name(u):
    return " ".join(filter(None, [u.first_name, u.last_name])) or "User"


@Client.on_message(cmd("q", "quote"))
async def quote_cmd(client, message):
    r = message.reply_to_message
    if not r:
        return await message.edit("**Usage :-** reply to a message with `.q` (`.q 3` quotes 3 messages)")
    n = int(message.command[1]) if len(message.command) > 1 and message.command[1].isdigit() else 1
    n = max(1, min(n, 5))
    await message.edit("**☞ Making a quote...**")
    ids = list(range(r.id, r.id + n))
    msgs = [m for m in await client.get_messages(message.chat.id, ids) if m and not getattr(m, "empty", False)]
    items, cache = [], {}
    for m in msgs:
        u = m.from_user
        rep = None
        rm = getattr(m, "reply_to_message", None)
        if rm and not getattr(rm, "empty", False):
            rn = _full_name(rm.from_user) if rm.from_user else (rm.sender_chat.title if rm.sender_chat else "User")
            rep = (rn, _label(rm))
        if u:
            if u.id not in cache:
                cache[u.id] = (await _avatar(client, u), await _status(client, u))
            av, stt = cache[u.id]
            items.append({"name": _full_name(u), "text": _label(m), "chars": _chars(m), "avatar": av, "status": stt,
                          "color": _color(u.id), "reply": rep})
        else:
            title = (m.sender_chat.title if m.sender_chat else None) or "Channel"
            items.append({"name": title, "text": _label(m), "chars": _chars(m), "avatar": None, "status": None,
                          "color": _color(title), "reply": rep})
    if not items:
        return await safe_edit(message, "**❌ Nothing to quote.**")
    img = await asyncio.get_running_loop().run_in_executor(None, render, items)
    buf = io.BytesIO()
    img.save(buf, format="WEBP", lossless=True)
    buf.name = "quote.webp"
    buf.seek(0)
    await client.send_sticker(message.chat.id, buf)
    await message.delete()

