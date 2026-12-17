import io

import pandas as pd

from ldf.features.calculator.compute import CalculatorResult
from ldf.shared import AccountRows, BookTriangles


def _triangle(triangle) -> pd.DataFrame:
    frame = pd.DataFrame(triangle.values, columns=[int(a) for a in triangle.ages])
    frame.insert(0, "accident year", triangle.origins)
    return frame


def export_workbook(result: CalculatorResult, book: BookTriangles, account: AccountRows) -> bytes:
    sheets = {
        "portfolio incurred": _triangle(book.incurred),
        "portfolio open counts": _triangle(book.open_counts),
        "portfolio reported counts": _triangle(book.reported_counts),
    }
    if book.exposure is not None:
        sheets["portfolio exposure"] = pd.DataFrame(
            {"accident year": book.origins, "exposure": book.exposure}
        )
    sheets["account rows"] = pd.DataFrame(
        {
            "accident year": account.origin,
            "age": account.age,
            "reported incurred": account.incurred,
            "reported count": account.reported,
            "open count": account.open,
            **({"exposure": account.exposure} if account.exposure is not None else {}),
            **({"case reserve": account.case_reserve} if account.case_reserve is not None else {}),
        }
    )
    sheets["calibration"] = result.calibration
    if not result.interpolation.empty:
        sheets["interpolated links"] = result.interpolation
    sheets["latest diagonal"] = result.diagonal
    sheets["results"] = result.rows
    sheets["totals"] = result.totals.rename("value").rename_axis("item").reset_index()
    sheets["estimator"] = pd.DataFrame(
        {
            "item": ["estimator in force", "mode", "open-claim adjustment qualified"],
            "value": [result.estimator, result.mode, result.adjustment_qualified],
        }
    )
    sheets["assumptions"] = result.assumptions
    sheets["warnings"] = pd.DataFrame({"warning": list(result.warnings)})
    sheets["limitations"] = pd.DataFrame({"limitation": list(result.limitations)})
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
    return buffer.getvalue()
