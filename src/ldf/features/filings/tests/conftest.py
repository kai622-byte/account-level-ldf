from pathlib import Path

import pytest

from ldf.features.filings import combine, parse_statement

FIXTURES = Path(__file__).parent / "fixtures"
PARTS = ("1H", "2H", "3H", "4H", "5H")


@pytest.fixture
def page():
    def read(part: str) -> str:
        return (FIXTURES / f"part{part.lower()}.txt").read_text()

    return read


@pytest.fixture
def pages(page) -> dict[str, str]:
    return {part: page(part) for part in PARTS}


@pytest.fixture
def extracted(pages):
    return combine([parse_statement(pages, "example", 2025, 3)])
