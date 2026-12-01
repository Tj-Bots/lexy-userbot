# lexy-userbot

Telegram userbot with download/upload, yt-dlp, quote stickers, code runner and more.
Commands start with `.` or `!`. Send `.help` for the full list.

## Setup

```bash
git clone https://github.com/Tj-Bots/lexy-userbot
cd lexy-userbot
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill it in
python main.py
```

Needs `ffmpeg` installed. On the first run it asks for your phone number and login code,
or put a session string in `TG_SESSION_STRING`.

## .env

| Variable | Needed | What |
|---|---|---|
| `TG_API_ID`, `TG_API_HASH` | yes | from https://my.telegram.org |
| `TG_SESSION_STRING` | no | skip the phone login |
| `HELPER_BOT_TOKEN`, `HELPER_BOT_USERNAME` | no | helper bot for the `.help` menu and `.py` |
| `HELPER_API_ID`, `HELPER_API_HASH` | no | default to the account values |
| `IMGBB_API_KEY` | no | image upload |
| `YT_COOKIES` | no | cookies file for yt-dlp (default `cookies.txt`) |

Create the helper bot with @BotFather and turn on inline mode (`/setinline`).

Downloads go to `downloads/` inside the project folder.
