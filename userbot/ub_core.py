"""Core commands: ping, alive, sysinfo, id, json, whois, calc, sd."""
import ast
import asyncio
import json
import operator
import os
import shutil
import time

from pyrogram import Client

from ubcommon import START_TIME, cmd, human_size, human_time, owner_tag, safe_edit


@Client.on_message(cmd("ping"))
async def ping_cmd(client, message):
    t0 = time.perf_counter()
    msg = await message.edit("**☞ Pinging...**")
    ms = (time.perf_counter() - t0) * 1000
    tag = await owner_tag(client)
    await safe_edit(msg, f"**☞ Pong**\n➥ `{ms:.2f}`ms\n➥ **Bot of {tag}**")


@Client.on_message(cmd("alive", "uptime"))
async def alive_cmd(client, message):
    t0 = time.perf_counter()
    me = await client.get_me()
    ms = (time.perf_counter() - t0) * 1000
    await message.edit(
        f"**☞ Userbot is alive**\n"
        f"➥ **Uptime :-** `{human_time(time.time() - START_TIME)}`\n"
        f"➥ **Latency :-** `{ms:.2f}`ms\n"
        f"➥ **Owner :-** {me.mention}")


def _meminfo():
    d = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            d[k] = int(v.split()[0]) * 1024
    return d


@Client.on_message(cmd("sysinfo", "stats"))
async def sysinfo_cmd(client, message):
    m = _meminfo()
    used = m["MemTotal"] - m["MemAvailable"]
    du = shutil.disk_usage("/")
    l1, l5, l15 = os.getloadavg()
    with open("/proc/uptime") as f:
        up = float(f.read().split()[0])
    await message.edit(
        "**☞ System info**\n"
        f"➥ **CPU load :-** `{l1:.2f} / {l5:.2f} / {l15:.2f}` ({os.cpu_count()} cores)\n"
        f"➥ **RAM :-** `{human_size(used)} / {human_size(m['MemTotal'])}`\n"
        f"➥ **Disk :-** `{human_size(du.used)} / {human_size(du.total)}`\n"
        f"➥ **Server uptime :-** `{human_time(up)}`")


@Client.on_message(cmd("id"))
async def id_cmd(client, message):
    lines = ["**☞ IDs**", f"➥ **Chat :-** `{message.chat.id}`"]
    if message.from_user:
        lines.append(f"➥ **You :-** `{message.from_user.id}`")
    r = message.reply_to_message
    if r:
        lines.append(f"➥ **Replied message :-** `{r.id}`")
        if r.from_user:
            lines.append(f"➥ **Replied user :-** `{r.from_user.id}`")
        if r.forward_origin is not None:
            lines.append(f"➥ **Forward origin :-** `{type(r.forward_origin).__name__}`")
    await message.edit("\n".join(lines))


@Client.on_message(cmd("json"))
async def json_cmd(client, message):
    target = message.reply_to_message or message
    raw = json.dumps(json.loads(str(target)), indent=2, ensure_ascii=False)
    if len(raw) > 4000:
        raw = raw[:4000] + "\n..."
    await message.edit(f"**☞ Message JSON**\n<pre>{raw}</pre>")


@Client.on_message(cmd("whois", "info"))
async def whois_cmd(client, message):
    arg = message.command[1] if len(message.command) > 1 else None
    try:
        if message.reply_to_message and message.reply_to_message.from_user and not arg:
            u = message.reply_to_message.from_user
        else:
            u = await client.get_users(int(arg) if arg and arg.lstrip("-").isdigit() else (arg or "me"))
    except Exception as e:
        return await message.edit(f"**❌ Error :-** `{e}`")
    name = " ".join(filter(None, [u.first_name, u.last_name]))
    await message.edit(
        "**☞ User info**\n"
        f"➥ **Name :-** {name}\n"
        f"➥ **ID :-** `{u.id}`\n"
        f"➥ **Username :-** {('@' + u.username) if u.username else '-'}\n"
        f"➥ **Bot :-** `{bool(u.is_bot)}`  **Premium :-** `{bool(getattr(u, 'is_premium', False))}`\n"
        f"➥ **Profile :-** {u.mention}")


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        if isinstance(n.op, ast.Pow) and abs(_eval(n.right)) > 100:
            raise ValueError("exponent too large")
        return _OPS[type(n.op)](_eval(n.left), _eval(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_eval(n.operand))
    raise ValueError("unsupported expression")


@Client.on_message(cmd("calc"))
async def calc_cmd(client, message):
    expr = message.text.split(None, 1)[1] if len(message.command) > 1 else ""
    if not expr:
        return await message.edit("**Usage :-** `.calc 2*(3+4)`")
    try:
        res = _eval(ast.parse(expr.replace("^", "**"), mode="eval").body)
        await message.edit(f"**☞ Calc**\n➥ `{expr}`\n➥ **=** `{res}`")
    except Exception as e:
        await message.edit(f"**❌ Error :-** `{e}`")


@Client.on_message(cmd("sd"))
async def selfdestruct_cmd(client, message):
    parts = message.text.split(None, 2)
    if len(parts) < 3 or not parts[1].isdigit():
        return await message.edit("**Usage :-** `.sd 10 text` (deletes after 10 seconds)")
    sec = min(int(parts[1]), 3600)
    msg = await message.edit(parts[2])
    await asyncio.sleep(sec)
    try:
        await msg.delete()
    except Exception:
        pass
