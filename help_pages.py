"""Help pages for the inline helper bot (HTML). page(key) -> (text, rows); rows are lists of (label, 'pg:<key>')."""

import os
BOT = "@" + os.environ.get("HELPER_BOT_USERNAME", "").lstrip("@")
OWNER_TAG = ""  # set by helper_bot at start from the userbot account username

# (key, label, premium icon id, style). Icons show only in messages the bot sends directly (not inline).
TOPICS = [
    ("files", "Files", "5305265301917549162", "primary"),
    ("ytdl", "Download", "5370791251425642865", "primary"), ("info", "Info", "5282843764451195532", "primary"),
    ("tools", "Tools", "5224607267797606837", "primary"), ("chat", "Chat", "5443038326535759644", "primary"),
    ("groups", "Groups", "5251203410396458957", "primary"), ("run", "Code", "5341715473882955310", "primary"),
]


def c(s):
    return f"<code>{s}</code>"


# Premium (custom) emoji used by the old .help: plain emoji at a heading start -> <tg-emoji>
PREMIUM = {"🤖 <b>": ("5443038326535759644", "💬"), "📎 <b>": ("5305265301917549162", "📎"),
           "🖥 <b>": ("5282843764451195532", "🖥"), "🧰 <b>": ("5224607267797606837", "☄️"),
           "🛡 <b>": ("5251203410396458957", "🛡"), "💜 <b>": ("6026236216079290036", "💜"),
           "⬇️ <b>": ("5370791251425642865", "⬇️"), "💬 <b>": ("5443038326535759644", "💬"),
           "⚙️ <b>": ("5341715473882955310", "⚙️")}


def prem(text):
    for plain, (cid, fb) in PREMIUM.items():
        text = text.replace(plain, f"<tg-emoji emoji-id='{cid}'>{fb}</tg-emoji> <b>")
    return text


