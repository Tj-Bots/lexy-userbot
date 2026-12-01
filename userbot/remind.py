"""Reminders: .remind <when> <text>   e.g. .remind 10m call mom / .remind tomorrow 9am gym"""
import asyncio
from datetime import datetime

import dateparser
from pyrogram import Client
from pyrogram.types import ReplyParameters

from ubcommon import cmd


def _split(text):
    """Try the longest time prefix that dateparser understands (1-3 words)."""
    words = text.split()
    for n in (3, 2, 1):
        if len(words) > n:
            t = dateparser.parse(" ".join(words[:n]), settings={"PREFER_DATES_FROM": "future"})
            if t:
                return t, " ".join(words[:n]), " ".join(words[n:])
    return None, None, None


@Client.on_message(cmd("remind", "remindme"))
async def remind_cmd(client, message):
    if len(message.command) < 3:
        return await message.edit("**Usage :-** `.remind 10m text` or `.remind tomorrow 9am text`")
    when, label, body = _split(message.text.split(None, 1)[1])
    if not when:
        return await message.edit("**❌ Could not understand the time.** Try `10m`, `2h`, `tomorrow 9am`.")
    delay = (when - datetime.now()).total_seconds()
    if delay <= 0:
        return await message.edit("**❌ That time is in the past.**")
    await message.edit(f"**☞ Reminder set**\n➥ **In :-** `{label}`\n➥ **Text :-** `{body}`")
    await asyncio.sleep(delay)
    await client.send_message("me", f"**🔔 Reminder**\n\n`{body}`")
    try:
        if message.chat.id != (await client.get_me()).id:
            await client.send_message(message.chat.id, f"**🔔 Reminder**\n\n`{body}`",
                                      reply_parameters=ReplyParameters(message_id=message.id))
    except Exception:
        pass
