"""Open the bundled LDF-only calculator in the default browser."""

import argparse
import webbrowser
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", action="store_true", help="Print the HTML file path and exit.")
    args = parser.parse_args()
    page = Path(__file__).resolve().with_name("ldf-only-calculator.html")
    if not page.is_file():
        parser.error(f"Missing calculator file: {page}")
    if args.path:
        print(page)
    elif not webbrowser.open(page.as_uri()):
        raise SystemExit(f"Could not start a browser. Open this file manually: {page}")


if __name__ == "__main__":
    main()
