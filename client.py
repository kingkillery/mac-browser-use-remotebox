"""
Playwright Server WebSocket Client
Connect to the remote Playwright Server via WebSocket.
"""

import asyncio
import json
import base64
import websockets


class PlaywrightClient:
    def __init__(self, server_url: str):
        """
        Initialize client for remote Playwright Server.

        Args:
            server_url: WebSocket URL to the server (e.g., "ws://100.76.176.119:3001")
        """
        self.server_url = server_url
        self.websocket = None
        self.session_id = "client_" + str(id(self))

    async def connect(self):
        """Connect to the remote Playwright Server."""
        self.websocket = await websockets.connect(self.server_url)
        await self.send_action("init", {"session_id": self.session_id})
        print(f"✓ Connected to Playwright Server at {self.server_url}")

    async def send_action(self, action: str, data: dict = None):
        """Send an action to the server and wait for response."""
        if data is None:
            data = {}

        message = {"action": action, **data}
        await self.websocket.send(json.dumps(message))

        response = await self.websocket.recv()
        return json.loads(response)

    async def navigate(self, url: str):
        """Navigate to a URL."""
        result = await self.send_action("navigate", {"url": url})
        print(f"✓ Navigated to {url}")
        return result

    async def fill(self, selector: str, text: str):
        """Fill a form field."""
        result = await self.send_action("fill", {"selector": selector, "text": text})
        print(f"✓ Filled {selector}")
        return result

    async def click(self, selector: str):
        """Click an element."""
        result = await self.send_action("click", {"selector": selector})
        print(f"✓ Clicked {selector}")
        return result

    async def get_text(self, selector: str) -> str:
        """Get text content of an element."""
        result = await self.send_action("get_text", {"selector": selector})
        return result.get("text")

    async def screenshot(self, path: str = None):
        """Take a screenshot and optionally save to file."""
        result = await self.send_action("screenshot")

        if "data" in result:
            screenshot_bytes = base64.b64decode(result["data"])
            if path:
                with open(path, "wb") as f:
                    f.write(screenshot_bytes)
                print(f"✓ Screenshot saved to {path}")
            return screenshot_bytes
        return None

    async def disconnect(self):
        """Close connection."""
        if self.websocket:
            await self.send_action("close")
            await self.websocket.close()
            print("✓ Disconnected from Playwright Server")


async def main():
    """Example usage."""
    client = PlaywrightClient("ws://localhost:3001")
    await client.connect()
    await client.navigate("https://example.com")
    text = await client.get_text("h1")
    print(f"Page heading: {text}")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
