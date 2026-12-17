"""Dashboard favicon routes and document references."""
from threading import Thread
from urllib.request import urlopen

import tokenwell.daemon as daemon


def test_apple_touch_icon_route_and_index_references():
    server = daemon.make_server(host="127.0.0.1", port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        for path in ("/tokenwell-icon.png", "/favicon.ico", "/apple-touch-icon.png"):
            with urlopen(base + path) as response:
                assert response.status == 200
                assert response.headers["Content-Type"] == "image/png"
                assert response.read().startswith(b"\x89PNG\r\n\x1a\n")
        for path in ("/tokenwell-icon.svg", "/favicon.svg"):
            with urlopen(base + path) as response:
                assert response.status == 200
                assert response.headers["Content-Type"] == "image/svg+xml"
                assert b"Tokenwell" in response.read()
        with urlopen(f"http://127.0.0.1:{server.server_port}/") as response:
            html = response.read().decode()
            assert 'href="/tokenwell-icon.svg"' in html
            assert 'href="/tokenwell-icon.png"' in html
            assert 'href="/apple-touch-icon.png"' in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
