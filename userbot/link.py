"""Invite link: .link [-r] [-t hours] [-l limit] [-s]"""
from datetime import datetime, timedelta

import aiohttp
from pyrogram import Client

from ubcommon import cmd

HELP = """**☞ .link — create an invite link**
➥ `-r` require admin approval
➥ `-t <hours>` expire after N hours
➥ `-l <n>` limit number of users
➥ `-s` shorten the link
**Examples :-** `.link`, `.link -r -s`, `.link -t 2 -l 5`"""


@Client.on_message(cmd("link", "invite"))
async def invite_cmd(client, message):
    args = message.command[1:]
    if "-h" in args or "--help" in args:
        return await message.edit(HELP)
    hours = limit = None
    req = short = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-r":
            req = True
        elif a == "-s":
            short = True
        elif a in ("-t", "-l") and i + 1 < len(args) and args[i + 1].isdigit():
            if a == "-t":
                hours = int(args[i + 1])
            else:
                limit = int(args[i + 1])
            i += 1
        i += 1
    exp = datetime.now() + timedelta(hours=hours) if hours else None
    try:
        link = await client.create_chat_invite_link(message.chat.id, member_limit=limit, expire_date=exp,
                                                    creates_join_request=req)
        url = link.invite_link
        if short:
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get("https://tinyurl.com/api-create.php?url=" + url) as r:
                        if r.status == 200:
                            url = (await r.text()).strip()
            except Exception:
                pass
        info = []
        if hours:
            info.append(f"➥ **Expires :-** `{hours}h`")
        if limit:
            info.append(f"➥ **Limit :-** `{limit}` users")
        if req:
            info.append("➥ **Needs admin approval**")
        await message.edit("**☞ Invite link**\n<blockquote>" + url + "</blockquote>" + ("\n" + "\n".join(info) if info else ""))
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`\nMake sure you are an admin in this chat.")
