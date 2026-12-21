"""The HTTP layer: reads a request, hands it to the service, writes the answer."""
import json
import os
import queue
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .errors import invalid
from .service import Request

MAX_BODY = int(os.environ.get("MAX_BODY_BYTES", str(2 * 1024 * 1024)))
MAX_TEST_BODY = int(os.environ.get("MAX_TEST_BODY_BYTES", str(512 * 1024 * 1024)))
WORKERS = int(os.environ.get("WORKERS", "64"))  # threads that wait for a connection from the start


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30  # a body that never arrives does not hold a thread for ever
    wbufsize = 64 * 1024  # headers and body leave in one write, not two packets
    disable_nagle_algorithm = True
    service = None

    def log_message(self, fmt, *args):
        pass

    def _quick_ack(self):
        """Acknowledge at once, so a client that sends headers and body apart is not held up."""
        if hasattr(socket, "TCP_QUICKACK"):
            try:
                self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_QUICKACK, 1)
            except OSError:
                pass

    def setup(self):
        super().setup()
        self._quick_ack()

    def do_GET(self):
        self._serve("GET")

    def do_POST(self):
        self._serve("POST")

    do_PUT = do_DELETE = do_PATCH = lambda self: self._serve(self.command)

    def _serve(self, method):
        url = urlsplit(self.path)
        path = unquote(url.path)
        raw = None
        declared = self.headers.get("Content-Length")
        if declared is not None:
            limit = MAX_TEST_BODY if path.startswith("/_test/") else MAX_BODY
            # the declared size decides, before any of the body is read
            if not declared.isdigit() or int(declared) > limit:
                self.close_connection = True
                return self._send(422, invalid("the body is too large or its length is invalid").body())
            self._quick_ack()
            raw = self.rfile.read(int(declared)) if int(declared) else None
            if raw is not None and len(raw) != int(declared):
                self.close_connection = True
                return
        elif self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self._send(422, invalid("a Content-Length header is required").body())
        token = None
        auth = self.headers.get("Authorization")
        if auth is not None and auth.startswith("Bearer "):
            token = auth[7:].strip() or None
        req = Request(method, path, parse_qs(url.query, keep_blank_values=True),
                      token, self.headers.get("Idempotency-Key"), raw)
        try:
            status, body = self.service.handle(req)
        except Exception as e:  # a fault of ours, never the caller's
            status, body = 500, {"error": {"code": "internal", "message": type(e).__name__}}
        self._send(status, body)

    def _send(self, status, body):
        if body is None:
            data = b""
        elif isinstance(body, bytes):  # already serialised
            data = body
        else:
            data = json.dumps(body, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", getattr(body, "content_type", "application/json"))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Server(ThreadingHTTPServer):
    """One thread per connection, taken from threads that already wait.

    A new connection is handed to a waiting thread instead of a thread started for it: starting
    one makes the accepting thread wait twice for its turn to run, and under 50 busy
    connections that wait, not the request, was what a late answer was made of.
    """
    daemon_threads = True
    request_queue_size = 256

    def server_activate(self):
        super().server_activate()
        self._handed = queue.SimpleQueue()
        self._count = threading.Lock()
        self._waiting = 0
        self._started = 0
        for _ in range(WORKERS):
            self._worker(waiting=True)

    def _worker(self, waiting):
        if waiting:
            self._waiting += 1
        self._started += 1
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            handed = self._handed.get()
            if handed is None:   # the server was closed
                return
            self.process_request_thread(*handed)
            with self._count:
                self._waiting += 1

    def process_request(self, request, client_address):
        with self._count:
            free = self._waiting > 0
            if free:
                self._waiting -= 1
        if not free:
            self._worker(waiting=False)  # more connections than waiting threads: one more thread
        self._handed.put((request, client_address))

    def server_close(self):
        super().server_close()
        for _ in range(getattr(self, "_started", 0)):
            self._handed.put(None)


def make_server(service, host, port):
    handler = type("BoundHandler", (Handler,), {"service": service})
    return Server((host, port), handler)
