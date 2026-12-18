# /// script
# requires-python = ">=3.13,<3.15"
# dependencies = ["pefile==2024.8.26", "playwright==1.55.0"]
# ///
"""Exercise the ZIP's embedded UI in installed Chrome/Edge, with a mock WebView2 bridge.

After packaging, run uv run --python 3.13 --no-project --script desktop/windows/check_chromium.py.
Use --cases dist/Account-Level-LDF-four-cases.zip for the 40 reserve and exposure combinations.
This developer check does not run the Windows host or native file dialogs.
"""

import argparse
import csv
import hashlib
import io
import json
import platform
import sys
from pathlib import Path
from zipfile import ZipFile

import pefile
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "src" / "ldf"))
import account_level_ldf as model  # noqa: E402


def embedded_documents(package):
    print("Package SHA-256", hashlib.sha256(package.read_bytes()).hexdigest())
    with ZipFile(package) as archive, pefile.PE(data=archive.read("Account-Level-LDF.exe")) as exe:
        assert archive.testzip() is None
        rc = next(r for r in exe.DIRECTORY_ENTRY_RESOURCE.entries if r.id == 10)
        documents = {}
        for entry in rc.directory.entries:
            block = entry.directory.entries[0].data.struct
            raw = exe.get_data(block.OffsetToData, block.Size).decode("utf-16-le")
            assert raw.endswith("\0") and "\0" not in raw[:-1]
            documents[entry.id] = raw[:-1]
        assert documents[1].encode() == archive.read("Account-Level-LDF.html")
        assert documents[1].encode() == (DIST / "Account-Level-LDF.html").read_bytes()
        assert documents[2] == Path(__file__).with_name("startup.js").read_text(encoding="utf-8")
        assert "Windows check passed" in archive.read("START-HERE.txt").decode()
    return documents[1], documents[2]


def check_startup(page, script):
    # Exercise the exact script that WebView2 injects on navigation completion.
    page.evaluate(script)
    case, export_data, result = page.evaluate("window.outbox.splice(0)")
    assert result == "LDF-CHECK-OK"
    name, body = case.split("\n", 1)
    assert name.endswith(".json") and json.loads(body)["format"] == "account-level-ldf-1"
    name, body = export_data.split("\n", 1)
    rows = list(csv.DictReader(io.StringIO(body)))
    assert name.endswith(".csv") and rows[-1]["accident_year"] == "Total"
    assert abs(float(rows[-1]["ultimate_loss"]) - 2475815.637341) < 1e-7
    expect(page.locator("#adjusted")).to_have_text("$2,475,816")
    page.evaluate("document.documentElement.dataset.ready='0'")
    page.evaluate(script)
    assert page.evaluate("window.outbox.splice(0)") == ["LDF-CHECK-FAILED"]
    page.evaluate("document.documentElement.dataset.ready='1'")
    print("PASS Embedded Windows startup script, JSON + CSV messages, failure signal and reset")


def upload(page, button, name, data):
    with page.expect_file_chooser() as chooser:
        page.click(button)
    mime = "text/csv" if name.endswith(".csv") else "application/json"
    chooser.value.set_files({"name": name, "mimeType": mime, "buffer": data})


def export(page, button, extension):
    page.click(button)
    name, body = page.evaluate("window.outbox.shift()").split("\n", 1)
    assert name.endswith(extension) and not set('\\/:*?"<>|\r\t') & set(name)
    return body


def check_files(page):
    page.click("#portfolio")
    page.click("#applyBook")
    expect(page.locator("#bookError")).to_be_visible()
    for key in ("book_incurred", "book_reported_counts", "book_open_counts", "book_exposure"):
        page.set_input_files("#" + key, ROOT / "examples" / f"{key}.csv")
    page.click("#applyBook")
    expect(page.locator("#bookDialog")).to_be_hidden()
    raw = (ROOT / "examples" / "account_history.csv").read_text(encoding="utf-8")
    raw = raw.replace("\n", "\r\n").replace("135227.5", '"135,227.50"')
    upload(page, "#import", "Account history.csv", raw.encode("utf-8-sig"))
    page.click("#replace")
    expect(page.locator("#adjusted")).to_have_text("$2,475,816")
    page.fill("#amount", "20")
    page.fill("#accountName", "Réserves / Co.")
    saved = export(page, "#saveCase", ".json")
    assert json.loads(saved)["name"] == "Réserves / Co."
    page.fill("#amount", "-101")
    expect(page.locator("#error")).to_be_visible()
    for key in ("#saveCase", "#export"):
        expect(page.locator(key)).to_be_disabled()
    upload(page, "#openCase", "Saved case.json", saved.encode())
    page.click("#replace")
    expect(page.locator("#adjusted")).to_have_text("$2,495,364")
    expect(page.locator("#accountName")).to_have_value("Réserves / Co.")
    upload(page, "#openCase", "Broken.json", b"{}")
    expect(page.locator("#fileError")).to_be_visible()
    expect(page.locator("#adjusted")).to_have_text("$2,495,364")
    print("PASS Portfolio import, BOM/CRLF CSV, validation, JSON reopen and Unicode")
    page.fill("#amount", "0")  # Trigger replacement confirmation on first scenario.


