"""Dashboard favicon routes and document references."""
from threading import Thread
from urllib.request import urlopen

import tokenwell.daemon as daemon


def test_apple_touch_icon_route_and_index_references():
    server = daemon.make_server(host="127.0.0.1", port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{server.server_port}/apple-touch-icon.png") as response:
            assert response.status == 200
            assert response.headers["Content-Type"] == "image/png"
            assert response.read().startswith(b"\x89PNG\r\n\x1a\n")
        with urlopen(f"http://127.0.0.1:{server.server_port}/") as response:
            html = response.read().decode()
            assert 'href="/favicon.svg?v=2"' in html
            assert 'href="/apple-touch-icon.png"' in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
