"""Run with Playwright for Python and its Chromium browser installed.

    python tests/test_responsive_ledger.py

LEDGER_BROWSER_CHANNEL can select a preinstalled Chromium channel, e.g. msedge.
LEDGER_TEST_URL can select a deployed page for the same read-only browser checks.
"""
import json
import os
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class LedgerBrowserTest(unittest.TestCase):
    def test_ledger_remains_usable_across_viewports(self):
        root = Path(__file__).resolve().parents[1]
        url = os.environ.get("LEDGER_TEST_URL")
        if not url:
            handler = partial(SimpleHTTPRequestHandler, directory=str(root))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=os.getenv("LEDGER_BROWSER_CHANNEL"))
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            failures = []
            page.on("pageerror", lambda error: failures.append(str(error)))
            page.goto(url)
            page.wait_for_function("document.querySelectorAll('#lb tbody tr').length > 0")
            data = page.request.get(page.url.rsplit("/", 1)[0] + "/data/receipts.jsonl")
            self.assertTrue(data.ok)
            receipts = [json.loads(line) for line in data.text().splitlines() if line]
            unique_models = {receipt["body"]["model"] for receipt in receipts}
            rows = page.locator("#lb tbody tr")
            self.assertEqual(rows.count(), len(unique_models))

            def values():
                return rows.evaluate_all("""rows => rows.map(row => [...row.cells].map(cell => {
                    const copy = cell.cloneNode(true);
                    copy.querySelectorAll('.cell-label').forEach(label => label.remove());
                    return copy.textContent;
                }))""")

            desktop = values()
            self.assertTrue(all(len(row) == 9 for row in desktop))
            headers = page.get_by_role("columnheader")
            for width, height in ((320, 568), (375, 812), (760, 700), (761, 700),
                                  (812, 375), (1024, 768), (1440, 900), (3440, 1440)):
                with self.subTest(width=width, height=height):
                    page.set_viewport_size({"width": width, "height": height})
                    self.assertEqual(desktop, values())
                    self.assertEqual(page.get_by_role("cell").count(), len(desktop) * 9)
                    self.assertEqual(headers.count(), 9)
                    size = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                    self.assertLessEqual(size, 1)
                    labels = page.locator("#lb .cell-label:visible")
                    self.assertEqual(labels.count(), len(desktop) * 9 if width <= 760 else 0)
                    for target in page.locator("#lb th button, #vbtn, #q, summary").all():
                        box = target.bounding_box()
                        self.assertIsNotNone(box)
                        self.assertGreaterEqual(min(box["height"], box["width"]), 44)
                        self.assertGreaterEqual(box["x"], -1)
                        self.assertLessEqual(box["x"] + box["width"], width + 1)

            page.set_viewport_size({"width": 375, "height": 812})
            for header in headers.all():
                button = header.get_by_role("button")
                button.focus()
                button.press("Enter")
                first = header.get_attribute("aria-sort")
                self.assertIn(first, ("ascending", "descending"))
                self.assertEqual(page.locator("#lb th[aria-sort]").count(), 1)
                button.press("Space")
                self.assertNotEqual(first, header.get_attribute("aria-sort"))
                self.assertCountEqual(desktop, values())

            query = page.locator("#q")
            query.fill(next(iter(sorted(unique_models))))
            self.assertGreaterEqual(rows.count(), 1)
            query.fill("__no_such_ledger_model__")
            self.assertEqual(rows.count(), 0)
            query.fill("")
            page.locator("#vbtn").click()
            page.wait_for_function("document.querySelector('#vres').matches('.ok,.bad')")
            verification = page.locator("#vres")
            self.assertIn("CHAIN VERIFIED", verification.inner_text())
            self.assertIn(str(len(receipts)), verification.inner_text())
            self.assertFalse(failures, failures)
            browser.close()


if __name__ == "__main__":
    unittest.main()
