"""The public app as served on Google Cloud Run: web.py plus two things that
keep it inside the free tier. Render runs web.py directly, without them.

- Compression: the first visit downloads ~3.5 MB instead of ~10 MB.
- Idle pages are paused: every open page holds a connection, and Cloud Run
  charges for as long as any is open. So a page nobody has touched for
  IDLE_MINUTES drops its connection and shows "the game is on a break".
  Pressing the button reconnects to the same game, where it stopped. (The
  game waits in the server's memory: after a long break the server may have
  shut down, and then it starts over.)
"""

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402
from starlette.datastructures import Headers  # noqa: E402
from starlette.middleware.gzip import GZipMiddleware  # noqa: E402
from starlette.responses import Response  # noqa: E402

import main as app_main  # noqa: E402

_main = app_main.main


REDRAW_PAUSE_S = 0.3


def main_with_redraw(page: ft.Page) -> None:
    """After a reconnect, Flet's page shows the game but stops showing
    changes to it. Swapping the screen for a blank one and back makes the
    page build it anew, and the game goes on. The pause lets the browser
    really draw the blank one; without it, it may skip both changes."""

    async def redraw(_) -> None:
        views = list(page.views)
        blank = ft.View(route="/blank")
        page.views[:] = [blank]
        page.update()
        await asyncio.sleep(REDRAW_PAUSE_S)
        if list(page.views) == [blank]:  # else another screen has opened
            page.views[:] = views
            page.update()

    page.on_connect = redraw
    _main(page)


app_main.main = main_with_redraw  # before web.py takes it

from web import app as web_app  # noqa: E402

IDLE_MINUTES = float(os.environ.get("IDLE_MINUTES", "7"))

# Flet's page reconnects by itself whenever its connection drops, so while
# paused it is handed a stand-in that stays "connecting"; pressing the button
# fails the stand-in, and Flet then reconnects for real.
# The clock is checked rather than using one long timer: phones freeze timers
# while the page is in the background.
IDLE_SCRIPT = """<script>
(() => {
  const IDLE_MS = __IDLE_MS__;
  const RealSocket = window.WebSocket;
  const open = new Set();
  let waiting = [];
  let overlay = null;
  let last = Date.now();

  class WaitingSocket extends EventTarget {
    readyState = 0; binaryType = "blob"; bufferedAmount = 0; protocol = ""; extensions = "";
    constructor(url) { super(); this.url = String(url); waiting.push(this); }
    send() {}
    close() { this.fail(); }
    fail() {
      if (this.readyState === 3) return;
      this.readyState = 3;
      for (const e of [new Event("error"), new CloseEvent("close", {code: 1006})]) {
        this["on" + e.type]?.(e);
        this.dispatchEvent(e);
      }
    }
  }
  window.WebSocket = class extends RealSocket {
    constructor(url, protocols) {
      if (overlay) return new WaitingSocket(url);
      super(url, protocols ?? []);
      open.add(this);
      this.addEventListener("close", () => open.delete(this));
    }
  };

  const resume = () => {
    overlay.remove();
    overlay = null;
    last = Date.now();
    const sockets = waiting;
    waiting = [];
    for (const s of sockets) s.fail();
  };
  const pause = () => {
    overlay = document.createElement("div");
    overlay.id = "paused";
    overlay.dir = "rtl";
    overlay.style.cssText = "position:fixed;inset:0;z-index:2147483647;background:#fff;color:#222;" +
      "display:flex;flex-direction:column;gap:32px;align-items:center;justify-content:center;" +
      "text-align:center;font-family:Arial,sans-serif";
    overlay.innerHTML = '<div style="font-size:32px;font-weight:bold">המשחק בהפסקה</div>' +
      '<button style="font-size:28px;font-weight:bold;padding:20px 40px;border:0;border-radius:16px;' +
      'background:#1565c0;color:#fff;cursor:pointer">להמשיך לשחק</button>';
    overlay.querySelector("button").addEventListener("click", resume);
    document.body.append(overlay);
    for (const s of open) s.close();
  };
  const check = () => { if (!overlay && Date.now() - last > IDLE_MS) pause(); };
  const touched = () => { check(); if (!overlay) last = Date.now(); };
  for (const e of ["pointerdown", "keydown", "wheel"])
    addEventListener(e, touched, {capture: true, passive: true});
  document.addEventListener("visibilitychange", check);
  setInterval(check, 5000);
})();
</script>""".replace("__IDLE_MS__", f"{IDLE_MINUTES * 60_000:.0f}")


class PauseIdlePages:
    """Adds IDLE_SCRIPT to the app's page."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = None  # the held-back start of an HTML response
        body = b""

        async def send_with_script(message) -> None:
            nonlocal start, body
            if message["type"] == "http.response.start":
                headers = Headers(raw=message["headers"])
                if message["status"] == 200 and headers.get("content-type", "").startswith("text/html"):
                    start = message
                    return
            elif start is not None and message["type"] == "http.response.body":
                body += message.get("body", b"")
                if message.get("more_body"):
                    return
                if scope["method"] != "HEAD":
                    body = body.replace(b"<head>", b"<head>" + IDLE_SCRIPT.encode(), 1)
                await Response(body, media_type="text/html", headers={"cache-control": "no-cache"})(
                    scope, receive, send
                )
                return
            await send(message)

        await self.app(scope, receive, send_with_script)


# level 5: nearly as small as the maximum, in a fraction of the time
app = GZipMiddleware(PauseIdlePages(web_app), minimum_size=1000, compresslevel=5)
