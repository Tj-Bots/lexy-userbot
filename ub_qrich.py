"""Rich text for quote stickers: Telegram entities -> styled chars, wrapping and drawing."""
from PIL import Image, ImageDraw

import ub_qfonts as F
import ub_qrender as R

B, I, CODE, LINK, U, S, SPOIL, QUOTE, PREB = 1, 2, 4, 8, 16, 32, 64, 128, 256
BLOCK = QUOTE | PREB
LINK_COL = (110, 175, 255, 255)
QI, QP = 56, 12  # quote box: extra inner width, vertical padding
_MAP = {"BOLD": B, "ITALIC": I, "CODE": CODE, "PRE": CODE | PREB, "TEXT_LINK": LINK, "URL": LINK, "MENTION": LINK,
        "TEXT_MENTION": LINK, "HASHTAG": LINK, "CASHTAG": LINK, "EMAIL": LINK, "BOT_COMMAND": LINK,
        "PHONE_NUMBER": LINK, "UNDERLINE": U, "STRIKETHROUGH": S, "SPOILER": SPOIL, "BLOCKQUOTE": QUOTE}


def parse(text, ents):
    """text + Telegram entities (UTF-16 offsets) -> [(char, flags)]."""
    idx16 = []
    for i, ch in enumerate(text):
        idx16.append(i)
        if ord(ch) > 0xFFFF:
            idx16.append(i)
    flags = [0] * len(text)
    for e in ents or []:
        f = _MAP.get(getattr(e.type, "name", str(e.type)).upper())
        if not f or e.offset >= len(idx16):
            continue
        lo = idx16[e.offset]
        hi = idx16[min(e.offset + e.length, len(idx16)) - 1] + 1
        for k in range(lo, hi):
            flags[k] |= f
    return list(zip(text, flags))


def _segs(line):
    out = []
    for ch, fl in line:
        if out and out[-1][1] == fl:
            out[-1][0] += ch
        else:
            out.append([ch, fl])
    return out


def _seg_runs(s, fl):
    rs = R.runs(s, 700 if fl & B else 400, R.TEXT_PX)
    if fl & CODE:
        mono = F.font(F.MONO, 400, R.TEXT_PX - 8)
        rs = [(k, t, mono if k == "t" and all(ord(c) in F._cmaps[F.MONO] for c in t) else f) for k, t, f in rs]
    return rs


def width(line):
    return sum(R.width(_seg_runs(s, fl)) for s, fl in _segs(line))


def _words(para):
    out, cur = [], []
    for c in para:
        if c[0] == " ":
            out.append(cur)
            cur = []
        else:
            cur.append(c)
    out.append(cur)
    return [w for w in out if w] or [[]]


def wrap(chars, limit):
    paras = [[]]
    for c in chars:
        if c[0] == "\n":
            paras.append([])
        else:
            paras[-1].append(c)
    lines = []
    for para in paras:
        lim = limit - QI if para and para[0][1] & BLOCK else limit
        cur = []
        for word in _words(para):
            trial = (cur + [(" ", cur[-1][1] & word[0][1])] if cur else []) + word
            if width(trial) <= lim:
                cur = trial
                continue
            if cur:
                lines.append(cur)
                cur = []
            for c in word:
                if cur and width(cur + [c]) > lim:
                    lines.append(cur)
                    cur = []
                cur.append(c)
        lines.append(cur)
    return (lines[:12] + [[("…", 0)]]) if len(lines) > 12 else lines


def isq(line):
    return bool(line and line[0][1] & BLOCK)


def line_kind(ln):
    return (ln[0][1] & BLOCK) if ln else 0


def groups(lines):
    """[(is_quote, [lines])] with consecutive quote lines merged into one group."""
    out = []
    for ln in lines:
        q = (line_kind(ln))
        if out and out[-1][0] == q:
            out[-1][1].append(ln)
        else:
            out.append((q, [ln]))
    return out


def _put(canvas, d, s, f, x, base, fill, rtl, w, italic):
    tgt, dd = (Image.new("RGBA", canvas.size, (0, 0, 0, 0)), None) if italic else (canvas, d)
    dd = dd or ImageDraw.Draw(tgt)
    if rtl:
        dd.text((x + w, base), s, font=f, fill=fill, direction="rtl", anchor="rs")
    else:
        dd.text((x, base), s, font=f, fill=fill, anchor="ls")
    if italic:
        canvas.alpha_composite(tgt.transform(tgt.size, Image.AFFINE, (1, 0.2, -0.2 * base, 0, 1, 0),
                                             resample=Image.BICUBIC))


def draw_line(canvas, d, line, x_left, x_right, y, rtl):
    base = y + int(R.TEXT_PX * 0.82)
    cur = x_right if rtl else x_left
    for s, fl in _segs(line):
        rs = _seg_runs(s, fl)
        sw = R.width(rs)
        x = cur - sw if rtl else cur
        if fl & CODE and not fl & PREB:
            d.rounded_rectangle((x - 2, y + 8, x + sw + 2, y + R.LINE_H - 8), radius=8, fill=(255, 255, 255, 56))
        if fl & SPOIL:
            d.rounded_rectangle((x, y + 6, x + sw, y + R.LINE_H - 4), radius=8, fill=(105, 122, 134, 255))
        else:
            px = x + sw if rtl else x
            fill = LINK_COL if fl & LINK else (255, 255, 255, 255)
            for kind, t, f in rs:
                w = (R.EMOJI_PX + 4) if kind == "e" else f.getlength(t)
                if rtl:
                    px -= w
                if kind == "e":
                    im = R._emoji_img(t)
                    if im:
                        canvas.alpha_composite(im, (int(px), int(y + (R.LINE_H - R.EMOJI_PX) / 2 + 3)))
                else:
                    _put(canvas, d, t, f, px, base, fill, rtl, w, bool(fl & I))
                if not rtl:
                    px += w
        if fl & U:
            d.rectangle((x, base + 5, x + sw, base + 7), fill=LINK_COL if fl & LINK else (255, 255, 255, 255))
        if fl & S:
            d.rectangle((x, y + R.LINE_H // 2 - 2, x + sw, y + R.LINE_H // 2), fill=(255, 255, 255, 255))
        cur = x if rtl else cur + sw
    return cur
