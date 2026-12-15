# OmniBotCRM → OmniFactory Bot Fleet

OmniBotCRM is the only registry of real bot instances and their swarms. The portal
reads it; ordinary Builder projects and Railway deployment observations are not proof
that Telegram is reachable. No payment, customer, token or config content is shared.

1. Run OmniBotCRM on HTTPS with its own database and a random session secret.
   Run `python -m alembic upgrade head` against that database as a separate release step.
2. In OmniBotCRM register a bot, its immutable numeric Telegram bot ID, and optionally
   group it in a swarm. Use its existing ingress credential or set a fresh per-bot
   credential of at least 24 characters. Do not reuse a Telegram bot token.
3. A running bot sends the signed event `bot.fleet_heartbeat` to `POST /api/v1/events`.
   It includes only its current ID and username from Telegram and a UUID event ID.
   The registry rejects a different ID and deduplicates identical events.
4. Derive the portal-only key as the hexadecimal
   `HMAC-SHA256(ingest_secret, "omnifactory/fleet-read/v1:<bot_key>")`.
   Pass only that derived key to OmniFactory. It cannot authenticate writes or other
   read APIs. Signed GET uses `timestamp + ".GET." + exact_path`, with existing
   `X-Bot-Key`, `X-Timestamp`, `X-Signature` headers.
5. Portal calls `GET /api/v1/bots/{bot_key}/fleet-status`. Legacy heartbeat events do
   not count as verified observations. Rotating the ingress secret changes the derived
   key; rotating the Telegram identity requires a matching new runtime observation.
