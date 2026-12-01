"""Chat management: purge, afk, schedule, note, ban/unban/mute/unmute/promote/demote, admins, members."""
import json
import os
import time
from datetime import datetime

import dateparser
from pyrogram import Client, enums, filters
from pyrogram.types import ChatPrivileges

from ubcommon import DATA_DIR, cmd, safe_edit
from userbot.managroup import get_target_user, is_admin

STATE = os.path.join(DATA_DIR, "ub_state.json")
_afk_seen = {}


def _load():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except Exception:
        return {}


def _save(d):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(d, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ---------------- purge ----------------
@Client.on_message(cmd("purge"))
async def purge_cmd(client, message):
    n = int(message.command[1]) if len(message.command) > 1 and message.command[1].isdigit() else 10
    n = min(n, 200)
    ids = [message.id]
    async for m in client.get_chat_history(message.chat.id, limit=500):
        if m.id != message.id and m.outgoing:
            ids.append(m.id)
        if len(ids) > n:
            break
    await client.delete_messages(message.chat.id, ids)


# ---------------- afk ----------------
@Client.on_message(cmd("afk", "back"))
async def afk_cmd(client, message):
    st = _load()
    if message.command[0].lower() == "back" or (st.get("afk") and len(message.command) == 1):
        st["afk"] = None
        _save(st)
        return await message.edit("**☞ AFK off — welcome back!**")
    reason = message.text.split(None, 1)[1] if len(message.command) > 1 else "I'm away right now."
    st["afk"] = {"since": time.time(), "reason": reason}
    _save(st)
    await message.edit(f"**☞ AFK on**\n➥ **Reason :-** `{reason}`\n➥ Send `.afk` or `.back` to turn it off.")


@Client.on_message(filters.private & ~filters.me & ~filters.bot, group=5)
async def afk_reply(client, message):
    st = _load().get("afk")
    if not st or not message.from_user:
        return
    uid = message.from_user.id
    if time.time() - _afk_seen.get(uid, 0) < 600:  # at most one auto-reply per user per 10 minutes
        return
    _afk_seen[uid] = time.time()
    mins = int((time.time() - st["since"]) / 60)
    await message.reply(f"**☞ I'm AFK**\n➥ **Reason :-** {st['reason']}\n➥ **Since :-** `{mins}` min ago")


# ---------------- schedule ----------------
@Client.on_message(cmd("schedule", "sch"))
async def schedule_cmd(client, message):
    words = message.text.split()[1:]
    when = text = None
    for n in (3, 2, 1):
        if len(words) > n:
            t = dateparser.parse(" ".join(words[:n]), settings={"PREFER_DATES_FROM": "future"})
            if t:
                when, text = t, " ".join(words[n:])
                break
    if not when:
        return await message.edit("**Usage :-** `.schedule 10m text` or `.schedule tomorrow 9am text`")
    if (when - datetime.now()).total_seconds() < 15:
        return await message.edit("**❌ Time must be at least 15 seconds from now.**")
    await client.send_message(message.chat.id, text, schedule_date=when)
    await message.edit(f"**☞ Scheduled**\n➥ **At :-** `{when:%Y-%m-%d %H:%M}`\n➥ **Text :-** `{text[:100]}`")


# ---------------- notes ----------------
@Client.on_message(cmd("note", "notes"))
async def note_cmd(client, message):
    args = message.command[1:]
    st = _load()
    notes = st.setdefault("notes", {})
    sub = args[0].lower() if args else "list"
    if sub == "save" and len(args) >= 2:
        body = message.text.split(None, 3)[3] if len(message.text.split(None, 3)) > 3 else (
            (message.reply_to_message.text or message.reply_to_message.caption or "") if message.reply_to_message else "")
        if not body:
            return await message.edit("**Usage :-** `.note save name text` (or reply to a message)")
        notes[args[1].lower()] = body
        _save(st)
        return await message.edit(f"**☞ Note saved :-** `{args[1].lower()}`")
    if sub in ("del", "rm") and len(args) >= 2:
        ok = notes.pop(args[1].lower(), None) is not None
        _save(st)
        return await message.edit("**☞ Note deleted.**" if ok else "**❌ No such note.**")
    if sub == "get" and len(args) >= 2:
        n = notes.get(args[1].lower())
        return await message.edit(n if n else "**❌ No such note.**")
    if sub == "list":
        if not notes:
            return await message.edit("**☞ No notes yet.** Use `.note save name text`")
        return await message.edit("**☞ Notes**\n" + "\n".join(f"➥ `{k}`" for k in sorted(notes)))
    n = notes.get(sub)  # .note name
    await message.edit(n if n else "**Usage :-** `.note save|get|del|list`")


# ---------------- group moderation ----------------
async def _target(client, message):
    if not await is_admin(client, message.chat.id):
        await message.edit("**❌ You are not an admin here.**")
        return None
    u = await get_target_user(client, message)
    if not u:
        await message.edit("**Usage :-** reply to a user, or add `@user` / id")
    return u


@Client.on_message(cmd("ban", "unban"))
async def ban_cmd(client, message):
    u = await _target(client, message)
    if not u:
        return
    try:
        if message.command[0].lower() == "ban":
            await client.ban_chat_member(message.chat.id, u.id)
            await message.edit(f"**🚫 {u.mention} was banned.**")
        else:
            await client.unban_chat_member(message.chat.id, u.id)
            await message.edit(f"**✅ {u.mention} was unbanned.**")
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("mute", "unmute"))
async def mute_cmd(client, message):
    u = await _target(client, message)
    if not u:
        return
    try:
        if message.command[0].lower() == "mute":
            from pyrogram.types import ChatPermissions
            await client.restrict_chat_member(message.chat.id, u.id, ChatPermissions())
            await message.edit(f"**🔇 {u.mention} was muted.**")
        else:
            chat = await client.get_chat(message.chat.id)
            await client.restrict_chat_member(message.chat.id, u.id, chat.permissions)
            await message.edit(f"**🔊 {u.mention} was unmuted.**")
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("promote", "demote"))
async def promote_cmd(client, message):
    u = await _target(client, message)
    if not u:
        return
    try:
        if message.command[0].lower() == "promote":
            p = ChatPrivileges(can_manage_chat=True, can_delete_messages=True, can_restrict_members=True,
                               can_pin_messages=True, can_invite_users=True)
            await client.promote_chat_member(message.chat.id, u.id, privileges=p)
            await message.edit(f"**⭐ {u.mention} is now an admin.**")
        else:
            await client.promote_chat_member(message.chat.id, u.id, privileges=ChatPrivileges(can_manage_chat=False))
            await message.edit(f"**⬇️ {u.mention} is no longer an admin.**")
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("admins", "members"))
async def list_cmd(client, message):
    admins = message.command[0].lower() == "admins"
    msg = await message.edit("**☞ Loading...**")
    flt = enums.ChatMembersFilter.ADMINISTRATORS if admins else enums.ChatMembersFilter.RECENT
    rows = []
    try:
        async for m in client.get_chat_members(message.chat.id, filter=flt, limit=40):
            if m.user.is_deleted:
                continue
            tag = f"@{m.user.username}" if m.user.username else m.user.first_name
            rows.append(f"➥ {tag} (`{m.user.id}`)")
    except Exception as e:
        return await safe_edit(msg, f"**❌ Error :-** `{e}`")
    await safe_edit(msg, f"**☞ {'Admins' if admins else 'Recent members'}** ({len(rows)})\n" + "\n".join(rows[:40]))
