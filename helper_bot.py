"""Inline helper bot (@AssiBossBot) for the userbot: serves the interactive .help with topic buttons.
Runs inside the userbot process (own bot session). Only the userbot owner can use it."""
import asyncio
import os

from pyrogram import Client, filters
from pyrogram.enums import ButtonStyle, ParseMode
from pyrogram.errors import MessageNotModified
from pyrogram.types import (InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultArticle,
                            InputTextMessageContent)

import help_pages

bot = None
_owner = None
_username = None
_userbot = None
_bot_id = None
_sent = []  # (chat_id, message_id) of help messages sent by send_help, newest last


def _markup(rows):
    """rows of (label, callback, premium emoji id | None, style name)."""
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=target, icon_custom_emoji_id=icon,
                                                        style=ButtonStyle[style.upper()])
                                  for label, target, icon, style in row] for row in rows])


async def start(userbot):
    """Start the helper bot session and register its handlers. Raises on failure (caller prints and goes on)."""
    global bot, _owner, _username, _userbot, _bot_id
    _userbot = userbot
    cfg = {"api_id": int(os.environ.get("HELPER_API_ID") or os.environ["TG_API_ID"]),
           "api_hash": os.environ.get("HELPER_API_HASH") or os.environ["TG_API_HASH"],
           "bot_token": os.environ["HELPER_BOT_TOKEN"],
           "username": os.environ["HELPER_BOT_USERNAME"].lstrip("@")}
    me = await userbot.get_me()
    _owner = me.id
    if me.username:
        help_pages.OWNER_TAG = "@" + me.username
    _username = cfg["username"]
    bot = Client("helper_bot", api_id=cfg["api_id"], api_hash=cfg["api_hash"], bot_token=cfg["bot_token"],
                 in_memory=True)

    @bot.on_inline_query()
    async def _inline(client, q):
        if q.from_user.id != _owner:
            return await q.answer([], cache_time=0, is_personal=True)
        text, rows = help_pages.page("main")
        art = InlineQueryResultArticle(
            id="help", title="Help", description="Command list with topic buttons",
            input_message_content=InputTextMessageContent(text, parse_mode=ParseMode.HTML),
            reply_markup=_markup(rows))
        await q.answer([art], cache_time=0, is_personal=True)

    @bot.on_callback_query(filters.regex(r"^x$"))
    async def _close(client, cq):
        if cq.from_user.id != _owner:
            return await cq.answer("🔒 These buttons are for the owner only.", show_alert=True)
        if cq.message:  # sent directly by the bot: the bot deletes its own message
            try:
                await cq.message.delete()
                return await cq.answer("Closed")
            except Exception as e:
                print(f"[helper] direct close failed: {type(e).__name__}: {e}")
        target = None
        try:  # the inline message id carries the message id of the help message
            from pyrogram import utils as _u
            mid = getattr(_u.unpack_inline_message_id(cq.inline_message_id), "id", None)
            target = next((t for t in _sent if t[1] == mid), None)
        except Exception as e:
            print(f"[helper] close: could not read inline id: {type(e).__name__}: {e}")
        target = target or (_sent[-1] if _sent else None)
        try:
            if target:
                await _userbot.delete_messages(target[0], target[1])
                _sent.remove(target)
                return await cq.answer("Closed")
        except Exception as e:
            print(f"[helper] close failed: {type(e).__name__}: {e}")
        try:  # fallback: blank the message so it at least disappears from view
            await cq.edit_message_text("✖️ Closed")
        except Exception:
            pass
        await cq.answer()

    @bot.on_callback_query(filters.regex(r"^pg:"))
    async def _page(client, cq):
        if cq.from_user.id != _owner:
            return await cq.answer("🔒 These buttons are for the owner only.", show_alert=True)
        text, rows = help_pages.page(cq.data.split(":", 1)[1])
        try:
            await cq.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=_markup(rows))
        except MessageNotModified:
            pass
        await cq.answer()

    @bot.on_message(filters.private & filters.command(["start", "help"]))
    async def _start(client, m):
        if not m.from_user or m.from_user.id != _owner:
            return
        text, rows = help_pages.page("main")
        await client.send_message(m.chat.id, text, parse_mode=ParseMode.HTML, reply_markup=_markup(rows))

    await bot.start()
    _bot_id = (await bot.get_me()).id
    print(f"[helper] inline helper bot @{_username} started")


def in_bot_chat(message):
    """True when the command was typed in the owner's private chat with the helper bot."""
    return _bot_id is not None and message.chat.id == _bot_id


async def send_help_direct(userbot, message):
    """Send the help straight from the bot to the owner (premium button icons work in direct bot messages)."""
    if bot is None:
        return False
    text, rows = help_pages.page("main")
    sent = await bot.send_message(_owner, text, parse_mode=ParseMode.HTML, reply_markup=_markup(rows))
    print(f"[helper] help sent direct: message {sent.id}")
    try:
        await message.delete()
    except Exception:
        pass
    return True


async def send_help(userbot, message):
    """Send the inline help into the chat through the helper bot. False if it is not running or fails."""
    if bot is None:
        return False
    res = await userbot.get_inline_bot_results(_username, "help")
    if not res.results:
        return False
    sent = await userbot.send_inline_bot_result(message.chat.id, res.query_id, res.results[0].id)
    if sent is not None:
        _sent.append((sent.chat.id, sent.id))
        del _sent[:-20]
    print(f"[helper] help sent: message {getattr(sent, 'id', None)}")
    try:
        await message.delete()
    except Exception:
        pass
    return True


async def stop():
    if bot is not None:
        await bot.stop()
