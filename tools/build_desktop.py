"""Build the single-file offline calculator shared by both desktop hosts."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "desktop"
SAMPLES = (
    "account_history",
    "book_incurred",
    "book_reported_counts",
    "book_open_counts",
    "book_exposure",
)


def assemble() -> str:
    samples = {
        key: (ROOT / "examples" / f"{key}.csv").read_text(encoding="utf-8") for key in SAMPLES
    }
    data = json.dumps(samples, ensure_ascii=True).replace("<", r"\u003c")
    script = "\n".join(
        [
            f"const SAMPLE = {data};",
            (SOURCE / "engine.js").read_text(encoding="utf-8"),
            (SOURCE / "app.js").read_text(encoding="utf-8"),
        ]
    )
    if "</script" in script.lower():
        raise ValueError("A script contains an unescaped closing tag")
    html = (SOURCE / "index.html").read_text(encoding="utf-8")
    style = (SOURCE / "style.css").read_text(encoding="utf-8")
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    return (
        html.replace("/* STYLES */", style)
        .replace("/* SCRIPT */", script)
        .replace("<!-- LICENSE -->", f"<!--\n{license_text}-->")
    )


if __name__ == "__main__":
    output = ROOT / "dist" / "Account-Level-LDF.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(assemble(), encoding="utf-8")
    print(f"{output} ({output.stat().st_size:,} bytes)")
