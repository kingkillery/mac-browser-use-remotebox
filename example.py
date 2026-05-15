"""
Example: Automate a website using the Playwright Server Client
"""

import asyncio
from client import PlaywrightClient

# Your Mac's Tailscale IP
MAC_TAILSCALE_IP = "100.76.176.119"
SERVER_URL = f"ws://{MAC_TAILSCALE_IP}:3001"


async def search_example():
    """Example: Navigate to a search engine and search."""
    client = PlaywrightClient(SERVER_URL)
    await client.connect()

    try:
        # Navigate to Google
        await client.navigate("https://www.google.com")
        print("✓ Navigated to Google")

        # Fill search box
        await client.fill('input[name="q"]', "playwright automation")
        print("✓ Entered search query")

        # Click search button
        await client.click('input[value="Google Search"]')
        print("✓ Clicked search")

        # Wait a moment for results to load
        await asyncio.sleep(2)

        # Take screenshot
        await client.screenshot("search_results.png")
        print("✓ Screenshot saved as search_results.png")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        await client.disconnect()


async def simple_navigation():
    """Example: Simple navigation."""
    client = PlaywrightClient(SERVER_URL)
    await client.connect()

    try:
        await client.navigate("https://example.com")
        text = await client.get_text("h1")
        print(f"Page heading: {text}")
        await client.screenshot("example_page.png")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "search":
        asyncio.run(search_example())
    else:
        asyncio.run(simple_navigation())
