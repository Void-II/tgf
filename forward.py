import asyncio
import contextlib
import json
import os
import sys
from pathlib import Path

from telethon import TelegramClient, utils
from telethon.errors import FloodWaitError
from telethon.sessions import StringSession
from telethon.tl.types import MessageService

from proxy_util import build_proxy

API_ID = int(os.environ["TG_API_ID"])
API_HASH = os.environ["TG_API_HASH"]
SESSION = os.environ["TG_SESSION"]
SOURCES = [s.strip() for s in os.environ["SOURCE_CHATS"].replace("\n", ",").split(",") if s.strip()]
TARGET = os.environ["TARGET_CHAT"].strip()
MAX_PER_CHAT = int(os.environ.get("MAX_PER_CHAT", "300"))  # per chat, per run
STATE_FILE = Path(os.environ.get("STATE_FILE", "state/state.json"))
BATCH = 100  # Telegram limit for ids per forward call
# If the proxy is unreachable, connect directly (exposes the runner's datacenter IP).
# Set PROXY_FALLBACK_DIRECT=false to fail instead.
FALLBACK_DIRECT = os.environ.get("PROXY_FALLBACK_DIRECT", "true").strip().lower() != "false"


def parse(ref: str):
    """'-1001234567890' -> int, '@name' / 'name' / t.me link -> str."""
    try:
        return int(ref)
    except ValueError:
        return ref


@contextlib.asynccontextmanager
async def open_client():
    """Connect through PROXY_URL first; on failure fall back to a direct connection."""
    proxy = build_proxy()
    attempts = []
    if proxy:
        attempts.append(("proxy", proxy))
    if proxy is None or FALLBACK_DIRECT:
        attempts.append(("direct", None))

    client = None
    for name, px in attempts:
        c = TelegramClient(
            StringSession(SESSION), API_ID, API_HASH,
            proxy=px, connection_retries=2, retry_delay=2, timeout=15,
        )
        try:
            await c.connect()
            authorized = await c.is_user_authorized()
        except Exception as e:  # proxy down, auth failed, timeout, ...
            print(f"!! {name} connection failed: {e!r}")
            with contextlib.suppress(Exception):
                await c.disconnect()
            continue
        if not authorized:
            await c.disconnect()
            raise RuntimeError("TG_SESSION is not authorized (invalid or revoked session string)")
        print(f"Connected via {name}")
        client = c
        break

    if client is None:
        raise RuntimeError("Could not connect to Telegram (all connection modes failed)")
    try:
        yield client
    finally:
        await client.disconnect()


async def forward_with_retry(client, target, ids, src):
    for attempt in range(3):
        try:
            # forward_messages keeps the "Forwarded from" header (no copy/re-send)
            await client.forward_messages(target, ids, from_peer=src)
            return True
        except FloodWaitError as e:
            print(f"FloodWait {e.seconds}s, sleeping...")
            await asyncio.sleep(e.seconds + 1)
        except Exception as e:  # protected chat, deleted msgs, no rights, ...
            print(f"!! forward failed for ids {ids[0]}..{ids[-1]}: {e!r}")
            return False
    return False


async def main():
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    new_state = dict(state)

    async with open_client() as client:
        await client.get_dialogs()  # fills entity cache so numeric ids resolve
        target = await client.get_entity(parse(TARGET))

        pending = []  # (date, id, key, entity)
        for ref in SOURCES:
            try:
                entity = await client.get_entity(parse(ref))
            except Exception as e:
                print(f"!! cannot resolve source {ref!r}: {e!r}")
                continue
            key = str(utils.get_peer_id(entity))
            last = state.get(key)

            if last is None:  # first run for this chat: just set a baseline
                latest = await client.get_messages(entity, limit=1)
                new_state[key] = latest[0].id if latest else 0
                print(f"[{ref}] baseline set at {new_state[key]}")
                continue

            max_id = last
            count = 0
            async for m in client.iter_messages(entity, min_id=last, reverse=True, limit=MAX_PER_CHAT):
                max_id = max(max_id, m.id)
                if isinstance(m, MessageService) or m.action:
                    continue  # joins, pins, etc.
                pending.append((m.date, m.id, key, entity))
                count += 1
            new_state[key] = max_id
            print(f"[{ref}] {count} new messages")

        # all chats merged, oldest first
        pending.sort(key=lambda x: (x[0], x[1]))

        # group consecutive messages of the same chat to keep order AND save API calls
        i = 0
        while i < len(pending):
            key, entity = pending[i][2], pending[i][3]
            ids = [pending[i][1]]
            j = i + 1
            while j < len(pending) and pending[j][2] == key and len(ids) < BATCH:
                ids.append(pending[j][1])
                j += 1
            await forward_with_retry(client, target, ids, entity)
            await asyncio.sleep(1)  # be gentle
            i = j

        print(f"Done, forwarded {len(pending)} messages.")

    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(new_state, indent=2))


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
