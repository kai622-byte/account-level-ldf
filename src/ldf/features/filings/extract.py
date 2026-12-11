import hashlib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ldf.features.filings.parse import (
    LINE_OF_BUSINESS,
    ParseError,
    parse_part1,
    parse_part5,
    parse_triangle_part,
    statement_header,
)

PAGE_TITLES = {
    "1H": f"SCHEDULE P - PART 1H - SECTION 1 - {LINE_OF_BUSINESS}",
    "2H": f"SCHEDULE P - PART 2H - SECTION 1 - {LINE_OF_BUSINESS}",
    "3H": f"SCHEDULE P - PART 3H - SECTION 1 - {LINE_OF_BUSINESS}",
    "4H": f"SCHEDULE P - PART 4H - SECTION 1 - {LINE_OF_BUSINESS}",
    "5H": f"SCHEDULE P - PART 5H - {LINE_OF_BUSINESS}",
}
MANIFEST_COLUMNS = (
    "carrier",
    "entity",
    "naic_code",
    "pool",
    "pool_percentage",
    "statement_year",
    "file",
    "sha256",
    "source_url",
    "page_1h",
    "page_2h",
    "page_3h",
    "page_4h",
    "page_5h",
)
KEYS = ["carrier", "statement_year"]


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class Extracted:
    columns: pd.DataFrame
    triangles: pd.DataFrame


def read_manifest(path: Path) -> pd.DataFrame:
    manifest = pd.read_csv(path, dtype={"sha256": str, "naic_code": str})
    missing = [c for c in MANIFEST_COLUMNS if c not in manifest.columns]
    if missing:
        raise ManifestError(f"the manifest has no column {missing[0]!r}")
    return manifest


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def has_title(text: str, title: str) -> bool:
    return any(line.strip().upper().startswith(title) for line in text.splitlines())


def page_text(reader, page: int) -> str:
    return reader.pages[page - 1].extract_text() or ""


def parse_statement(
    texts: dict[str, str], carrier: str, statement_year: int, n_years: int = 10
) -> Extracted:
    for part, text in texts.items():
        year, _ = statement_header(text)
        if year != statement_year:
            raise ParseError(f"part {part} page is from the {year} statement")
        if not has_title(text, PAGE_TITLES[part]):
            raise ParseError(f"the page given for part {part} does not hold {PAGE_TITLES[part]!r}")
    columns = [parse_part1(texts["1H"], statement_year, n_years)]
    triangles = []
    for part in ("2H", "3H", "4H"):
        triangle, extra = parse_triangle_part(texts[part], part, statement_year, n_years)
        triangles.append(triangle)
        if len(extra):
            columns.append(extra)
    triangles.append(parse_part5(texts["5H"], statement_year, n_years))

    def keyed(frames: list[pd.DataFrame]) -> pd.DataFrame:
        frame = pd.concat(frames, ignore_index=True)
        frame.insert(0, "statement_year", statement_year)
        frame.insert(0, "carrier", carrier)
        return frame

    return Extracted(columns=keyed(columns), triangles=keyed(triangles))


def extract_pdf(path: Path, row: pd.Series) -> Extracted:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    texts = {part: page_text(reader, int(row[f"page_{part.lower()}"])) for part in PAGE_TITLES}
    return parse_statement(texts, row["carrier"], int(row["statement_year"]))


def extract_all(manifest: pd.DataFrame, raw: Path) -> Extracted:
    parts = []
    for _, row in manifest.iterrows():
        path = Path(raw) / row["file"]
        if not path.exists():
            raise ManifestError(f"{path} is missing; download it from {row['source_url']}")
        found = sha256(path)
        if found != row["sha256"]:
            raise ManifestError(f"{path} has SHA-256 {found}, the manifest records {row['sha256']}")
        parts.append(extract_pdf(path, row))
    return combine(parts)


def combine(parts: list[Extracted]) -> Extracted:
    columns = pd.concat([p.columns for p in parts], ignore_index=True)
    triangles = pd.concat([p.triangles for p in parts], ignore_index=True)
    triangles["development_year"] = [
        "" if a == "Prior" else int(v) - int(a) + 1
        for a, v in zip(triangles["accident_year"], triangles["valuation_year"], strict=True)
    ]
    return Extracted(columns=columns, triangles=triangles)


def write_extracted(extracted: Extracted, out: Path) -> dict[str, Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        "columns": out / "schedule_p_columns.csv",
        "triangles": out / "schedule_p_triangles.csv",
    }
    extracted.columns.to_csv(paths["columns"], index=False)
    extracted.triangles.to_csv(paths["triangles"], index=False)
    return paths


def read_extracted(data: Path) -> Extracted:
    data = Path(data)
    text = {"accident_year": str}
    return Extracted(
        columns=pd.read_csv(data / "schedule_p_columns.csv", dtype=text),
        triangles=pd.read_csv(data / "schedule_p_triangles.csv", dtype=text),
    )
