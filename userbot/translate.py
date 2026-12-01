"""Translate: .tr [lang] text  |  reply + .tr [lang]. Default: Hebrew <-> English."""
from deep_translator import GoogleTranslator
from pyrogram import Client

from ubcommon import cmd


@Client.on_message(cmd("tr", "translate"))
async def translate_cmd(client, message):
    args = message.command[1:]
    lang = None
    if args and len(args[0]) in (2, 5) and args[0].replace("-", "").isalpha() and args[0].islower():
        lang, args = args[0], args[1:]
    text = " ".join(args).strip()
    if not text and message.reply_to_message:
        text = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not text:
        return await message.edit("**Usage :-** `.tr text`, `.tr fr text`, or reply with `.tr`")
    if not lang:
        has_he = any("\u0590" <= c <= "\u05EA" for c in text)
        lang = "en" if has_he else "iw"
    try:
        out = GoogleTranslator(source="auto", target=lang).translate(text)
        await message.edit(f"**☞ Translation ({lang})**\n\n{out}")
    except Exception as e:
        await message.edit(f"**❌ Translation failed :-** `{type(e).__name__}`")
