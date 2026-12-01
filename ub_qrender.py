"""Quote sticker renderer: transparent canvas with room for Telegram's time stamp, per-character font fallback."""
import re

from PIL import Image, ImageDraw, ImageFont

import ub_qfonts as F

EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
BG = (38, 54, 62, 255)
NAME_PX, TEXT_PX, LINE_H, AV, PAD, RADIUS, MAX_W, EMOJI_PX, GAP = 36, 38, 52, 100, 28, 38, 600, 42, 12
_RE_EMOJI = re.compile("(?:[\U0001F000-\U0001FFFF\u2600-\u27BF\u2B00-\u2BFF\u2190-\u21FF\u2300-\u23FF]"
                       "[\uFE0F\u200D\u20E3\U0001F3FB-\U0001F3FF]*"
                       "(?:\u200D[\U0001F000-\U0001FFFF\u2600-\u27BF][\uFE0F]?)*)")
_RE_HEB = re.compile("[\u0590-\u05FF]")
_emoji_cache = {}


def _emoji_img(ch):
    if ch not in _emoji_cache:
        img = None
        try:
            big = Image.new("RGBA", (160, 140), (0, 0, 0, 0))
            ImageDraw.Draw(big).text((0, 0), ch, font=ImageFont.truetype(EMOJI_FONT, 109), embedded_color=True)
            box = big.getbbox()
            if box:
                img = big.crop(box).resize((EMOJI_PX, EMOJI_PX), Image.LANCZOS)
        except Exception:
            img = None
        _emoji_cache[ch] = img
    return _emoji_cache[ch]


def _split(text):
    pos = 0
    for m in _RE_EMOJI.finditer(text):
        if m.start() > pos:
            yield text[pos:m.start()], False
        yield m.group(0), True
        pos = m.end()
    if pos < len(text):
        yield text[pos:], False


def runs(text, weight, size):
    """[(kind, str, font)] where kind is 't' (text in one font) or 'e' (emoji)."""
    out = []
    for part, is_e in _split(text):
        if is_e:
            out.append(("e", part, None))
            continue
        cur, buf = None, ""
        for ch in part:
            if ch in "\uFE0F\uFE0E" or F.invisible(ch):
                continue
            i = F.pick(ch)
            if buf and i != cur:
                out.append(("t", buf, F.font(cur, weight, size)))
                buf = ""
            cur = i
            buf += ch
        if buf:
            out.append(("t", buf, F.font(cur, weight, size)))
    return out


def width(rs):
    return sum((EMOJI_PX + 4) if k == "e" else f.getlength(s) for k, s, f in rs)


def wrap(text, weight, size, limit):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            t = (cur + " " + word).strip() if cur else word
            if width(runs(t, weight, size)) <= limit:
                cur = t
                continue
            if cur:
                lines.append(cur)
            cur = ""
            for ch in word:  # a single word wider than the bubble is broken by characters
                if width(runs(cur + ch, weight, size)) > limit and cur:
                    lines.append(cur)
                    cur = ""
                cur += ch
        lines.append(cur)
    return (lines[:12] + ["…"]) if len(lines) > 12 else lines


def draw_line(canvas, d, line, weight, size, x_left, x_right, y, rtl, fill=(255, 255, 255, 255)):
    base = y + int(size * 0.82)
    cur = x_right if rtl else x_left
    for kind, s, f in runs(line, weight, size):
        w = (EMOJI_PX + 4) if kind == "e" else f.getlength(s)
        if rtl:
            cur -= w
        if kind == "e":
            im = _emoji_img(s)
            if im:
                canvas.alpha_composite(im, (int(cur), int(y + (LINE_H - EMOJI_PX) / 2 + 3)))
        elif rtl:
            d.text((cur + w, base), s, font=f, fill=fill, direction="rtl", anchor="rs")
        else:
            d.text((cur, base), s, font=f, fill=fill, anchor="ls")
        if not rtl:
            cur += w
    return cur


def circle(img, size):
    img = img.convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask.resize((size, size), Image.LANCZOS))
    return out


def initial_avatar(name, color):
    import unicodedata
    ch = next((c for c in unicodedata.normalize("NFKC", name or "") if c.isalnum()), "?").upper()
    img = Image.new("RGBA", (AV, AV), tuple(color) + (255,))
    ImageDraw.Draw(img).text((AV / 2, AV / 2), ch, font=F.font(0, 700, 52), fill="white", anchor="mm")
    return circle(img, AV)
