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


def test_readme_example_prints_what_it_shows(build, tmp_path, capsys, monkeypatch):
    build.stage(tmp_path)
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "account_level_ldf", raising=False)
    code, expected = build.readme_example()
    exec(code, {})
    assert Path(sys.modules["account_level_ldf"].__file__).is_relative_to(tmp_path)
    monkeypatch.delitem(sys.modules, "account_level_ldf")
    assert capsys.readouterr().out == expected


def test_public_names_exist_and_the_package_needs_nothing_else():
    assert all(hasattr(model, name) for name in model.__all__)
    project = tomllib.loads((ROOT / "package/pyproject.toml").read_text())["project"]
    assert project["dependencies"] == [] and project["requires-python"] == ">=3.10"
