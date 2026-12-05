# Telegram forwarder (GitHub Actions)

Forwards new messages from several chats/channels to one target chat (keeps the "Forwarded from" tag),
all sources merged and sorted by time.

1. Get api_id/api_hash (https://my.telegram.org) and run `python gen_session.py` locally
   (optionally with `PROXY_URL=socks5://user:pass@host:1080`) to get a session string.
2. Put this in a PRIVATE repo and add Actions secrets:
   TG_API_ID, TG_API_HASH, TG_SESSION, SOURCE_CHATS (comma/newline separated), TARGET_CHAT,
   and optionally PROXY_URL.
3. Run the "Forward Telegram messages" workflow once manually. First run only sets a baseline.

Proxy: PROXY_URL is tried first; if it fails the script connects directly unless
PROXY_FALLBACK_DIRECT is "false" (in forward.yml).
