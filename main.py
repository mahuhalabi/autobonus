import asyncio
import os
import re
from aiohttp import web
from telethon import TelegramClient, events
from telethon.sessions import StringSession


def parse_chat_id(value: str):
    value = value.strip()
    if value.lstrip("-").isdigit():
        return int(value)
    return value


API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION_STRING = os.environ["SESSION_STRING"].strip()
SOURCE_CHAT = parse_chat_id(os.environ["SOURCE_CHAT"])
TARGET_CHAT = parse_chat_id(os.environ["TARGET_CHAT"])

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)


@client.on(events.NewMessage(chats=SOURCE_CHAT))
async def handler(event):
    text = event.raw_text or ""
    match = re.search(r"\b[A-Za-z0-9]{4,8}\b", text)
    if match:
        await client.send_message(TARGET_CHAT, match.group(0))


async def health(request):
    return web.Response(text="OK")


async def start_web():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    await start_web()
    await client.start()
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
