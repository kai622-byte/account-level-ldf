"""Rebuild the portable Python download with only the files it needs."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    sources = {
        "account_level_ldf.py": "src/ldf/account_level_ldf.py",
        "try_example.py": "tools/try_example.py",
        "README.md": "docs/account-level-ldf.md",
        "LICENSE": "LICENSE",
    }
    for name in (
        "account_history",
        "book_exposure",
        "book_incurred",
        "book_open_counts",
        "book_reported_counts",
    ):
        path = f"examples/{name}.csv"
        sources[path] = path
    target = ROOT / "downloads" / "account-level-ldf.zip"
    target.parent.mkdir(exist_ok=True)
    tmp = target.with_suffix(".tmp")
    with ZipFile(tmp, "w") as archive:
        for name, source in sources.items():
            # Avoid local timestamps, file modes and checkout-specific line endings.
            entry = ZipInfo(f"account-level-ldf/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            data = (ROOT / source).read_text(encoding="utf-8").encode("utf-8")
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    tmp.replace(target)


if __name__ == "__main__":
    main()
