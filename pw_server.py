#!/usr/bin/env python3
"""
Playwright WebSocket Server with Live Browser Viewer
Allows remote clients to control browsers and view them live.
"""

import asyncio
import json
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread
import websockets
import base64
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Store active browser sessions
sessions = {}


class BrowserSession:
    """Represents a browser session connected via WebSocket."""

    def __init__(self, session_id):
        self.session_id = session_id
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None
        self.cdp_session = None
        self.viewers = set()


class HTTPHandler(BaseHTTPRequestHandler):
    """HTTP handler for health checks, status, and viewer pages."""

    def do_GET(self):
        if self.path == "/ping":
            self.send_response(200)
            self.send_header("Content-type", "text/plain")
            self.end_headers()
            self.wfile.write(b"pong")
        elif self.path == "/status":
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            status = {
                "status": "running",
                "sessions": len(sessions),
                "browsers": [
                    {"id": sid, "has_page": s.page is not None, "viewers": len(s.viewers)}
                    for sid, s in sessions.items()
                ],
            }
            self.wfile.write(json.dumps(status).encode())
        elif self.path.startswith("/view/"):
            session_id = self.path.split("/view/")[1].split("?")[0]
            if session_id in sessions:
                html = get_viewer_html(session_id)
                self.send_response(200)
                self.send_header("Content-type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(html.encode())
            else:
                self.send_response(404)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h1>Session not found</h1>")
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        logger.info(format % args)


def get_viewer_html(session_id):
    """Load viewer.html from static directory, injecting session ID if needed."""
    static_path = os.path.join(os.path.dirname(__file__), "static", "viewer.html")
    if os.path.exists(static_path):
        with open(static_path, "r") as f:
            return f.read()
    else:
        return f"<h1>Viewer not found</h1><p>Session: {session_id}</p>"


async def relay_frame(session, params):
    """Relay a screencast frame to all connected viewers."""
    try:
        # Acknowledge the frame to Chrome
        await session.cdp_session.send("Page.screencastFrameAck",
                                       {"sessionId": params["sessionId"]})
    except Exception as e:
        logger.error(f"Error acknowledging frame: {e}")
        return

    if not session.viewers:
        return

    dead_viewers = set()
    for viewer_ws in session.viewers:
        try:
            await viewer_ws.send(json.dumps({
                "type": "frame",
                "data": params["data"]
            }))
        except websockets.exceptions.ConnectionClosed:
            dead_viewers.add(viewer_ws)
        except Exception as e:
            logger.error(f"Error sending frame to viewer: {e}")
            dead_viewers.add(viewer_ws)

    session.viewers -= dead_viewers


async def handle_input(session, data):
    """Forward input events from viewer to CDP."""
    if not session.cdp_session:
        return

    try:
        input_type = data.get("type")

        if input_type == "mousemove":
            await session.cdp_session.send("Input.dispatchMouseEvent", {
                "type": "mouseMoved",
                "x": data.get("x", 0),
                "y": data.get("y", 0),
                "button": "none",
                "clickCount": 0
            })
        elif input_type == "mousedown":
            await session.cdp_session.send("Input.dispatchMouseEvent", {
                "type": "mousePressed",
                "x": data.get("x", 0),
                "y": data.get("y", 0),
                "button": data.get("button", "left"),
                "clickCount": 1
            })
        elif input_type == "mouseup":
            await session.cdp_session.send("Input.dispatchMouseEvent", {
                "type": "mouseReleased",
                "x": data.get("x", 0),
                "y": data.get("y", 0),
                "button": data.get("button", "left"),
                "clickCount": 1
            })
        elif input_type == "wheel":
            await session.cdp_session.send("Input.dispatchMouseEvent", {
                "type": "mouseWheel",
                "x": data.get("x", 0),
                "y": data.get("y", 0),
                "deltaX": 0,
                "deltaY": data.get("deltaY", 0)
            })
        elif input_type in ("keydown", "keyup", "char"):
            type_map = {"keydown": "keyDown", "keyup": "keyUp", "char": "char"}
            await session.cdp_session.send("Input.dispatchKeyEvent", {
                "type": type_map.get(input_type, input_type),
                "key": data.get("key", ""),
                "code": data.get("code", ""),
                "text": data.get("text", "")
            })
    except Exception as e:
        logger.error(f"Error handling input: {e}")


async def handle_viewer(websocket, session_id):
    """Handle a viewer WebSocket connection."""
    session = sessions.get(session_id)
    if not session:
        try:
            await websocket.send(json.dumps({
                "type": "error",
                "message": "Session not found"
            }))
        except:
            pass
        return

    session.viewers.add(websocket)
    logger.info(f"Viewer connected to session {session_id}")

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                await handle_input(session, data)
            except json.JSONDecodeError:
                logger.error("Invalid JSON from viewer")
            except Exception as e:
                logger.error(f"Error handling viewer input: {e}")
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        session.viewers.discard(websocket)
        logger.info(f"Viewer disconnected from session {session_id}")


async def handle_client(websocket, path):
    """Handle a control WebSocket client connection."""
    session_id = None

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                action = data.get("action")

                if action == "init":
                    from playwright.async_api import async_playwright

                    session_id = data.get("session_id", "default")
                    sessions[session_id] = BrowserSession(session_id)
                    session = sessions[session_id]

                    session.playwright = await async_playwright().start()
                    session.browser = await session.playwright.chromium.launch()
                    session.context = await session.browser.new_context()
                    session.page = await session.context.new_page()

                    # Start CDP screencast for live viewing
                    try:
                        session.cdp_session = await session.context.new_cdp_session(session.page)
                        await session.cdp_session.send("Page.startScreencast", {
                            "format": "jpeg",
                            "quality": 70,
                            "maxWidth": 1280,
                            "maxHeight": 800
                        })

                        def on_frame(params):
                            asyncio.ensure_future(relay_frame(session, params))

                        session.cdp_session.on("Page.screencastFrame", on_frame)
                        logger.info(f"CDP screencast started for session {session_id}")
                    except Exception as e:
                        logger.warning(f"Failed to start screencast: {e}")

                    await websocket.send(
                        json.dumps({"status": "success", "action": "init"})
                    )
                    logger.info(f"Session {session_id} initialized")

                elif action == "navigate" and session_id:
                    url = data.get("url")
                    session = sessions[session_id]
                    await session.page.goto(url)
                    await websocket.send(
                        json.dumps(
                            {"status": "success", "action": "navigate", "url": url}
                        )
                    )

                elif action == "click" and session_id:
                    selector = data.get("selector")
                    session = sessions[session_id]
                    await session.page.click(selector)
                    await websocket.send(
                        json.dumps(
                            {
                                "status": "success",
                                "action": "click",
                                "selector": selector,
                            }
                        )
                    )

                elif action == "fill" and session_id:
                    selector = data.get("selector")
                    text = data.get("text")
                    session = sessions[session_id]
                    await session.page.fill(selector, text)
                    await websocket.send(
                        json.dumps(
                            {
                                "status": "success",
                                "action": "fill",
                                "selector": selector,
                            }
                        )
                    )

                elif action == "screenshot" and session_id:
                    session = sessions[session_id]
                    screenshot_bytes = await session.page.screenshot()
                    screenshot_b64 = base64.b64encode(screenshot_bytes).decode()
                    await websocket.send(
                        json.dumps(
                            {
                                "status": "success",
                                "action": "screenshot",
                                "data": screenshot_b64,
                            }
                        )
                    )

                elif action == "get_text" and session_id:
                    selector = data.get("selector")
                    session = sessions[session_id]
                    text = await session.page.text_content(selector)
                    await websocket.send(
                        json.dumps(
                            {
                                "status": "success",
                                "action": "get_text",
                                "text": text,
                            }
                        )
                    )

                elif action == "close" and session_id:
                    session = sessions[session_id]
                    if session.cdp_session:
                        try:
                            await session.cdp_session.send("Page.stopScreencast")
                        except:
                            pass
                    if session.page:
                        await session.page.close()
                    if session.context:
                        await session.context.close()
                    if session.browser:
                        await session.browser.close()
                    if session.playwright:
                        await session.playwright.stop()
                    del sessions[session_id]
                    await websocket.send(
                        json.dumps({"status": "success", "action": "close"})
                    )
                    logger.info(f"Session {session_id} closed")

                else:
                    await websocket.send(
                        json.dumps({"status": "error", "message": "Unknown action"})
                    )

            except json.JSONDecodeError:
                await websocket.send(
                    json.dumps({"status": "error", "message": "Invalid JSON"})
                )
            except Exception as e:
                logger.error(f"Error processing action: {e}")
                await websocket.send(
                    json.dumps({"status": "error", "message": str(e)})
                )

    except websockets.exceptions.ConnectionClosed:
        logger.info(f"Client disconnected")
        if session_id and session_id in sessions:
            session = sessions[session_id]
            if session.cdp_session:
                try:
                    await session.cdp_session.send("Page.stopScreencast")
                except:
                    pass
            if session.page:
                await session.page.close()
            if session.context:
                await session.context.close()
            if session.browser:
                await session.browser.close()
            if session.playwright:
                await session.playwright.stop()
            del sessions[session_id]


async def router(websocket, path):
    """Route WebSocket connections based on path."""
    if path.startswith("/view/"):
        session_id = path.split("/view/")[1]
        await handle_viewer(websocket, session_id)
    else:
        await handle_client(websocket, path)


async def start_ws_server():
    """Start WebSocket server on port 3001."""
    async with websockets.serve(router, "0.0.0.0", 3001):
        logger.info("WebSocket server running on ws://0.0.0.0:3001")
        await asyncio.Future()  # run forever


def start_http_server():
    """Start HTTP server on port 3000 for health checks and viewer pages."""
    server = HTTPServer(("0.0.0.0", 3000), HTTPHandler)
    logger.info("HTTP server running on http://0.0.0.0:3000")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


async def main():
    """Run both HTTP and WebSocket servers."""
    start_http_server()
    await start_ws_server()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutting down...")
