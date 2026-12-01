"""Shared helpers for the userbot plugins (English commands, '!' or '.' prefix)."""
import os
import time

from pyrogram import StopTransmission, filters
from pyrogram.errors import FloodWait, MessageNotModified

PREFIXES = ["!", "."]
WORKSPACE = os.path.dirname(os.path.abspath(__file__))  # the project folder
DOWNLOAD_DIR = os.path.join(WORKSPACE, "downloads")
DATA_DIR = os.path.join(WORKSPACE, "data")
FONT_DIR = os.path.join(WORKSPACE, "fonts")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
START_TIME = time.time()
UPDATE_EVERY = 5  # seconds between progress edits

_me_cache = {}
TASKS = {}  # (chat_id, status_message_id) -> {"cancel": bool}: running transfers that .cancel can stop


def task_start(msg):
    TASKS[(msg.chat.id, msg.id)] = {"cancel": False}


def task_end(msg):
    TASKS.pop((msg.chat.id, msg.id), None)


def task_cancel(chat_id, msg_id):
    t = TASKS.get((chat_id, msg_id))
    if t:
        t["cancel"] = True
    return bool(t)


def is_cancelled(msg):
    return bool(TASKS.get((msg.chat.id, msg.id), {}).get("cancel"))


def cmd(*names):
    """Own-message command filter: .name or !name."""
    return filters.command(list(names), prefixes=PREFIXES) & filters.me


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1024


def human_time(sec):
    sec = int(max(sec, 0))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    parts = [f"{v}{u}" for v, u in ((d, "d"), (h, "h"), (m, "m")) if v]
    if s or not parts:
        parts.append(f"{s}s")
    return " ".join(parts)


def bar(pct, width=10):
    filled = int(width * max(0, min(pct, 100)) / 100)
    return "■" * filled + "□" * (width - filled)


def rel_path(path):
    """Path relative to the workspace, e.g. downloads/photo.jpg."""
    try:
        return os.path.relpath(str(path), WORKSPACE)
    except ValueError:
        return str(path)


async def safe_edit(msg, text, **kw):
    try:
        return await msg.edit(text, **kw)
    except MessageNotModified:
        return msg
    except FloodWait as e:
        return msg


async def owner_tag(client):
    """'@username' (or the first name) of the account the userbot runs on."""
    if "tag" not in _me_cache:
        me = await client.get_me()
        _me_cache["tag"] = f"@{me.username}" if me.username else me.first_name
    return _me_cache["tag"]


class Progress:
    """Throttled progress reporter: edits the status message at most every UPDATE_EVERY seconds."""

    def __init__(self, msg, title, name):
        self.msg, self.title, self.name = msg, title, name
        self.t0 = time.time()
        self.last = 0.0

    async def __call__(self, current, total):
        if is_cancelled(self.msg):
            raise StopTransmission
        now = time.time()
        if now - self.last < UPDATE_EVERY:
            return
        self.last = now
        el = max(now - self.t0, 0.001)
        speed = current / el
        pct = (current * 100 / total) if total else 0
        eta = ((total - current) / speed) if (total and speed) else 0
        text = (f"**• {self.title}...**\n"
                f"**• File :-** `{self.name}`\n"
                f"**• Progress :-** `[{bar(pct)}] {pct:.1f}%`\n"
                f"**• Done :-** `{human_size(current)} / {human_size(total)}`\n"
                f"**• Speed :-** `{human_size(speed)}/s`\n"
                f"**• ETA :-** `{human_time(eta)}`")
        await safe_edit(self.msg, text)


import re as _re

_TOK = _re.compile(r'"([^"]*)"|\u201c([^\u201d]*)\u201d|(\S+)')
_DASH = _re.compile("^[\u2010-\u2015\u2212]+")
LONG_FLAGS = {"audio": "a", "keep": "k", "download": "d", "file": "f", "video": "v", "photo": "p",
              "name": "n", "thumb": "t", "thumbnail": "t"}


def parse_flags(body, valued="nt"):
    """Order-free tag parser -> (flags set, values dict, positional tokens).
    Tags may sit anywhere, are case-insensitive, can be glued (-ak) or long (--audio), and typographic dashes
    (iOS turns '-' into an en/em dash) count as '-'. Letters in `valued` take the next token as their value."""
    toks = [a or b or c for a, b, c in _TOK.findall((body or "").replace("`", ""))]
    flags, vals, rest, i = set(), {}, [], 0
    while i < len(toks):
        t = toks[i]
        d = _DASH.sub("-", t) if t[:1] in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212" else t
        low = d.lstrip("-").lower()
        if d.startswith("-") and len(d) > 1 and low in LONG_FLAGS and (d.startswith("--") or len(low) > 2):
            letters = [LONG_FLAGS[low]]
        elif _re.fullmatch(r"-[A-Za-z]{1,6}", d):
            letters = list(d[1:].lower())
        else:
            rest.append(t)
            i += 1
            continue
        for ch in letters:
            if ch in valued:
                i += 1
                if i >= len(toks):
                    raise ValueError(f"`-{ch}` needs a value")
                vals[ch] = toks[i]
            else:
                flags.add(ch)
        i += 1
    return flags, vals, rest
