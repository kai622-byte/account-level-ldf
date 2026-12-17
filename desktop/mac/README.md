# Account-Level LDF Calculator for Mac

On macOS 14 Sonoma or later, open **Account-Level-LDF-macOS.zip** in Finder and double-click **Account-Level LDF Calculator**. The same app works on Intel and Apple silicon. It uses AppKit and the Mac's built-in WebKit. No Python installation, terminal, separate browser or server is needed to use the calculator.

The local build has an ad hoc code signature and has not been notarized by Apple. If your organization blocks it, ask IT for an approved, signed build.

Use **Guide** for a walkthrough. All changes are held in memory. Choose **Save case** before closing to preserve your inputs, portfolio and adjustment settings. Case and results files contain plain text. Save them in an approved location.

| File command | Shortcut | Action |
| --- | --- | --- |
| Open Case | ⌘O | Choose a previously saved JSON case |
| Save Case | ⌘S | Choose where to save the current case as JSON |
| Import CSV | ⌘I | Read account data from a CSV |
| Export CSV | ⌘E | Save spreadsheet-ready results |

## Build and check

With Apple's command line developer tools installed, generate the shared offline HTML first. From the project root, run the following command in a logged-in macOS desktop session.

```sh
bash desktop/mac/build.sh
```

The script bundles `dist/Account-Level-LDF.html` and the project license, compiles both architectures and verifies the signature. It starts a hidden WebKit window and runs the calculator's self-test before creating `dist/Account-Level LDF Calculator.app` and `dist/Account-Level-LDF-macOS.zip`. The test does not show file dialogs or save a case.

To repeat just the native self-test, run

```sh
"dist/Account-Level LDF Calculator.app/Contents/MacOS/AccountLevelLDF" --self-test
```
