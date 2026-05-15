# Playwright Server Setup

A self-hosted browser automation service running on your Mac, accessible from any device via Tailscale.

## Architecture

- **Mac (host)**: Runs Playwright Server in Docker
- **PC / Other devices**: Connect via Tailscale and control browsers remotely
- **No cloud dependency**: Everything runs on your infrastructure

## Prerequisites

1. **Docker Desktop** installed on your Mac
2. **Tailscale** installed and running on your Mac
3. **Python 3.8+** on devices that will run automation scripts
4. `pip install playwright`

## Setup: Mac (Server)

### 1. Start Playwright Server

From this directory:

```bash
docker-compose up -d
```

The server will start and be accessible at `localhost:3000` on your Mac.

### 2. Get Your Mac's Tailscale IP

```bash
tailscale ip -4
```

This gives you an IP like `100.x.x.x` — this is what other devices use to connect.

### 3. Verify It's Running

```bash
curl http://localhost:3000
```

Should return a response (not an error).

---

## Setup: PC / Other Devices

### 1. Install Dependencies

```bash
pip install playwright
```

### 2. Update Connection URL

In `example.py` (and any scripts you create), change:

```python
SERVER_URL = "ws://100.x.x.x:3000"  # Your Mac's Tailscale IP from above
```

### 3. Run Automation

```bash
python example.py
```

---

## Quick Reference

### Start/Stop Server (on Mac)

```bash
# Start
docker-compose up -d

# Stop
docker-compose down

# View logs
docker-compose logs -f playwright
```

### Find Your Mac's Tailscale IP

```bash
tailscale ip -4
```

### Test Connection from Another Device

```bash
curl ws://100.x.x.x:3000
```

---

## Using with Claude Code

You can integrate this with Claude Code scripts:

```python
import asyncio
from client import PlaywrightClient

async def main():
    client = PlaywrightClient("ws://100.x.x.x:3000")
    await client.connect()
    # Your automation here
    await client.disconnect()

asyncio.run(main())
```

---

## Troubleshooting

### Can't connect from another device?

1. Check Tailscale is running on both Mac and other device
2. Verify the Tailscale IP is correct: `tailscale ip -4`
3. Check server is running: `docker-compose ps`

### Server crashes on startup?

```bash
docker-compose logs playwright
```

### Port 3000 already in use?

Edit `docker-compose.yml`, change `3000:3000` to `3001:3000`, then reconnect with `localhost:3001`.

---

## Files

- `docker-compose.yml` — Docker configuration
- `client.py` — Python client library for connecting to the server
- `example.py` — Example automation scripts
- `README.md` — This file

---

## Next Steps

1. Start the server: `docker-compose up -d`
2. Get your Tailscale IP: `tailscale ip -4`
3. Update `example.py` with your IP
4. Run from your PC: `python example.py`

Questions? Check the Playwright docs: https://playwright.dev/python/
