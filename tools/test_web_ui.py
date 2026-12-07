#!/usr/bin/env python3
"""Tests the web app in a browser against a running device: what tools/test_web.py cannot see from
outside (docs/ui/web/web-app.md section 4.1). Headless Microsoft Edge over the DevTools protocol.

    python tools/test_web_ui.py <device> [--user admin] [--password ...]

The password is asked for, or taken from PX_PASSWORD. Needs Microsoft Edge; only the Python
standard library. Nothing is changed on the device (the pages are opened, no form is sent); the
browser's profile is a temporary folder.

The races: a page whose GET is held while the next page opens, a route whose session is held while
the next route draws, a page that waits for /api/update (System, Control) left meanwhile. The page
that was left must neither draw over the next one nor follow its paths on the live socket.
"""

import argparse
import base64
import getpass
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 9334

results: list[tuple[bool, str]] = []


def check(ok: bool, name: str, detail: str = "") -> None:
    results.append((ok, name))
    print(f"{'ok  ' if ok else 'FAIL'}  {name}{'  ' + detail if detail else ''}")


class DevToolsSocket:
    """A minimal WebSocket client (RFC 6455) for the browser's DevTools socket: text frames of any
    length, no Origin header (the browser refuses one it does not know)."""

    def __init__(self, url: str):
        parts = urllib.parse.urlsplit(url)
        self.sock = socket.create_connection((parts.hostname, parts.port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {parts.path} HTTP/1.1\r\nHost: {parts.netloc}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise ConnectionError("the DevTools socket closed during the handshake")
            head += chunk
        if not head.startswith(b"HTTP/1.1 101"):
            raise ConnectionError(head.split(b"\r\n", 1)[0].decode(errors="replace"))
        self.buffer = head.split(b"\r\n\r\n", 1)[1]

    def send(self, text: str) -> None:
        data = text.encode()
        n = len(data)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big")
                                if n < 65536 else bytes([0x80 | 127]) + n.to_bytes(8, "big"))
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n: int) -> bytes:
        while len(self.buffer) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("the DevTools socket closed")
            self.buffer += chunk
        out, self.buffer = self.buffer[:n], self.buffer[n:]
        return out

    def receive(self, timeout: float) -> str | None:
        """The next text message, None when none came within `timeout` s."""
        self.sock.settimeout(max(0.01, timeout))
        try:
            first, second = self._read(2)
        except socket.timeout:
            return None
        # a frame once begun is read to its end
        self.sock.settimeout(10)
        length = second & 0x7F
        if length == 126:
            length = int.from_bytes(self._read(2), "big")
        elif length == 127:
            length = int.from_bytes(self._read(8), "big")
        payload = self._read(length)
        if first & 0x0F == 0x8:
            raise ConnectionError("the DevTools socket closed")
        return payload.decode() if first & 0x0F == 0x1 else self.receive(timeout)

    def close(self) -> None:
        self.sock.close()


