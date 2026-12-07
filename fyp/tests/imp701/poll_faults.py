"""Loopback fault injection for real Godot poll traffic. The backend still generates once."""
import json
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@contextmanager
def poll_faults(upstream, case, out):
    count = {"disconnect": 3, "transient": 1}.get(case, 0)
    accepted = {}
    events = []

    class Handler(BaseHTTPRequestHandler):
        def forward(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.command == "GET" and len(events) < count:
                events.append("dropped GET")
                self.close_connection = True
                return
            req = urllib.request.Request(upstream + self.path, method=self.command,
                                         data=body or None, headers={"Content-Type": "application/json"})
            try:
                response = urllib.request.urlopen(req, timeout=5)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                payload = response.read()
                if self.command == "POST" and self.path == "/v1/world/update" and response.status == 202:
                    accepted["handle"] = payload
                if self.command == "GET" and json.loads(payload).get("termination_status") == "VALIDATED_UPDATE":
                    if case == "late":
                        (out / "terminal_in_transit").touch()
                        time.sleep(1)
                    elif case == "deadline":
                        payload = accepted["handle"]
                self.send_response(response.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        do_GET = do_POST = forward

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", events
        finally:
            server.shutdown()
            thread.join()
