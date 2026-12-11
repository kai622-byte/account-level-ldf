from dataclasses import dataclass
from pathlib import Path

from ldf.features.development import Calibration, calibrate, fit_development
from ldf.features.filings import RealBook, latest_book, read_extracted, stitch
from ldf.features.realbook.tails import DECAY, Tail, tail

PRIMARY = "travelers"
SAME_POOL = "st_paul"
SECOND_CARRIER = "hartford"
CARRIERS = (PRIMARY, SAME_POOL, SECOND_CARRIER)
NAMES = {
    PRIMARY: "Travelers Indemnity",
    SAME_POOL: "St. Paul Fire and Marine",
    SECOND_CARRIER: "Hartford Fire",
}
BASIS = (
    "Schedule P line H, section 1 (other liability, occurrence). Case-incurred is Part 2H less "
    "Part 4H: losses and defense and cost containment expenses in thousands of dollars, net of "
    "reinsurance, at the entity's share of its intercompany pool (25.20% for The Travelers "
    "Indemnity Company, 24.79% for St. Paul Fire and Marine Insurance Company, 41.50% for "
    "Hartford Fire Insurance Company). Counts are Part 5H, direct and assumed, per claim "
    "(Schedule P interrogatory 6). The counts are not on the basis of the amounts: members of "
    "the Travelers pool report losses in proportion to their pool percentages and counts that "
    "are not, and the lead company, The Travelers Indemnity Company, reports about half again "
    "the count its pool share of the other members' counts implies. Loss per count is "
    "therefore a unit of account here, not a severity and not a measure of case reserve "
    "adequacy."
)


@dataclass(frozen=True)
class Fitted:
    real: RealBook
    tail_incurred: Tail
    tail_count: Tail
    calibration: Calibration


def load(data: Path) -> dict[str, RealBook]:
    triangles = read_extracted(data).triangles
    return {carrier: latest_book(triangles, carrier) for carrier in CARRIERS}


def single_statement(data: Path, carrier: str, year: int) -> RealBook:
    return stitch(read_extracted(data).triangles, carrier, statements=(year,))


def tails_of(real: RealBook, rule: str = DECAY) -> tuple[Tail, Tail]:
    development = fit_development(real.book)
    return tail(development.age_to_age, rule), tail(development.count_age_to_age, rule)


def fit(real: RealBook, rule: str = DECAY, closed_load=0.0, late_relativity=1.0) -> Fitted:
    tail_incurred, tail_count = tails_of(real, rule)
    calibration = calibrate(
        real.book,
        tail_incurred=tail_incurred.factor,
        tail_count=tail_count.factor,
        closed_load=closed_load,
        late_relativity=late_relativity,
    )
    return Fitted(real, tail_incurred, tail_count, calibration)
