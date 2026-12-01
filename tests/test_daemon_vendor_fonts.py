import threading
import urllib.error
import urllib.request

from tokenwell import daemon
from tokenwell.daemon import make_server


_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)


def test_vendor_fonts_are_served_without_auth_and_vendor_stays_narrow():
    server = make_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for filename in ("JetBrainsMono-Regular.woff2", "JetBrainsMono-Bold.woff2"):
            path = f"/vendor/{filename}"
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as response:
                expected = (daemon._STATIC_DIR / "vendor" / filename).read_bytes()
                assert response.status == 200
                assert response.headers.get("Content-Type") == "font/woff2"
                assert response.read() == expected
                assert response.headers.get("Content-Security-Policy") == _CSP
                assert response.headers.get("X-Content-Type-Options") == "nosniff"
                assert response.headers.get("X-Frame-Options") == "DENY"

        rejected_paths = {
            "/vendor/OFL.txt": daemon._STATIC_DIR / "vendor" / "OFL.txt",
            "/vendor/../daemon.py": daemon._STATIC_DIR.parent / "daemon.py",
        }
        for path, file_content in rejected_paths.items():
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as response:
                    body = response.read()
                    assert response.status != 200
            except urllib.error.HTTPError as error:
                body = error.read()
                assert error.code in (401, 404)
            assert body != file_content.read_bytes()
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()
