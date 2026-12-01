"""Phase 3 checks. No internet needed: a tiny web server runs on your PC."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scraper import url_safety
from scraper.crawler import Fetcher
from scraper.errors import BlockedURLError, FetchError, RobotsDisallowedError
from scraper.extractor import parse_html

HTML = b"""<html><head><title> Test  Co </title>
<meta name="description" content="We test things."></head>
<body><h1>Welcome</h1><a href="/contact#top">Contact</a><a href="/contact">Again</a>
<a href="mailto:a@b.test">Mail</a><a href="http://[bad">Bad</a>
<script>var hidden = 1;</script><p>Visible text<div>unclosed"""

ROUTES = {
    "/robots.txt": (200, {"Content-Type": "text/plain"},
                    b"User-agent: *\nDisallow: /private\nDisallow: /*.php$"),
    "/": (200, {"Content-Type": "text/html; charset=utf-8"}, HTML),
    "/moved": (302, {"Location": "/"}, b""),
    "/to-private": (302, {"Location": "/private"}, b""),
    "/to-internal": (302, {"Location": "http://10.0.0.1/"}, b""),
    "/to-metadata": (302, {"Location": "http://169.254.169.254/latest/"}, b""),
    "/loop": (302, {"Location": "/loop"}, b""),
    "/file": (200, {"Content-Type": "application/pdf"}, b"%PDF"),
    "/huge": (200, {"Content-Type": "text/html"}, b"x" * 2_100_000),
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, headers, body = ROUTES.get(self.path, (404, {}, b""))
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass  # the scraper stopped reading a page that was too large

    def log_message(self, *args):
        pass  # keep the output quiet


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {label}")
    print(f"OK  {label}")


def raises(error_type, action) -> bool:
    try:
        action()
    except error_type:
        return True
    except FetchError as error:
        print(f"    unexpected error: {error}")
    return False


def check_blocking() -> None:
    for url in (
        "http://127.0.0.1/", "http://localhost/", "http://192.168.1.1/",
        "http://10.0.0.5/", "http://169.254.169.254/", "http://[::1]/",
        "http://[::ffff:127.0.0.1]/", "file:///etc/passwd",
        "http://user:pass@example.com/", "http://example.com:5432/",
    ):
        check(raises(BlockedURLError, lambda: url_safety.validate_url(url)),
              f"blocked {url}")

    # Skip validate_url to prove the connection itself is also protected.
    with Fetcher() as fetcher:
        check(raises(BlockedURLError,
                     lambda: fetcher.session.get("http://127.0.0.1/", timeout=2)),
              "connection-level check blocks private IPs")


def check_fetching() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"

    # FOR THIS TEST ONLY: allow our own local server.
    real_check = url_safety.is_public_ip
    url_safety.is_public_ip = lambda ip: ip == "127.0.0.1" or real_check(ip)
    url_safety.ALLOWED_PORTS.add(port)
    try:
        with Fetcher(delay=0) as fetcher:
            page = fetcher.fetch(base + "/")
            parsed = parse_html(page.content, page.url, page.encoding)
            check(parsed.title == "Test Co", "title extracted")
            check(parsed.description == "We test things.", "description extracted")
            check(parsed.headings == ["Welcome"], "heading extracted")
            check(parsed.links == [base + "/contact"], "links cleaned and deduplicated")
            check("Visible text" in parsed.text and "hidden" not in parsed.text,
                  "scripts removed, broken HTML handled")
            check(fetcher.fetch(base + "/moved").url == base + "/", "redirect followed")

            for path, error, label in (
                ("/private", RobotsDisallowedError, "robots.txt respected"),
                ("/a.php", RobotsDisallowedError, "robots.txt wildcard respected"),
                ("/to-private", RobotsDisallowedError, "robots checked after redirect"),
                ("/to-internal", BlockedURLError, "redirect to private IP blocked"),
                ("/to-metadata", BlockedURLError, "redirect to metadata blocked"),
                ("/loop", BlockedURLError, "redirect loop stopped"),
                ("/file", FetchError, "non-HTML rejected"),
                ("/huge", FetchError, "oversized page rejected"),
                ("/missing", FetchError, "HTTP 404 handled"),
            ):
                check(raises(error, lambda: fetcher.fetch(base + path)), label)
    finally:
        url_safety.is_public_ip = real_check
        url_safety.ALLOWED_PORTS.discard(port)
        server.shutdown()


if __name__ == "__main__":
    check_blocking()
    check_fetching()
    print("\nAll Phase 3 checks passed.")
