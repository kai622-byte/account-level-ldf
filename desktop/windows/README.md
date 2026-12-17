# Account-Level LDF Calculator for Windows

## Run the laptop check

Use an x64 Windows 10 (version 1607 or later) or Windows 11 laptop with a current [Microsoft Edge WebView2 Runtime](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution). The minimum Windows API version comes from [the DPI functions](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getdpiforwindow). Use the software versions approved by your organization.

1. In File Explorer, right-click **Account-Level-LDF-Windows-x64.zip** and choose **Extract All**.
2. In the extracted folder, double-click **Account-Level-LDF.exe**. Leave **WebView2Loader.dll** beside the application. No terminal, installation or account data is needed for the check.
3. Look for **Account-Level LDF Calculator - Windows check passed** in the title bar and **$2,475,816** on the example. Allow up to 30 seconds for startup.
4. Enter **20** in **Change (%)** with **Through age** set to **24**. Confirm the adjusted ultimate becomes **$2,495,364**.
5. To check the native dialogs, select **Save case** and save a new JSON file. Use **Reset to zero**, then **Open case** and choose the saved file. Confirm that the adjusted ultimate returns to **$2,495,364**. Use **Export CSV** and check the total in the ultimate_loss column. The exported value retains decimal precision.

The executable is unsigned. If Windows or your employer blocks it, follow your organization's IT policy. When permitted, the included **Account-Level-LDF.html** works offline in a modern browser. It runs independently of the Windows host, so a successful browser test does not establish that the Windows executable works.

### Reading the result

| Code | What to check |
| --- | --- |
| 1 | Extract the whole ZIP to a short local path. Keep the original loader DLL in that folder. |
| 2 | Check the WebView2 Runtime and access to the local application data folder with IT. |
| 3 | Calculator initialization, example calculation or communication with the Windows application failed. Record the message. |
| 4 | The app could not write and read a temporary sample file. Check access to the Windows temporary folder and available space. |
| 5 | The check timed out after 30 seconds. Record whether a second launch also times out. |

A Windows policy or an unsupported platform may stop the program before it can display a code. Record the exact message if that happens.

## What the automatic check covers

At launch, before the calculator accepts input, WebView2 runs the included example. The test exercises reserve changes, intermediate ages, totals, validation, exposure handling, CSV parsing and a JSON round trip. The actual Save case and Export CSV buttons send the restored sample to the Windows host. The host checks the message order, validates the file types, writes the sample contents as UTF-8 to temporary files, reads the bytes back, and closes those files with automatic deletion. This test deliberately leaves file selection to the user. Steps 4 and 5 above check the actual destination folder and dialogs.

WebView2 stores its profile under `%LOCALAPPDATA%\Account-Level LDF Calculator\WebView2`. The calculator runs without a server or Python. It blocks external navigation, popups and HTTP requests from the calculator document. Windows and WebView2 retain their own update and diagnostic settings.

After startup, exports use the Windows Save As dialog. The host restricts files to the requested CSV or JSON extension. It writes a temporary file in the chosen folder before replacing the destination. Use a short path so both file names fit within the standard Windows path limit.

## Developer build and checks

From the repository root, run

```sh
python3 tools/build_desktop.py
uv run --no-project --script desktop/windows/build.py
uv run --python 3.13 --no-project --script desktop/windows/check_chromium.py --cases dist/Account-Level-LDF-four-cases.zip
```

The first build retrieves the compiler, PE reader and pinned WebView2 SDK. The build verifies the SDK hash, loader fingerprint, architecture, imports, icons, manifest, both embedded resources and ZIP contents. It writes the executable, loader, offline HTML, [checklist](START-HERE.txt), license and notices to `dist/Account-Level-LDF-Windows-x64.zip` and the matching extracted folder. The icon uses artwork from `desktop/mac/icon.swift`.

The last command extracts the actual calculator and startup script from the packaged executable and runs them in an installed Chromium browser with a simulated WebView2 message channel. Omit the optional `--cases` argument if the four scenario files have not been generated. This step checks the UI independently of native execution.

For automated testing on Windows, the extracted application also accepts `--self-test`. It runs the same startup check without showing dialogs. Exit code 0 indicates success. For an interactive check, use the double-click instructions above.
