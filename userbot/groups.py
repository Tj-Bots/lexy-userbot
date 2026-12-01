import asyncio
import json
import os
from datetime import datetime

from pyrogram import Client, filters, enums
from pyrogram.types import Message

# ==================== Channels cache ====================
import os as _os
CHANNELS_CACHE_FILE = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "data", "admin_channels_cache.json")

ADMIN_STATUS = (
    enums.ChatMemberStatus.ADMINISTRATOR,
    enums.ChatMemberStatus.OWNER,
)
MEMBER_STATUS = (
    enums.ChatMemberStatus.MEMBER,
    enums.ChatMemberStatus.ADMINISTRATOR,
    enums.ChatMemberStatus.OWNER,
)


def load_channels_cache():
    try:
        if os.path.exists(CHANNELS_CACHE_FILE):
            with open(CHANNELS_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("channels", [])
    except Exception:
        pass
    return []


def save_channels_cache(channels):
    try:
        with open(CHANNELS_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(
                {"last_update": datetime.now().isoformat(), "channels": channels},
                f,
                indent=2,
                ensure_ascii=False,
            )
    except Exception:
        pass


# ==================== Target resolving ====================
async def resolve_target(client: Client, message: Message):
    """Resolve a user from a reply, an ID, a username or a phone number.

    Numeric arguments are cast to int so Pyrogram won't treat them as a phone
    number (that is what caused PHONE_NOT_OCCUPIED).
    """
    if message.reply_to_message and message.reply_to_message.from_user:
        return await client.get_users(message.reply_to_message.from_user.id)

    if len(message.command) < 2:
        return None

    raw = message.command[1].strip()

    for prefix in ("https://t.me/", "http://t.me/", "t.me/", "@"):
        if raw.lower().startswith(prefix.lower()):
            raw = raw[len(prefix):]
            break
    raw = raw.strip("/")

    if raw.lstrip("-").isdigit():
        raw = int(raw)

    return await client.get_users(raw)


async def get_common_chats(client: Client, user_id: int):
    """Groups in real time + admin channels from cache, as (id, title, is_channel)."""
    chats = []

    try:
        for chat in await client.get_common_chats(user_id):
            chats.append((chat.id, chat.title, chat.type == enums.ChatType.CHANNEL))
    except Exception:
        pass

    known = {c[0] for c in chats}
    for channel in load_channels_cache():
        if channel["id"] in known:
            continue
        try:
            member = await client.get_chat_member(channel["id"], user_id)
            if member.status in MEMBER_STATUS:
                chats.append((channel["id"], channel["title"], True))
        except Exception:
            pass
        await asyncio.sleep(0.03)

    return chats


async def i_can_restrict(client: Client, chat_id: int):
    try:
        member = await client.get_chat_member(chat_id, "me")
    except Exception:
        return False
    if member.status == enums.ChatMemberStatus.OWNER:
        return True
    if member.status != enums.ChatMemberStatus.ADMINISTRATOR:
        return False
    privileges = getattr(member, "privileges", None)
    return bool(privileges and privileges.can_restrict_members)


# ==================== Auto-update on any channel post ====================
@Client.on_message(filters.channel)
async def update_channel_on_message(client, message):
    chat = message.chat
    if chat.type != enums.ChatType.CHANNEL:
        return

    channels = load_channels_cache()
    if any(c["id"] == chat.id for c in channels):
        return

    try:
        member = await client.get_chat_member(chat.id, "me")
        if member.status in ADMIN_STATUS:
            channels.append({"id": chat.id, "title": chat.title})
            save_channels_cache(channels)
            print(f"✅ Added channel to cache: {chat.title}")
    except Exception:
        pass


# ==================== Auto-update on join / leave ====================
@Client.on_chat_member_updated()
async def monitor_channel_updates(client, update):
    chat = update.chat
    if chat.type != enums.ChatType.CHANNEL:
        return

    old = update.old_chat_member
    new = update.new_chat_member

    is_self_old = bool(old and old.user and old.user.is_self)
    is_self_new = bool(new and new.user and new.user.is_self)

    channels = load_channels_cache()

    if is_self_new and new.status in ADMIN_STATUS:
        if not any(c["id"] == chat.id for c in channels):
            channels.append({"id": chat.id, "title": chat.title})
            save_channels_cache(channels)
            print(f"✅ Added channel to cache: {chat.title}")

    elif is_self_old and old.status in ADMIN_STATUS:
        if not is_self_new or new.status not in ADMIN_STATUS:
            channels = [c for c in channels if c["id"] != chat.id]
            save_channels_cache(channels)
            print(f"❌ Removed channel from cache: {chat.title}")


# ==================== Manual scan ====================
@Client.on_message(filters.command("scan_channels", ["!", "."]) & filters.me)
async def scan_channels(client: Client, message: Message):
    await message.edit("🔄 **Scanning channels...** this may take a few seconds.")

    channels = []
    async for dialog in client.get_dialogs():
        chat = dialog.chat
        if chat.type != enums.ChatType.CHANNEL:
            continue
        try:
            member = await client.get_chat_member(chat.id, "me")
            if member.status in ADMIN_STATUS:
                channels.append({"id": chat.id, "title": chat.title})
        except Exception:
            continue
        await asyncio.sleep(0.05)

    save_channels_cache(channels)
    await message.edit(f"✅ **{len(channels)}** channels cached.")


# ==================== Main command ====================
@Client.on_message(filters.command("groups", ["!", "."]) & filters.me)
async def groups_cmd(client: Client, message: Message):
    try:
        user = await resolve_target(client, message)
    except Exception as e:
        return await message.edit(f"❌ **Error:** `{e}`")

    if user is None:
        return await message.edit(
            "❌ **Usage:** `!groups <id | username>` or reply to a user."
        )

    await message.edit(f"🔍 **Scanning common chats for** `{user.id}`...")

    try:
        chats = await get_common_chats(client, user.id)

        with_admin = []
        without_admin = []

        for chat_id, title, is_channel in chats:
            icon = "📢" if is_channel else "👥"
            try:
                member = await client.get_chat_member(chat_id, "me")
                if member.status in ADMIN_STATUS:
                    with_admin.append((icon, title, chat_id))
                else:
                    without_admin.append((icon, title, chat_id))
            except Exception:
                without_admin.append(("❓", title, chat_id))

        total = len(with_admin) + len(without_admin)
        if total == 0:
            return await message.edit(
                f"👤 **{user.first_name}** shares no groups or channels with you."
            )

        text = (
            f"📊 **Summary for {user.first_name}**\n"
            f"<blockquote>"
            f"╭┊ 👥 Total: **{total}**\n"
            f"┊ 👑 You're admin: **{len(with_admin)}**\n"
            f"╰┊ 👤 No rights: **{len(without_admin)}**"
            f"</blockquote>\n"
        )

        if with_admin:
            text += "\n**👑 With admin rights:**\n<blockquote expandable>"
            for icon, title, cid in with_admin[:25]:
                text += f"{icon} {title} — `{cid}`\n"
            if len(with_admin) > 25:
                text += f"... and {len(with_admin) - 25} more\n"
            text += "</blockquote>\n"

        if without_admin:
            text += "\n**👤 Without admin rights:**\n<blockquote expandable>"
            for icon, title, cid in without_admin[:25]:
                text += f"{icon} {title} — `{cid}`\n"
            if len(without_admin) > 25:
                text += f"... and {len(without_admin) - 25} more\n"
            text += "</blockquote>\n"

        text += f"\n⚡️ `!kickall {user.id}` | `!banall {user.id}`"

        await message.edit(text)

    except Exception as e:
        await message.edit(f"❌ **Error:** `{e}`")


# ==================== Mass actions ====================
async def run_mass_action(client: Client, message: Message, mode: str):
    action = "Kick" if mode == "kick" else "Ban"

    try:
        user = await resolve_target(client, message)
    except Exception as e:
        return await message.edit(f"❌ **Error:** `{e}`")

    if user is None:
        return await message.edit(
            f"❌ **Usage:** `!{mode}all <id | username>` or reply to a user."
        )

    try:
        await message.edit(f"⏳ **Mass {action.lower()} started for {user.first_name}...**")

        chats = await get_common_chats(client, user.id)

        groups_done = 0
        channels_done = 0
        skipped = 0
        failed = 0

        for chat_id, _title, is_channel in chats:
            if not await i_can_restrict(client, chat_id):
                skipped += 1
                continue
            try:
                await client.ban_chat_member(chat_id, user.id)
                if mode == "kick":
                    await asyncio.sleep(0.3)
                    await client.unban_chat_member(chat_id, user.id)
                if is_channel:
                    channels_done += 1
                else:
                    groups_done += 1
            except Exception:
                failed += 1
            await asyncio.sleep(0.5)

        await message.edit(
            f"✅ **Mass {action.lower()} completed**\n"
            f"👤 User: **{user.first_name}** — `{user.id}`\n"
            f"<blockquote>"
            f"╭┊ 👥 Groups: **{groups_done}**\n"
            f"┊ 📢 Channels: **{channels_done}**\n"
            f"┊ ⏩ Skipped: **{skipped}**\n"
            f"╰┊ ⚠️ Failed: **{failed}**"
            f"</blockquote>"
        )

    except Exception as e:
        await message.edit(f"❌ **Error:** `{e}`")


@Client.on_message(filters.command("kickall", ["!", "."]) & filters.me)
async def kickall_handler(client, message):
    await run_mass_action(client, message, "kick")


@Client.on_message(filters.command("banall", ["!", "."]) & filters.me)
async def banall_handler(client, message):
    await run_mass_action(client, message, "ban")

