"""Telegram userbot: commands in userbot/ (prefix . or !), plus an optional helper bot for the .help menu."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pyrogram import Client, filters, idle

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")


def need(name):
    val = os.environ.get(name)
    if not val:
        print(f"[FATAL] missing {name} in .env (see .env.example)")
        sys.exit(1)
    return val


app = Client(
    "userbot",
    api_id=int(need("TG_API_ID")),
    api_hash=need("TG_API_HASH"),
    session_string=os.environ.get("TG_SESSION_STRING") or None,
    workdir=str(ROOT),
    sleep_threshold=60,
    max_concurrent_transmissions=4,
    plugins=dict(root="userbot"),
)

HELPER = bool(os.environ.get("HELPER_BOT_TOKEN") and os.environ.get("HELPER_BOT_USERNAME"))

TEXT_HELP = (
    "**Userbot commands** (prefix `.` or `!`)\n\n"
    "**Files:** `.dl` `.ul` `.rename` `.files` `.cancel` `.save` `.mediainfo` `.telegraph` `.paste`\n"
    "**Download:** `.yl <url>` (`-a` audio, `-k` keep, `-d` download only, `-f` images as files)\n"
    "**Info:** `.ping` `.alive` `.sysinfo` `.id` `.json` `.whois` `.ip` `.weather`\n"
    "**Tools:** `.tr` `.tts` `.q` `.qr` `.calc` `.short` `.b64` `.reverse` `.upper` `.lower` `.search`\n"
    "**Chat:** `.note` `.afk` `.remind` `.schedule` `.sd` `.purge` `.del`\n"
    "**Groups:** `.pin` `.unpin` `.kick` `.ban` `.mute` `.promote` `.tagall` `.admins` `.link`\n"
    "**Code:** `.py` `.sh`\n\n"
    "Set `HELPER_BOT_TOKEN` and `HELPER_BOT_USERNAME` in `.env` for the interactive menu."
)


@app.on_message(filters.regex(r"^[!.]help(?:\s+(?:inline|direct))?$") & filters.me)
async def help_handler(client, message):
    if HELPER:
        try:
            import helper_bot
            direct = "direct" in (message.text or "") or helper_bot.in_bot_chat(message)
            if direct:
                if await helper_bot.send_help_direct(client, message):
                    return
            elif await helper_bot.send_help(client, message):
                return
        except Exception as e:  # fall back to the plain text help
            print(f"[helper] help failed: {type(e).__name__}: {e}")
    await message.edit(TEXT_HELP)


async def main():
    await app.start()
    if HELPER:
        try:
            import helper_bot
            await helper_bot.start(app)
        except Exception as e:  # the userbot keeps working without the helper bot
            print(f"[helper] failed to start: {type(e).__name__}: {e}")
    me = await app.get_me()
    print(f"[ok] userbot running as {me.first_name} (@{me.username})")
    try:
        await idle()
    finally:
        if HELPER:
            try:
                import helper_bot
                await helper_bot.stop()
            except Exception:
                pass
        await app.stop()


if __name__ == "__main__":
    from pyrogram.utils import loops
    loops.run(main())
