"""Run ONCE on your own computer to create a Telethon session string.
    pip install telethon
    python gen_session.py
(optional: PROXY_URL=socks5://user:pass@host:port python gen_session.py)
You need api_id / api_hash from https://my.telegram.org -> API development tools.
"""
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

from proxy_util import build_proxy  # set PROXY_URL env var to log in through the SAME proxy

api_id = int(input("api_id: ").strip())
api_hash = input("api_hash: ").strip()

with TelegramClient(StringSession(), api_id, api_hash, proxy=build_proxy()) as client:
    print("\nYour session string (keep it SECRET, it is full access to your account):\n")
    print(client.session.save())
