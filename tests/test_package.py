import tomllib

from ldf import account_level_ldf as model
from tools.build_package import ROOT, readme_example, stage


def test_readme_example_prints_what_it_shows(tmp_path, capsys, monkeypatch):
    stage(tmp_path)
    monkeypatch.syspath_prepend(tmp_path)
    code, expected = readme_example()
    exec(code, {})
    assert capsys.readouterr().out == expected


def test_public_names_exist_and_the_package_needs_nothing_else():
    assert all(hasattr(model, name) for name in model.__all__)
    project = tomllib.loads((ROOT / "package/pyproject.toml").read_text())["project"]
    assert project["dependencies"] == [] and project["requires-python"] == ">=3.10"