def check_sparse_portfolio(page):
    # Two portfolio claims at the first age and one at the 10-year endpoint.
    case = json.loads(export(page, "#saveCase", ".json"))
    case.update(
        book={
            "name": "Sparse portfolio",
            "ages": [12, 120],
            "years": [
                dict(year=1, incurred=[500, 1000], reported=[10, 10], open=[1, 1]),
                dict(year=2, incurred=[500], reported=[10], open=[1]),
            ],
        },
        rows=[dict(year=1, age=120, incurred=100, reported=1, open=1)],
        exposure=False,
        rule={"percent": 0},
    )
    upload(page, "#openCase", "Sparse.json", json.dumps(case).encode())
    page.click("#replace")
    expect(page.locator("#adjusted")).to_have_text("$100")
    expect(page.locator("#warnings")).to_be_visible()
    expect(page.locator("#warnings")).to_contain_text("no earlier age to pool with")
    expect(page.locator("#warnings")).to_contain_text("Use affected account LDFs with caution")
    page.click("#portfolio")
    page.fill("#tailCount", "0.95")
    page.click("#applyBook")
    expect(page.locator("#bookError")).to_be_visible()
    page.fill("#tailCount", "1")
    page.fill("#tailIncurred", "1.05")
    page.click("#applyBook")
    saved = export(page, "#saveCase", ".json")
    assert json.loads(saved)["book"]["tail_incurred"] == 1.05
    upload(page, "#openCase", "Tailed.json", saved.encode())
    page.click("#replace")
    rows = list(csv.DictReader(io.StringIO(export(page, "#export", ".csv"))))
    for row in rows:
        assert float(row["incurred_development"]) == 4.5
        assert float(row["open_development"]) == 5
        assert float(row["ultimate_loss"]) == 109.5
        assert float(row["portfolio_loss"]) == 105
        assert row["sparse_method"] == "same_age"
        assert float(row["tail_incurred"]) == 1.05 and float(row["tail_count"]) == 1
    page.fill("#amount", "0")
    print("PASS Sparse support warnings, tail selection, saved settings and CSV allocation")


def check_cases(page, cases):
    with ZipFile(cases) as archive:
        files = [name for name in archive.namelist() if name.endswith(".json")]
        assert len(files) == 4
        for name in files:
            data = archive.read(name)
            case = json.loads(data)
            upload(page, "#openCase", name, data)
            page.click("#replace")
            expect(page.locator("#accountName")).to_have_value(case["name"])
            book = case["book"]
            fit = model.calibrate(book["ages"], [model.PortfolioYear(**r) for r in book["years"]])
            for exposure in (True, False):
                page.set_checked("#exposure", exposure)
                years = [
                    model.AccountYear(**(r if exposure else {**r, "exposure": None}))
                    for r in case["rows"]
                ]
                for pct, age in ((0, 24), (20, 24), (-20, 24), (20, None), (-20, None)):
                    rule = model.ReserveAdjustment(percent=pct, through_age=age)
                    expected = model.estimate(fit, years, reserve_adjustment=rule)
                    page.fill("#cutoff", str(age) if age else "")
                    page.fill("#amount", str(pct))
                    rows = list(csv.DictReader(io.StringIO(export(page, "#export", ".csv"))))
                    assert rows[-1]["accident_year"] == "Total"
                    for row, target in zip(rows, [*expected.rows, expected.totals], strict=True):
                        for key in (
                            "ultimate_loss",
                            "ultimate_count",
                            "portfolio_loss",
                            "reserve_impact",
                        ):
                            diff = abs(float(row[key]) - getattr(target, key))
                            assert diff < 1e-7, (name, exposure, pct, age, key, diff)
            print(f"PASS {name} against Python for 10 settings and all annual and total values")


def check_fallback(page):
    # A fresh local document has no mock bridge and exercises real browser downloads.
    page.goto((DIST / "Account-Level-LDF.html").as_uri())
    assert page.evaluate("window.ldfSelfTest()") == "OK"
    page.fill("#amount", "20")
    with page.expect_download() as saved:
        page.click("#saveCase")
    case = saved.value.path().read_bytes()
    page.click("#reset")
    upload(page, "#openCase", "Reopen.json", case)
    page.click("#replace")
    expect(page.locator("#adjusted")).to_have_text("$2,495,364")
    with page.expect_download() as results:
        page.click("#export")
    rows = list(csv.DictReader(io.StringIO(results.value.path().read_text(encoding="utf-8"))))
    assert abs(float(rows[-1]["ultimate_loss"]) - 2495363.799341) < 1e-7
    print("PASS Offline HTML fallback with browser JSON and CSV downloads")


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--package", type=Path, default=DIST / "Account-Level-LDF-Windows-x64.zip")
    args.add_argument("--cases", type=Path)
    args.add_argument("--channel", default="msedge" if sys.platform == "win32" else "chrome")
    options = args.parse_args()
    html, startup = embedded_documents(options.package)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel=options.channel, headless=True)
        print(platform.system(), options.channel, browser.version, "offline, mock WebView2 bridge")
        page = browser.new_page(offline=True)
        page.set_default_timeout(5000)
        issues = []
        page.on("pageerror", lambda err: issues.append(str(err)))
        page.on(
            "request",
            lambda req: issues.append(req.url) if req.url.startswith(("http:", "https:")) else None,
        )
        page.evaluate("window.outbox=[];window.chrome.webview={postMessage:m=>outbox.push(m)}")
        page.set_content(html)
        check_startup(page, startup)
        for w, h in [(1366, 768), (1093, 614), (1024, 640), (804, 581)]:
            page.set_viewport_size({"width": w, "height": h})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), w
            page.click("#help")
            page.click("#guide button")
            page.click("#details summary")
            page.click("#details summary")
        print("PASS Embedded self-test, controls and page width at four laptop viewport sizes")
        check_files(page)
        check_sparse_portfolio(page)
        if options.cases:
            check_cases(page, options.cases)
        check_fallback(page)
        assert not issues, issues
        print("PASS No uncaught page errors or network requests")
        browser.close()


if __name__ == "__main__":
    main()
