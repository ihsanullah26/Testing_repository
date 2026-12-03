"""Opt-in browser walkthrough with a disposable, loopback-only server."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import pytest


@pytest.mark.skipif(os.environ.get("LAB_BROWSER_TEST") != "1", reason="Set LAB_BROWSER_TEST=1 with Playwright Chromium installed.")
def test_presenter_walkthrough(tmp_path):
    from playwright.sync_api import expect, sync_playwright

    project = Path(__file__).resolve().parents[1]
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        base = f"http://127.0.0.1:{server.getsockname()[1]}"
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app", "--fd", str(server.fileno())],
            pass_fds=(server.fileno(),), cwd=project,
            env=dict(os.environ, LAB_DATA_DIR=str(tmp_path / "lab")),
        )
        try:
            for _ in range(100):
                try:
                    with urlopen(base + "/api/state", timeout=1) as response:
                        assert response.status == 200
                    break
                except OSError:
                    if process.poll() is not None:
                        pytest.fail("The lab server exited during startup.")
                    time.sleep(0.1)
            else:
                pytest.fail("The lab server did not become ready.")

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.goto(base)
                expect(page.locator("#checks article")).to_have_count(3)
                page.locator("#guideBtn").click()
                for scenario in ("clean", "artifact", "checksum", "signature", "key", "replay", "compromise"):
                    expect(page.locator("#scenario")).to_have_value(scenario)
                    if scenario == "checksum":
                        expect(page.locator("#checks .badge").nth(0)).to_have_text("PASS")
                        expect(page.locator("#checks .badge").nth(1)).to_have_text("FAIL")
                    page.locator("#guideNext").click()
                expect(page.locator("#treeVerdict .badge")).to_have_text("PASS")
                for leaf in page.locator("#treeMap button").all():
                    leaf.click()
                    expect(leaf).to_have_attribute("aria-pressed", "true")
                page.locator("#tamper").check()
                expect(page.locator("#treeVerdict .badge")).to_have_text("FAIL")
                page.get_by_role("link", name="Verification lab").click()
                page.locator("#reset").click()
                expect(page.locator("#scenario")).to_have_value("clean")
                page.locator("#file").set_input_files(str(project / "assets/releases/2.0/hello.py"))
                page.get_by_role("button", name="Verify file").click()
                expect(page.locator("#uploadResults .badge").nth(1)).to_have_text("PASS")
                assert not errors
                browser.close()
        finally:
            process.terminate()
            process.wait(timeout=10)
