import argparse
from pathlib import Path

import pandas as pd

from ldf.features.filings.extract import (
    Extracted,
    ManifestError,
    combine,
    extract_all,
    parse_statement,
    read_extracted,
    read_manifest,
    write_extracted,
)
from ldf.features.filings.parse import PRIOR, ParseError
from ldf.features.filings.report import reconciliation_text
from ldf.features.filings.stitch import RealBook, StitchError, stitch, triangle_frame, write_book
from ldf.features.filings.validate import (
    ValidationError,
    pool_members,
    pooling_percentage,
    require_pass,
    validate,
)

__all__ = [
    "PRIOR",
    "Extracted",
    "ManifestError",
    "ParseError",
    "RealBook",
    "StitchError",
    "ValidationError",
    "combine",
    "extract_all",
    "latest_book",
    "main",
    "parse_statement",
    "pool_members",
    "pooling_percentage",
    "read_extracted",
    "read_manifest",
    "reconciliation_text",
    "require_pass",
    "stitch",
    "triangle_frame",
    "validate",
    "write_book",
    "write_extracted",
]

BOOKS = {"travelers": (2022,), "st_paul": (2022,), "hartford": ()}


def latest_book(triangles: pd.DataFrame, carrier: str) -> RealBook:
    years = sorted(triangles.loc[triangles["carrier"] == carrier, "statement_year"].unique())
    consecutive = [years[-1]]
    for year in reversed(years[:-1]):
        if year != consecutive[0] - 1:
            break
        consecutive.insert(0, year)
    return stitch(triangles, carrier, statements=tuple(int(y) for y in consecutive))


def _validate(data: Path, out: Path | None) -> pd.DataFrame:
    extracted = read_extracted(data)
    discounts = Path(data).parent / "tabular_discount.csv"
    manifest = Path(data).parent / "manifest.csv"
    table = validate(extracted, pd.read_csv(discounts) if discounts.exists() else None)
    text = reconciliation_text(
        table, extracted, read_manifest(manifest) if manifest.exists() else None
    )
    print(text)
    if out is not None:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text)
    require_pass(table)
    return table


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="ldf-filings")
    commands = parser.add_subparsers(dest="command", required=True)
    extract = commands.add_parser("extract")
    extract.add_argument("--manifest", type=Path, required=True)
    extract.add_argument("--raw", type=Path, required=True)
    extract.add_argument("--out", type=Path, required=True)
    check = commands.add_parser("validate")
    check.add_argument("--data", type=Path, required=True)
    check.add_argument("--out", type=Path)
    books = commands.add_parser("stitch")
    books.add_argument("--data", type=Path, required=True)
    books.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "extract":
        extracted = extract_all(read_manifest(args.manifest), args.raw)
        paths = write_extracted(extracted, args.out)
        print("wrote", ", ".join(str(p) for p in paths.values()))
    elif args.command == "validate":
        _validate(args.data, args.out)
    else:
        extracted = read_extracted(args.data)
        written = []
        for carrier, earlier in BOOKS.items():
            written += write_book(latest_book(extracted.triangles, carrier), args.out)
            for as_of in earlier:
                known = stitch(extracted.triangles, carrier, statements=(as_of,))
                written += write_book(known, args.out)
        print(f"wrote {len(written)} files to {args.out}")
