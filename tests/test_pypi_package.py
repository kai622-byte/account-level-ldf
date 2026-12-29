import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from ldf import account_level_ldf as model

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def build(monkeypatch):
    monkeypatch.syspath_prepend(ROOT / "tools")
    import build_package

    return build_package


def test_readme_examples_print_what_they_show(build, tmp_path):
    build.stage(tmp_path)
    for code, expected in build.readme_examples():
        command = [sys.executable, "-E", "-S", "-c", code]
        assert subprocess.check_output(command, cwd=tmp_path, text=True) == expected


def test_ldf_only_files_match_the_downloads(build, tmp_path):
    build.stage(tmp_path)
    for name in ("ldf_only.py", "ldf-only-calculator.html"):
        staged = tmp_path / "account_level_ldf" / name
        assert staged.read_bytes() == (ROOT / "downloads" / name).read_bytes()


def test_launcher_opens_local_html_or_prints_its_path(build, tmp_path):
    build.stage(tmp_path)
    page = tmp_path / "account_level_ldf" / "ldf-only-calculator.html"
    command = [sys.executable, "-E", "-S", "-m", "account_level_ldf"]
    # Keep both invocations offline and fail if --path also launches the browser.
    (tmp_path / "webbrowser.py").write_text("def open(url):\n    print(url)\n    return True\n")
    assert subprocess.check_output(command, cwd=tmp_path, text=True).strip() == page.as_uri()
    output = subprocess.check_output([*command, "--path"], cwd=tmp_path, text=True)
    assert Path(output.strip()) == page


def test_public_names_exist_and_the_package_needs_nothing_else():
    assert all(hasattr(model, name) for name in model.__all__)
    project = tomllib.loads((ROOT / "package/pyproject.toml").read_text())["project"]
    assert project["dependencies"] == [] and project["requires-python"] == ">=3.10"
