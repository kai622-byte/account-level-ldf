# /// script
# requires-python = ">=3.10"
# dependencies = ["ziglang==0.13.0", "pefile==2024.8.26"]
# ///
"""Cross-build the Windows desktop package from the self-contained HTML."""

import argparse
import hashlib
import os
import struct
import subprocess
import sys
import urllib.request
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pefile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[1]
DIST = ROOT / "dist"
BUILD = DIST / "windows-build"
SDK_VERSION = "1.0.4402.50"
SDK_URL = (
    f"https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{SDK_VERSION}/"
    f"microsoft.web.webview2.{SDK_VERSION}.nupkg"
)
SDK_DIGEST = "ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b"


def unpack_sdk(output: Path) -> bytes:
    """Verify the pinned NuGet package before extracting only the host's inputs."""
    sdk = BUILD / "webview2.zip"
    if not sdk.exists():
        with urllib.request.urlopen(SDK_URL, timeout=90) as response:
            package = response.read()
        if hashlib.sha256(package).hexdigest() != SDK_DIGEST:
            raise ValueError("Downloaded WebView2 SDK checksum mismatch")
        sdk.write_bytes(package)
    if hashlib.sha256(sdk.read_bytes()).hexdigest() != SDK_DIGEST:
        raise ValueError(f"WebView2 SDK checksum mismatch. Remove {sdk} and rebuild.")
    with ZipFile(sdk) as archive:
        (BUILD / "WebView2.h").write_bytes(archive.read("build/native/include/WebView2.h"))
        loader = archive.read("build/native/x64/WebView2Loader.dll")
        (output / "WebView2Loader.dll").write_bytes(loader)
        for name in ("LICENSE.txt", "NOTICE.txt"):
            (output / f"WebView2-{name}").write_bytes(archive.read(name))
    digest = hashlib.sha256(loader).digest()
    (BUILD / "loader_digest.h").write_text(
        f"constexpr DWORD loaderSize = {len(loader)};\n"
        f"constexpr BYTE loaderHash[32] = {{{','.join(map(str, digest))}}};\n",
        encoding="ascii",
    )
    return digest


def resource(kind: int, number: int, data: bytes) -> bytes:
    """One DWORD-aligned Windows .res record with ordinal type and ID."""
    flags = 0x1030 if kind else 0
    header = struct.pack(
        "<IIHHHHIHHII", len(data), 32, 0xFFFF, kind, 0xFFFF, number, 0, flags, 0, 0, 0
    )
    return header + data + bytes(-len(data) % 4)


def embed(html: Path) -> dict[int, bytes]:
    """Build a standard Win32 .res without requiring a Windows SDK on the build host."""
    document = html.read_bytes().decode("utf-8")
    for required in (
        "Content-Security-Policy",
        "default-src 'none'",
        "connect-src 'none'",
        "ldfSelfTest",
    ):
        if required not in document:
            raise ValueError(f"Input HTML missing {required!r}")
    page = (document + "\0").encode("utf-16-le")
    if "\0" in document or len(page) >= 2 * 1024 * 1024:
        raise ValueError("Expected a NUL-free, self-contained calculator smaller than 2 MiB")
    # Group icons differ from an ICO file only by using a resource ID in place of an offset.
    icon = (SOURCE / "Account-Level-LDF.ico").read_bytes()
    count = struct.unpack_from("<H", icon, 4)[0]
    startup = (SOURCE / "startup.js").read_text(encoding="utf-8")
    documents = {1: page, 2: (startup + "\0").encode("utf-16-le")}
    records = [resource(0, 0, b"")]
    records.extend(resource(10, key, value) for key, value in documents.items())
    group = bytearray(icon[:6])
    for i in range(count):
        offset = 6 + 16 * i
        size, start = struct.unpack_from("<II", icon, offset + 8)
        records.append(resource(3, i + 1, icon[start : start + size]))
        group.extend(icon[offset : offset + 12] + struct.pack("<H", i + 1))
    records.append(resource(14, 1, group))
    records.append(resource(24, 1, (SOURCE / "Account-Level-LDF.manifest").read_bytes()))
    (BUILD / "application.res").write_bytes(b"".join(records))
    return documents


