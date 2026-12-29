"""Package both calculators and verify each installed distribution."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist" / "pypi"


def readme_examples() -> list[tuple[str, str]]:
    text = (ROOT / "package" / "README.md").read_text(encoding="utf-8")
    examples = re.findall(r"```python\n([^`]*)```\s*```text\n([^`]*)```", text)
    if len(examples) < 2:
        raise ValueError("Expected runnable README examples for both calculators")
    return examples


def stage(folder: Path) -> None:
    for name in ("pyproject.toml", "README.md"):
        shutil.copy(ROOT / "package" / name, folder)
    shutil.copy(ROOT / "LICENSE", folder)
    module = folder / "account_level_ldf"
    module.mkdir()
    shutil.copy(ROOT / "src" / "ldf" / "account_level_ldf.py", module / "__init__.py")
    shutil.copy(ROOT / "package" / "__main__.py", module)
    shutil.copy(ROOT / "downloads" / "ldf_only.py", module)
    shutil.copy(ROOT / "downloads" / "ldf-only-calculator.html", module)
    (module / "py.typed").touch()


def check(artifact: Path, python: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        env = Path(folder) / "venv"
        exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(["uv", "venv", "--no-project", "--python", python, env], check=True)
        subprocess.run(
            ["uv", "pip", "install", "--no-cache", "--python", exe, artifact], check=True
        )
        for code, expected in readme_examples():
            got = subprocess.check_output([exe, "-I", "-c", code], text=True)
            if got != expected:
                raise SystemExit(f"{artifact.name} on {python} does not match the README:\n{got}")
        path = subprocess.check_output([exe, "-I", "-m", "account_level_ldf", "--path"], text=True)
        download = ROOT / "downloads" / "ldf-only-calculator.html"
        if Path(path.strip()).read_bytes() != download.read_bytes():
            raise SystemExit(f"{artifact.name} contains a different offline calculator")
    print(f"PASS {artifact.name} on Python {python}: both examples and the offline calculator")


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
