"""Group management: pin, unpin, kick, del, tagall (prefix ! or .)."""
import asyncio

from pyrogram import Client, enums

from ubcommon import cmd


async def is_admin(client, chat_id):
    try:
        member = await client.get_chat_member(chat_id, "me")
        return member.status in (enums.ChatMemberStatus.OWNER, enums.ChatMemberStatus.ADMINISTRATOR)
    except Exception:
        return False


async def get_target_user(client, message):
    if message.reply_to_message:
        return message.reply_to_message.from_user
    if len(message.command) > 1:
        arg = message.command[1]
        try:
            return await client.get_users(int(arg) if arg.lstrip("-").isdigit() else arg)
        except Exception:
            return None
    return None


@Client.on_message(cmd("pin"))
async def pin_cmd(client, message):
    if not message.reply_to_message:
        return await message.edit("**Usage :-** reply to a message with `.pin`")
    if not await is_admin(client, message.chat.id):
        return await message.edit("**❌ You are not an admin here.**")
    try:
        await message.reply_to_message.pin(disable_notification=True)
        await message.delete()
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("unpin"))
async def unpin_cmd(client, message):
    if not message.reply_to_message:
        return await message.edit("**Usage :-** reply to a pinned message with `.unpin`")
    if not await is_admin(client, message.chat.id):
        return await message.edit("**❌ You are not an admin here.**")
    try:
        await message.reply_to_message.unpin()
        await message.delete()
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("kick"))
async def kick_cmd(client, message):
    if not await is_admin(client, message.chat.id):
        return await message.edit("**❌ You are not an admin here.**")
    user = await get_target_user(client, message)
    if not user:
        return await message.edit("**Usage :-** reply to a user, or `.kick @user`")
    try:
        await client.ban_chat_member(message.chat.id, user.id)
        await client.unban_chat_member(message.chat.id, user.id)
        await message.edit(f"**👋 {user.mention} was removed from the group.**")
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("del", "purge1"))
async def del_cmd(client, message):
    if not message.reply_to_message:
        return await message.edit("**Usage :-** reply to a message with `.del`")
    try:
        await message.reply_to_message.delete()
        await message.delete()
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("tagall"))
async def tagall_cmd(client, message):
    if not await is_admin(client, message.chat.id):
        return await message.edit("**❌ You are not an admin here.**")
    await message.edit("**☞ Tagging everyone...**")
    mentions, count = "", 0
    async for member in client.get_chat_members(message.chat.id):
        if member.user.is_bot or member.user.is_deleted:
            continue
        mentions += f"{member.user.mention} "
        count += 1
        if count == 5:
            try:
                await client.send_message(message.chat.id, mentions)
                await asyncio.sleep(1)
            except Exception:
                pass
            mentions, count = "", 0
    if mentions:
        await client.send_message(message.chat.id, mentions)
    await message.delete()