def compile_host(executable: Path) -> None:
    def cc(*args: str) -> None:
        subprocess.run(
            [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-windows-gnu", "-Os", *args],
            cwd=BUILD,
            env=dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(BUILD / "cache")),
            check=True,
        )

    # The host uses COM with no C++ standard library or compiler runtime DLLs.
    cc(
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fms-extensions",
        "-fno-rtti",
        "-fno-exceptions",
        "-I.",
        "-c",
        str(SOURCE / "main.cpp"),
        "-o",
        "main.o",
    )
    cc(
        "-municode",
        "-Wl,--subsystem,windows",
        "-s",
        "main.o",
        "application.res",
        "-luser32",
        "-lshell32",
        "-lole32",
        "-lshlwapi",
        "-lcrypt32",
        "-luuid",
        "-o",
        str(executable),
    )


def verify(executable: Path, documents: dict[int, bytes], digest: bytes) -> None:
    with pefile.PE(str(executable)) as pe:
        if pe.FILE_HEADER.Machine != 0x8664 or pe.OPTIONAL_HEADER.Subsystem != 2:
            raise ValueError("Expected a Windows x64 GUI executable")
        imports = {entry.dll.decode().lower() for entry in pe.DIRECTORY_ENTRY_IMPORT}
        allowed = {
            "kernel32.dll",
            "shell32.dll",
            "user32.dll",
            "comdlg32.dll",
            "ole32.dll",
            "shlwapi.dll",
            "crypt32.dll",
        }
        for name in imports - allowed:
            if not name.startswith("api-ms-win-crt-"):
                raise ValueError(f"Unexpected runtime dependency {name}")
        resources = {
            entry.id: entry.directory.entries for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries
        }
        if not {3, 10, 14, 24} <= resources.keys():
            raise ValueError("Missing icon, document or manifest")
        embedded = {}
        for entry in resources[10]:
            data = entry.directory.entries[0].data.struct
            embedded[entry.id] = pe.get_data(data.OffsetToData, data.Size)
        if embedded != documents or digest not in executable.read_bytes():
            raise ValueError("Embedded document, Windows check or loader fingerprint mismatch")
    with pefile.PE(str(executable.with_name("WebView2Loader.dll"))) as dll:
        exports = {symbol.name for symbol in dll.DIRECTORY_ENTRY_EXPORT.symbols}
        if (
            dll.FILE_HEADER.Machine != 0x8664
            or not dll.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size
            or b"CreateCoreWebView2EnvironmentWithOptions" not in exports
        ):
            raise ValueError("Expected the Microsoft x64 loader with a certificate table")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=DIST / "Account-Level-LDF.html")
    parser.add_argument("--output", type=Path, default=DIST / "Account-Level-LDF-Windows-x64")
    options = parser.parse_args()
    output = options.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    documents = embed(options.html)
    digest = unpack_sdk(output)
    executable = output / "Account-Level-LDF.exe"
    compile_host(executable)
    verify(executable, documents, digest)
    (output / "Account-Level-LDF.html").write_bytes(options.html.read_bytes())
    guide = (SOURCE / "START-HERE.txt").read_text(encoding="utf-8")
    (output / "START-HERE.txt").write_text(guide, encoding="utf-8", newline="\r\n")
    (output / "LICENSE.txt").write_bytes((ROOT / "LICENSE").read_bytes())
    files = (
        "Account-Level-LDF.exe",
        "WebView2Loader.dll",
        "Account-Level-LDF.html",
        "START-HERE.txt",
        "LICENSE.txt",
        "WebView2-LICENSE.txt",
        "WebView2-NOTICE.txt",
    )
    package = output.with_suffix(".zip")
    with ZipFile(package, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name in files:
            archive.write(output / name, name)
    with ZipFile(package) as archive:
        if archive.testzip() or any(
            archive.read(name) != (output / name).read_bytes() for name in files
        ):
            raise ValueError("Packaged file verification failed")
    print(
        f"Verified x64 GUI, HTML, startup test, icons, manifest and WebView2 {SDK_VERSION} loader"
    )
    print(f"{executable} ({executable.stat().st_size:,} bytes)")
    print(f"{package} ({package.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
