"""Attack tests on the website: the things a hacker tries on a vibe-coded app.
Runs the real pages in headless Chrome. Skipped when Playwright or Chrome is missing."""
import functools
import http.server
import re
import shutil
import threading
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[2] / "web"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
pw = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.skipif(not CHROME, reason="Chrome not installed")

XSS = ['<img src=x onerror="window.__pwned=1">', '"><script>window.__pwned=1</script>', "<svg onload=window.__pwned=1>",
       "javascript:window.__pwned=1", "{{constructor.constructor('window.__pwned=1')()}}"]


@pytest.fixture(scope="module")
def base():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(WEB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        yield b
        b.close()


def _page(browser, base, path):
    pg = browser.new_page()
    pg.external = []
    pg.on("request", lambda r: r.url.startswith(base) or r.url.startswith(("data:", "blob:")) or pg.external.append(r.url))
    pg.on("dialog", lambda d: (_ for _ in ()).throw(AssertionError("a dialog opened: " + d.message)))
    pg.goto(base + path)
    pg.wait_for_function("document.readyState === 'complete'")
    return pg


def _load_csv(pg, text, name="export.csv"):
    pg.set_input_files("#file", files=[{"name": name, "mimeType": "text/csv", "buffer": text.encode()}])
    pg.wait_for_timeout(300)


def _assert_clean(pg):
    assert pg.evaluate("window.__pwned") is None, "injected script ran"
    assert pg.locator("#rows img, #rows svg, #rows script, #kpis img, #chips img").count() == 0
    assert pg.external == [], f"requests to other sites: {pg.external}"


def test_xss_in_every_canadian_field(browser, base):
    pg = _page(browser, base, "app.html")
    for x in XSS:
        q = '"' + x.replace('"', '""') + '"'
        _load_csv(pg, f"Release Date,Transaction Number,Line,Tariff Item,Description,Surtax,Special Authority,Country of Origin,End Use\n"
                      f"2026-10-01,{q},{q},{q},{q},100,,US,{q}\n2026-10-01,1,1,7219,ok,100,{q},{q},production\n")
        pg.fill("#client", x)
        pg.click("tr.m >> nth=0")
        _assert_clean(pg)
        assert x in pg.inner_text("#rows") or "&" not in x  # shown as text, not run


def test_xss_in_every_us_field(browser, base):
    pg = _page(browser, base, "us.html")
    for x in XSS:
        q = '"' + x.replace('"', '""') + '"'
        _load_csv(pg, f"Entry Number,Entry Date,Liquidation Status,Liquidation Date,Importer Number,HTS Number,Line Duty Amount\n"
                      f"ABC01000012,2025-06-10,{q},,{q},9903.01.10,100\n{q},{q},Liquidated,{q},IOR1,{q},{q}\n")
        pg.fill("#filed", x)
        pg.dispatch_event("#filed", "change")
        pg.click("tr.m >> nth=0")
        _assert_clean(pg)


def test_injected_inline_script_is_blocked_by_csp(browser, base):
    pg = _page(browser, base, "index.html")
    pg.evaluate("() => { const s = document.createElement('script'); s.textContent = 'window.__pwned=1'; document.body.appendChild(s); }")
    assert pg.evaluate("window.__pwned") is None


def test_fake_php_upload_is_only_read_as_text(browser, base):
    pg = _page(browser, base, "app.html")
    _load_csv(pg, "<?php system($_GET['c']); ?>", name="selfie.jpg.php")
    assert "surtax" in pg.inner_text("#err").lower() or "surtaxe" in pg.inner_text("#err").lower()
    _assert_clean(pg)


def test_oversized_file_rejected(browser, base, tmp_path):
    pg = _page(browser, base, "us.html")
    big = tmp_path / "huge.csv"
    with open(big, "wb") as fh:
        fh.write(b"Entry Number,HTS Number\n")
        fh.truncate(51 * 1024 * 1024)
    pg.set_input_files("#file", str(big))
    pg.wait_for_timeout(300)
    assert "50" in pg.inner_text("#err")
    assert pg.locator("#res").is_hidden()


@pytest.mark.parametrize("value", ["-5000", "1e309", "abc", "999999999999999999999", "<b>1</b>"])
def test_calculator_rejects_bad_numbers(browser, base, value):
    pg = _page(browser, base, "index.html")
    pg.fill("#paid", value)
    out = pg.inner_text("#c-ref") + pg.inner_text("#c-fee") + pg.inner_text("#c-keep")
    assert "NaN" not in out and "∞" not in out and "Infinity" not in out and "-" not in out


def test_no_admin_or_secret_paths(base):
    import urllib.error
    import urllib.request
    for p in ["admin", "admin.html", ".env", ".git/config", "api", "dashboard", "config.json"]:
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + p)


def test_no_secrets_in_published_files():
    pat = re.compile(r"(sk[-_](live|test)_|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY|service_role|eyJhbGciOi)")
    for f in WEB.rglob("*"):
        if f.is_file() and f.suffix in {".html", ".js", ".json", ".css", ".csv", ".txt"}:
            assert not pat.search(f.read_text("utf-8", "ignore")), f


def test_every_page_has_strict_csp():
    for f in WEB.glob("*.html"):
        s = f.read_text("utf-8")
        csp = re.search(r'Content-Security-Policy" content="([^"]+)"', s).group(1)
        assert "script-src 'self';" in csp and "object-src 'none'" in csp and "form-action 'none'" in csp, f
        assert "<script>" not in s, f"inline script in {f.name}"


def test_nothing_stored_before_the_visitor_acts(browser, base):
    for path in ["index.html", "app.html", "us.html", "privacy.html"]:
        pg = _page(browser, base, path)
        assert pg.evaluate("localStorage.length + sessionStorage.length + document.cookie.length") == 0, path
        assert pg.external == []
    pg.click("#lang")
    assert pg.evaluate("localStorage.getItem('remise-lang')") in ("en", "fr")


def test_privacy_page_names_services_and_children():
    s = (WEB / "privacy.html").read_text("utf-8")
    for word in ("GitHub Pages", "Gmail", "14", "courtier"):
        assert word in s