class Browser:
    """One tab of a headless Edge: commands, and the events that came meanwhile."""

    def __init__(self):
        self.profile = tempfile.mkdtemp(prefix="px-edge-")
        self.process = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={PORT}",
                                         f"--user-data-dir={self.profile}", "--no-first-run", "about:blank"])
        pages = []
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json") as response:
                    pages = [t for t in json.load(response) if t["type"] == "page"]
                if pages:
                    break
            except OSError:
                pass
            time.sleep(0.2)
        if not pages:
            self.close()
            raise RuntimeError("Edge did not open its DevTools port")
        self.ws = DevToolsSocket(pages[0]["webSocketDebuggerUrl"])
        self.next_id = 0
        self.events: list[dict] = []

    def _receive(self, timeout: float) -> dict | None:
        text = self.ws.receive(timeout)
        if text is None:
            return None
        message = json.loads(text)
        if "method" in message:
            self.handle(message)
        return message

    def handle(self, event: dict) -> None:
        # a confirm() or alert() would hang the page
        if event["method"] == "Page.javascriptDialogOpening":
            self.send_only("Page.handleJavaScriptDialog", accept=False)
        self.events.append(event)

    def send_only(self, method: str, **params) -> int:
        self.next_id += 1
        self.ws.send(json.dumps({"id": self.next_id, "method": method, "params": params}))
        return self.next_id

    def call(self, method: str, **params) -> dict:
        sent = self.send_only(method, **params)
        while True:
            message = self._receive(30)
            if message is None:
                raise TimeoutError(method)
            if message.get("id") == sent:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})

    def wait_event(self, method: str, timeout: float) -> dict | None:
        deadline = time.time() + timeout
        while True:
            for i, event in enumerate(self.events):
                if event["method"] == method:
                    return self.events.pop(i)["params"]
            left = deadline - time.time()
            if left <= 0:
                return None
            self._receive(left)

    def eval(self, expression: str):
        result = self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(f"{expression}: {result['exceptionDetails'].get('text')}")
        return result["result"].get("value")

    def wait_for(self, expression: str, timeout: float, let_through: bool = False) -> bool:
        """Waits until `expression` is true. `let_through`: requests held meanwhile pass (the ones
        of the page waited for)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.eval(expression):
                return True
            if let_through:
                release(self, self.wait_event("Fetch.requestPaused", 0.2))
            else:
                self._receive(0.2)
        return False

    def close(self) -> None:
        try:
            if hasattr(self, "ws"):
                self.ws.close()
        finally:
            self.process.terminate()
            self.process.wait(10)
            shutil.rmtree(self.profile, ignore_errors=True)


# the page's title and the paths the live socket follows: "Hotspot /api/hotspot"
SHOWN = ('(document.querySelector("#page h1") ? document.querySelector("#page h1").textContent : "") + " " + '
         '[...liveState.follows.keys()].join(" ")')
HOTSPOT_SHOWN = 'document.querySelector("#hotspot-on") !== null && liveState.follows.has("/api/hotspot")'


def hold(b: Browser, pattern: str) -> None:
    b.call("Fetch.enable", patterns=[{"urlPattern": pattern, "requestStage": "Request"}])


def release(b: Browser, request: dict | None) -> None:
    if request is not None:
        b.call("Fetch.continueRequest", requestId=request["requestId"])


def held_requests(b: Browser, seconds: float) -> list[dict]:
    """The requests held within `seconds` (a route asks for the header's /api/status as well)."""
    held = []
    deadline = time.time() + seconds
    while (request := b.wait_event("Fetch.requestPaused", max(0.0, deadline - time.time()))) is not None:
        held.append(request)
    return held


def settle(b: Browser, seconds: float) -> None:
    """Lets every request pass for `seconds`, then stops holding."""
    b.wait_for("false", seconds, let_through=True)
    b.call("Fetch.disable")


def to_hotspot(b: Browser) -> bool:
    b.eval('location.hash = "#/hotspot"')
    return b.wait_for(HOTSPOT_SHOWN, 15, let_through=True)


LOADED = 'document.querySelector("#page h1") !== null && !document.querySelector("#page").textContent.includes("Loading ...")'


def pages_test(b: Browser) -> None:
    """Every page of the menu draws its own title (the menu's text), with no script error on the
    way. The first page (Control) loads first: it shows the menu entries of the device's features."""
    b.call("Runtime.enable")
    b.events = [e for e in b.events if e["method"] != "Runtime.exceptionThrown"]
    b.wait_for(LOADED, 20)
    pages = b.eval('[...document.querySelectorAll("#menu-pages a:not([hidden])")].map(a => [a.dataset.page, a.title])')
    check(len(pages) >= 5, "the menu lists the pages", ", ".join(name for name, _ in pages))
    for name, title in pages:
        b.eval(f'location.hash = "#/{name}"')
        drawn = b.wait_for(LOADED + f' && document.querySelector("#page h1").textContent === {json.dumps(title)}', 20)
        b.wait_for("false", 1)
        errors = [e["params"]["exceptionDetails"] for e in b.events if e["method"] == "Runtime.exceptionThrown"]
        b.events = [e for e in b.events if e["method"] != "Runtime.exceptionThrown"]
        detail = "; ".join(str(d.get("exception", {}).get("description", d.get("text")))[:120] for d in errors)
        check(drawn and not errors, f"page {name} draws {title} without a script error", detail or b.eval(SHOWN))


def stale_page_test(b: Browser) -> None:
    """A page left while its GET is held does not take the live socket from the next page: the
    Status page's GET waits until the Hotspot page follows its own path, then goes on."""
    check(to_hotspot(b), "the Hotspot page shows and follows on the live socket", b.eval(SHOWN))
    hold(b, "*/api/status*")
    b.eval('location.hash = "#/status"')
    held = held_requests(b, 2)
    check(bool(held), "the Status page's GET is held", f"{len(held)} held")
    shown = to_hotspot(b)
    check(shown, "the Hotspot page shows again while the Status page still loads")
    for request in held:
        release(b, request)
    settle(b, 2)
    check(b.eval(SHOWN) == "Hotspot /api/hotspot", "after the held GET the live socket follows the Hotspot page only",
          b.eval(SHOWN))


def overtaken_route_test(b: Browser) -> None:
    """A route overtaken while it asks for the session draws nothing: the session of the route to
    Status is held, the route to Time after it passes, then the first one is let go."""
    to_hotspot(b)
    hold(b, "*/api/session*")
    b.eval('location.hash = "#/status"')
    first = b.wait_event("Fetch.requestPaused", 10)
    b.eval('location.hash = "#/time"')
    second = b.wait_event("Fetch.requestPaused", 10)
    check(first is not None and second is not None, "both routes' sessions are held")
    release(b, second)
    b.wait_for('liveState.follows.has("/api/time")', 15, let_through=True)
    release(b, first)
    settle(b, 2)
    check(b.eval(SHOWN) == "Time /api/time", "a route overtaken while it waits for the session draws nothing",
          b.eval(SHOWN))


def left_while_loading_test(b: Browser, page: str) -> None:
    """A page left while it asks which app runs (/api/update: System, the LED pages) draws nothing
    over the next one and follows nothing."""
    to_hotspot(b)
    hold(b, "*/api/update*")
    b.eval(f'location.hash = "#/{page}"')
    held = b.wait_event("Fetch.requestPaused", 10)
    check(held is not None, f"the {page} page's GET /api/update is held")
    # the Hotspot page before is still shown while the page waits: the route to Hotspot is done
    # when it follows its path (the route to the page stopped it)
    to_hotspot(b)
    release(b, held)
    settle(b, 3)
    check(b.eval(SHOWN) == "Hotspot /api/hotspot", f"the {page} page left while it loads draws nothing", b.eval(SHOWN))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("device")
    parser.add_argument("--user", default="admin")
    parser.add_argument("--password")
    args = parser.parse_args()
    password = args.password or os.environ.get("PX_PASSWORD") or getpass.getpass(f"password for {args.user}: ")

    b = Browser()
    try:
        b.call("Page.enable")
        b.call("Page.navigate", url=f"http://{args.device}/")
        b.wait_event("Page.loadEventFired", 20)
        form = json.dumps({"username": args.user, "password": password, "remember": "0"})
        status = b.eval(f'fetch("/api/login", {{method: "POST", body: new URLSearchParams({form})}}).then(r => r.status)')
        check(status == 200, "login in the browser", str(status))
        b.call("Page.reload")
        b.wait_event("Page.loadEventFired", 20)
        pages_test(b)
        stale_page_test(b)
        overtaken_route_test(b)
        left_while_loading_test(b, "system")
        left_while_loading_test(b, "leds")
        b.eval('fetch("/api/logout", {method: "POST"}).then(r => r.status)')
    finally:
        b.close()

    failed = [name for ok, name in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
