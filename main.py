import asyncio
import os
import re
from aiohttp import web
from telethon import TelegramClient, events
from telethon.sessions import StringSession

BUTTON_KEYWORD = os.environ.get("BUTTON_KEYWORD", "كود هدية 🎁").strip()
DELAY_BETWEEN_CODES = float(os.environ.get("DELAY_BETWEEN_CODES", "2.0"))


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
queue = asyncio.Queue()


def extract_codes(text: str) -> list[str]:
    codes = []
    for line in (text or "").splitlines():
        cleaned = line.strip()
        if re.fullmatch(r"[A-Za-z0-9]{5,12}", cleaned):
            codes.append(cleaned)
    return codes


def find_button_coords(message, keyword: str):
    if not message or not message.buttons:
        return None
    for r_idx, row in enumerate(message.buttons):
        for c_idx, btn in enumerate(row):
            label = (getattr(btn, "text", "") or "").strip()
            if keyword in label:
                return (r_idx, c_idx)
    return None


async def wait_for_buttons_message(chat, timeout: float = 8.0):
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    async def on_msg(event):
        if event.chat_id == chat and event.message.buttons and not future.done():
            future.set_result(event.message)

    client.add_event_handler(on_msg, events.NewMessage(chats=chat))
    try:
        recent = await client.get_messages(chat, limit=3)
        for m in recent:
            if m and m.buttons and find_button_coords(m, BUTTON_KEYWORD):
                return m
        return await asyncio.wait_for(future, timeout=timeout)
    except asyncio.TimeoutError:
        return None
    finally:
        client.remove_event_handler(on_msg, events.NewMessage)


async def worker():
    target_entity = await client.get_entity(TARGET_CHAT)
    target_id = target_entity.id if hasattr(target_entity, "id") else TARGET_CHAT
    while True:
        code = await queue.get()
        try:
            await client.send_message(target_entity, "/start")
            btn_msg = await wait_for_buttons_message(target_id, timeout=8.0)
            if btn_msg:
                coords = find_button_coords(btn_msg, BUTTON_KEYWORD)
                if coords:
                    await btn_msg.click(coords[0], coords[1])
                    await asyncio.sleep(0.6)
            await client.send_message(target_entity, code)
        except Exception as exc:
            print(f"Error processing code {code}: {exc}")
        finally:
            queue.task_done()
            await asyncio.sleep(DELAY_BETWEEN_CODES)


@client.on(events.NewMessage(chats=SOURCE_CHAT))
async def handler(event):
    codes = extract_codes(event.raw_text or "")
    for code in codes:
        await queue.put(code)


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
    asyncio.create_task(worker())
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
