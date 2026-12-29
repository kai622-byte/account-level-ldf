"""Verify the distributed simulator against its sources, independent of ZIP compression."""

from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = ROOT / "downloads"
SOURCE = ROOT / "simulator"
PAGE = DOWNLOADS / "ldf-simulator.html"


def test_download_matches_sources_and_contains_both_calculators(monkeypatch):
    monkeypatch.syspath_prepend(ROOT)
    from tools.build_simulator import assemble

    page = PAGE.read_text(encoding="utf-8")
    assert page == assemble(), "Rebuild downloads with python tools/build_simulator.py"
    assert (ROOT / "desktop/engine.js").read_text(encoding="utf-8") in page
    standalone = (DOWNLOADS / "ldf-only-calculator.html").read_text(encoding="utf-8")
    engine = standalone.split("/*calc-start*/")[1].split("/*calc-end*/")[0]
    assert engine in page


def test_zip_has_exact_page_launcher_and_templates():
    files = {
        PAGE.name: PAGE,
        "start.py": SOURCE / "start.py",
        "README.md": SOURCE / "README.md",
        "LICENSE": ROOT / "LICENSE",
    }
    for name in ("ldf.csv", "ldf-account.csv", "ldf-by-age.csv"):
        files["templates/" + name] = SOURCE / name
    for name in (
        "account_history.csv",
        "book_exposure.csv",
        "book_incurred.csv",
        "book_open_counts.csv",
        "book_reported_counts.csv",
    ):
        files["templates/" + name] = ROOT / "examples" / name
    with ZipFile(DOWNLOADS / "ldf-simulator.zip") as archive:
        assert sorted(archive.namelist()) == sorted("ldf-simulator/" + name for name in files)
        for name, source in files.items():
            expected = source.read_text(encoding="utf-8").encode()
            assert archive.read("ldf-simulator/" + name) == expected, name


def test_only_the_served_page_enables_the_local_connector(monkeypatch):
    monkeypatch.syspath_prepend(ROOT)
    from simulator.start import Server

    offline = PAGE.read_text(encoding="utf-8")
    assert "connect-src 'none';" in offline and "const LOCAL_BRIDGE = false;" in offline
    with Server(offline) as server:
        served = server.page.decode()
    assert "connect-src 'self';" in served and "const LOCAL_BRIDGE = true;" in served
    assert (
        served.replace("connect-src 'self'", "connect-src 'none'").replace(
            "const LOCAL_BRIDGE = true;", "const LOCAL_BRIDGE = false;"
        )
        == offline
    )
