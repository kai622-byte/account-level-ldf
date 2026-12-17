#!/bin/bash
# Build a universal, ad-hoc signed macOS package from the shared offline UI.
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$src/../.." && pwd)"
html="${1:-$root/dist/Account-Level-LDF.html}"
out="${2:-$root/dist}"
if [[ ! -s "$html" ]]; then
    echo "Missing $html. Build the offline HTML first." >&2
    exit 1
fi

mkdir -p "$out"
stage="$(mktemp -d "$out/.mac-build.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
app="Account-Level LDF Calculator.app"
zip="Account-Level-LDF-macOS.zip"
bundle="$stage/$app"
exe="$bundle/Contents/MacOS/AccountLevelLDF"
resources="$bundle/Contents/Resources"
mkdir -p "$resources" "$bundle/Contents/MacOS" "$stage/AccountLevelLDF.iconset"
cp "$html" "$resources/calculator.html"
cp "$root/LICENSE" "$resources/LICENSE"
cp "$src/Info.plist" "$bundle/Contents/Info.plist"
plutil -lint "$bundle/Contents/Info.plist"
minimum="$(plutil -extract LSMinimumSystemVersion raw "$src/Info.plist")"

# Use the ordinary compiler cache unless a build environment has supplied one.
xcrun swift "$src/icon.swift" "$stage/AccountLevelLDF.iconset"
iconutil -c icns "$stage/AccountLevelLDF.iconset" -o "$resources/AccountLevelLDF.icns"
for arch in arm64 x86_64; do
    xcrun swiftc -parse-as-library -Osize -target "$arch-apple-macos$minimum" \
        -framework AppKit -framework WebKit "$src/main.swift" -o "$stage/$arch"
done
xcrun lipo -create "$stage/arm64" "$stage/x86_64" -output "$exe"
xcrun lipo "$exe" -verify_arch arm64
xcrun lipo "$exe" -verify_arch x86_64
codesign --force --sign - --timestamp=none --options runtime "$bundle"
codesign --verify --strict --all-architectures "$bundle"
"$exe" --self-test
ditto -c -k --keepParent --norsrc --noextattr "$bundle" "$stage/$zip"

# Only replace an earlier build of this application after the new one passed.
if [[ -e "$out/$app" ]]; then
    id="$(plutil -extract CFBundleIdentifier raw "$out/$app/Contents/Info.plist")"
    if [[ "$id" != "$(plutil -extract CFBundleIdentifier raw "$src/Info.plist")" ]]; then
        echo "Another app already occupies $out/$app." >&2
        exit 1
    fi
    mv "$out/$app" "$stage/previous.app"
fi
mv "$bundle" "$out/$app"
mv -f "$stage/$zip" "$out/$zip"
du -sh "$out/$app" "$out/$zip"
