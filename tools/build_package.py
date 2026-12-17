"""Build the PyPI files from the portable module, then run the README example on each."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist" / "pypi"


def readme_example() -> tuple[str, str]:
    text = (ROOT / "package" / "README.md").read_text(encoding="utf-8")
    code = re.search(r"```python\n(.*?)```", text, re.S)
    output = re.search(r"```text\n(.*?)```", text, re.S)
    return code[1], output[1]


def stage(folder: Path) -> None:
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(ROOT / "package" / name, folder)
    shutil.copy(ROOT / "LICENSE", folder)
    module = folder / "account_level_ldf"
    module.mkdir()
    shutil.copy(ROOT / "src" / "ldf" / "account_level_ldf.py", module / "__init__.py")
    (module / "py.typed").touch()


def check(artifact: Path, python: str) -> None:
    code, expected = readme_example()
    run = ["uv", "run", "--no-project", "--isolated", "--no-cache", "--python", python]
    with tempfile.TemporaryDirectory() as folder:
        got = subprocess.run(
            [*run, "--with", str(artifact), "python", "-c", code],
            cwd=folder,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    if got != expected:
        raise SystemExit(f"{artifact.name} on {python} does not match the README:\n{got}")
    print(f"PASS {artifact.name} installs and matches the README on Python {python}")


def main() -> None:
    shutil.rmtree(OUTPUT, ignore_errors=True)
    with tempfile.TemporaryDirectory() as folder:
        stage(Path(folder))
        subprocess.run(["uv", "build", folder, "--out-dir", str(OUTPUT)], check=True)
    artifacts = [*OUTPUT.glob("*.whl"), *OUTPUT.glob("*.tar.gz")]
    subprocess.run(["uvx", "twine", "check", "--strict", *map(str, artifacts)], check=True)
    for artifact in artifacts:
        for python in ("3.10", "3.15"):
            check(artifact, python)


if __name__ == "__main__":
    main()
