"""Start the service: PORT, HOST and DATA_DIR come from the environment."""
import os
import signal
import sys

from .httpd import make_server
from .service import Service
from .store import Store


def main():
    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("HOST", "0.0.0.0")
    data_dir = os.environ.get("DATA_DIR", "/data")
    service = Service(Store(data_dir))
    server = make_server(service, host, port)
    signal.signal(signal.SIGTERM, lambda *a: os._exit(0))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
