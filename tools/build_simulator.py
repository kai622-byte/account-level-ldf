"""Assemble the offline simulation page and optional local explanation launcher."""

import json
import runpy
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "simulator"
DOWNLOADS = ROOT / "downloads"
TRIANGLES = {
    "incurred": "book_incurred.csv",
    "reported": "book_reported_counts.csv",
    "open": "book_open_counts.csv",
    "exposure": "book_exposure.csv",
    "account": "account_history.csv",
}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def assemble() -> str:
    sample = {
        "ldf": {"ldf": read(SOURCE / "ldf.csv")},
        "schedule": read(SOURCE / "ldf-by-age.csv"),
        "scheduleAccount": read(SOURCE / "ldf-account.csv"),
        "triangle": {k: read(ROOT / "examples" / v) for k, v in TRIANGLES.items()},
    }
    # Reuse the exact standalone calculator implementations, including their warnings.
    calculator = read(DOWNLOADS / "ldf-only-calculator.html")
    engine = calculator.split("/*calc-start*/")[1].split("/*calc-end*/")[0]
    prompt = runpy.run_path(str(SOURCE / "start.py"))["PROMPT"]
    script = "\n".join(
        [
            "const SAMPLE = " + json.dumps(sample).replace("<", r"\u003c") + ";",
            "const PROMPT = " + json.dumps(prompt) + ";",
            read(ROOT / "desktop" / "engine.js"),
            engine,
            *(
                read(SOURCE / name)
                for name in ("inputs.js", "simulation.js", "results.js", "app.js")
            ),
        ]
    )
    if "</script" in script.lower():
        raise ValueError("Escape embedded closing script tags.")
    return (
        read(SOURCE / "index.html")
        .replace("<!-- LICENSE -->", "<!--\n" + read(ROOT / "LICENSE") + "-->")
        .replace("/* STYLE */", read(SOURCE / "style.css"))
        .replace("/* SCRIPT */", script)
    )


def build(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    html = assemble()
    (target / "ldf-simulator.html").write_bytes(html.encode())
    files = {
        "ldf-simulator.html": html,
        "start.py": read(SOURCE / "start.py"),
        "README.md": read(SOURCE / "README.md"),
        "LICENSE": read(ROOT / "LICENSE"),
    }
    for path in [
        *(SOURCE / f for f in ("ldf-account.csv", "ldf-by-age.csv", "ldf.csv")),
        *(ROOT / "examples" / f for f in TRIANGLES.values()),
    ]:
        files["templates/" + path.name] = read(path)
    with ZipFile(target / "ldf-simulator.zip", "w") as archive:
        for name, text in files.items():
            entry = ZipInfo("ldf-simulator/" + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, text.encode(), compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    build(DOWNLOADS)