TEXT = {
    "main": ("💜 <b>Userbot</b>\n"
             "Prefix " + c(".") + " or " + c("!") + "  ·  " + c(".help") + " opens this menu\n\n"
             "<blockquote>"
             "📎 <b>Files</b> — download, upload, list, save\n"
             "⬇️ <b>Download</b> — " + c(".yl") + " video/audio, " + c(".ul") + " tags\n"
             "🖥 <b>Info</b> — ping, ids, whois, IP, weather\n"
             "🧰 <b>Tools</b> — translate, speech, QR, quote, calc\n"
             "💬 <b>Chat</b> — notes, AFK, remind, schedule, purge\n"
             "🛡 <b>Groups</b> — admin and moderation\n"
             "⚙️ <b>Code</b> — run Python / shell"
             "</blockquote>\n\n"
             "👇 <b>Pick a topic</b>"),
    "files": ("📎 <b>Files</b>\n<blockquote>"
              "• " + c(".dl [name]") + " — reply to media: download to " + c("downloads/") + " with progress\n"
              "• " + c(".files") + " — numbered list of downloads\n"
              "• " + c(".files rm &lt;n|name&gt;") + " — delete one or more (" + c(".files rm 1 3") + ")\n"
              "• " + c(".files clean -y") + " — delete everything\n"
              "• " + c(".cancel") + " (" + c(".stop") + ") — reply to a running transfer to stop it; no reply stops all in the chat\n"
              "• " + c(".rename &lt;name&gt; [-f|-v|-a] [-t link]") + " (" + c(".rn") + ") — reply to a file: rename and upload again (video with first-frame thumbnail, " + c("-f") + " as file)\n"
              "• " + c(".save [N]") + " (" + c(".sv") + ") — copy the replied message(s) to Saved Messages\n"
              "• " + c(".mediainfo") + " (" + c(".mi") + ") — technical info of the replied media\n"
              "• " + c(".telegraph") + " — reply to an image: upload to Telegraph\n"
              "• " + c(".paste") + " — upload text to a paste service</blockquote>"),
    "ytdl": ("⬇️ <b>Download and upload</b>\n"
             "<b>Download</b>  " + c(".yl &lt;url&gt;") + " (" + c(".ytdl") + ", " + c(".yt") + ")\n<blockquote>"
             "• sent to the chat, then deleted from the server\n"
             "• " + c("-a") + " audio (mp3)  ·  " + c("-k") + " keep the file  ·  " + c("-d") + " download only (keeps it)\n"
             "• tags can go anywhere, in any order or case (" + c("-A") + ", " + c("-ak") + ", " + c("--audio") + ")\n"
             "• image posts (Instagram, TikTok photos, Pinterest, Reddit...) are sent as a photo or an album; " + c("-f") + " sends them as files\n"
             "• reply to a link works too; no args shows help</blockquote>\n"
             "<b>Upload</b>  " + c(".ul [tags] &lt;n|name&gt;") + " (" + c(".upload") + ")\n<blockquote>"
             "• " + c("-f") + " file  ·  " + c("-v") + " video  ·  " + c("-a") + " audio  ·  " + c("-p") + " photo (no tag = by extension)\n"
             "• " + c('-n "name"') + " — send under another name\n"
             "• " + c("-t &lt;link&gt;") + " — thumbnail from a t.me message, an image URL or a page URL\n"
             "• example: " + c('.ul -v -n "My Movie" -t https://t.me/ch/123 1') + "</blockquote>"),
    "info": ("🖥 <b>Info</b>\n<blockquote>"
             "• " + c(".ping") + " — latency\n"
             "• " + c(".alive") + " (" + c(".uptime") + ") — status and uptime\n"
             "• " + c(".sysinfo") + " (" + c(".stats") + ") — server load, memory, disk\n"
             "• " + c(".id") + " — ids of the chat, you and the replied user\n"
             "• " + c(".json") + " — raw JSON of the replied message\n"
             "• " + c(".whois [user]") + " (" + c(".info") + ") — user details\n"
             "• " + c(".ip [ip]") + " — IP lookup\n"
             "• " + c(".weather &lt;city&gt;") + " (" + c(".w") + ") — weather</blockquote>"),
    "tools": ("🧰 <b>Tools</b>\n<blockquote>"
              "• " + c(".tr [lang] &lt;text&gt;") + " (" + c(".translate") + ") — translate (default he/en)\n"
              "• " + c(".tts &lt;text&gt;") + " (" + c(".say") + ") — text to speech\n"
              "• " + c(".q [N]") + " (" + c(".quote") + ") — quote sticker of the replied message(s), up to 5\n"
              "• " + c(".qr &lt;text&gt;") + " — make a QR; reply to a QR image to read it\n"
              "• " + c(".calc &lt;expr&gt;") + " — calculator\n"
              "• " + c(".short &lt;url&gt;") + " — shorten a link\n"
              "• " + c(".b64 &lt;text&gt;") + " — Base64 encode/decode\n"
              "• " + c(".reverse") + " · " + c(".upper") + " · " + c(".lower") + " — text transforms\n"
              "• " + c(".search &lt;query&gt;") + " — torrent search</blockquote>"),
    "chat": ("💬 <b>Chat</b>\n<blockquote>"
             "• " + c(".note save|get|del|list") + " (" + c(".notes") + ") — personal notes\n"
             "• " + c(".afk [reason]") + " / " + c(".back") + " — away message for private chats\n"
             "• " + c(".remind &lt;when&gt; &lt;text&gt;") + " (" + c(".remindme") + ") — reminder\n"
             "• " + c(".schedule &lt;when&gt; &lt;text&gt;") + " (" + c(".sch") + ") — send later\n"
             "• " + c(".sd &lt;sec&gt; &lt;text&gt;") + " — self-destructing message\n"
             "• " + c(".purge [N]") + " — delete your last N messages\n"
             "• " + c(".del") + " — delete the replied message</blockquote>"),
    "groups": ("🛡 <b>Groups</b>\n<blockquote>"
               "• " + c(".pin") + " / " + c(".unpin") + " — pin or unpin the replied message\n"
               "• " + c(".kick") + " · " + c(".ban") + " / " + c(".unban") + " · " + c(".mute") + " / " + c(".unmute") + "\n"
               "• " + c(".promote") + " / " + c(".demote") + " — admin rights\n"
               "• " + c(".tagall") + " — mention everyone\n"
               "• " + c(".admins") + " / " + c(".members") + " — lists\n"
               "• " + c(".link [-r] [-t h] [-l n] [-s]") + " (" + c(".invite") + ") — invite link\n"
               "• " + c(".groups") + " · " + c(".kickall") + " · " + c(".banall") + " · " + c(".scan_channels") + "</blockquote>"),
    "run": ("⚙️ <b>Code</b>\n<blockquote>"
            "• " + c(".py &lt;code&gt;") + " (" + c(".python") + ") — run Python (reply to code works)\n"
            "• " + c(".sh &lt;cmd&gt;") + " (" + c(".shell") + ", " + c(".term") + ") — run a shell command</blockquote>"),
}


def page(key):
    """(text, rows). Main lists the topics 2 per row; topic pages have a Back button."""
    if key == "main" or key not in TEXT:
        rows = [[(l, "pg:" + k, icon, style) for k, l, icon, style in TOPICS[i:i + 2]] for i in range(0, len(TOPICS), 2)]
        rows.append([("✖️ Close", "x", None, "danger")])
        foot = f"\n\n🤖 {BOT}" + (f"  ·  👤 {OWNER_TAG}" if OWNER_TAG else "")
        return prem(TEXT["main"] + foot), rows
    return prem(TEXT[key]), [[("◀️ Back", "pg:main", None, "danger")]]
