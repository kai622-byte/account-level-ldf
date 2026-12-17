// Account-Level LDF Calculator for Windows. The document is a resource in this executable.
// Only the native file pickers can read or save a user's documents.
#define UNICODE
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <shobjidl.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <wincrypt.h>
#include <wchar.h>
#ifdef __MINGW32__
// Keep MIDL UUIDs available to Clang's __uuidof for WebView2 interfaces.
#undef MIDL_INTERFACE
#define MIDL_INTERFACE(x) struct __declspec(uuid(x))
#endif
#include <WebView2.h>
#ifdef __MINGW32__
#undef __uuidof
#endif
#include "loader_digest.h"

static const wchar_t *title = L"Account-Level LDF Calculator";
static const UINT startupError = WM_APP + 1, saveRequest = WM_APP + 2, checksPassed = WM_APP + 3;
enum class Stage { Loading, Json, Csv, Complete, Passed, Failed };
static Stage stage = Stage::Loading;
static HWND window;
static bool selfTest;
static int exitCode;
static ICoreWebView2Environment *environment;
static ICoreWebView2Controller *controller;
static ICoreWebView2 *web;
static wchar_t *pendingExport;

// These callbacks live for the process lifetime and run on the UI thread.
template<class I, class A, class B> class Callback final : public I {
    HRESULT (*invoke)(A, B);
public:
    constexpr Callback(HRESULT (*function)(A, B)) : invoke(function) {}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void **result) override {
        if (!result) return E_POINTER;
        *result = nullptr;
        if (iid != IID_IUnknown && iid != __uuidof(I)) return E_NOINTERFACE;
        *result = static_cast<I *>(this);
        AddRef();
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return 2; }
    ULONG STDMETHODCALLTYPE Release() override { return 1; }
    HRESULT STDMETHODCALLTYPE Invoke(A a, B b) override { return invoke(a, b); }
};

// The calculator can only export a suggested filename and text, never a path.
static bool splitExport(wchar_t *message, wchar_t *&body, bool &csv) {
    body = wcschr(message, L'\n');
    if (!body || body == message || body - message >= MAX_PATH) return false;
    *body++ = 0;
    if (!*body || wcspbrk(message, L"\\/:*?\"<>|\r\t") || *message == L'.') return false;
    const wchar_t *extension = PathFindExtensionW(message);
    csv = !_wcsicmp(extension, L".csv");
    return csv || !_wcsicmp(extension, L".json");
}

static bool writeText(HANDLE file, const wchar_t *body, bool verify) {
    const int count = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, body, -1, nullptr, 0, nullptr, nullptr);
    if (count <= 1) return false;
    auto utf8 = static_cast<char *>(malloc(count));
    if (!utf8) return false;
    const DWORD length = count - 1;
    DWORD written = 0;
    bool ok = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, body, -1, utf8, count,
                                  nullptr, nullptr) == count &&
              WriteFile(file, utf8, length, &written, nullptr) && written == length &&
              FlushFileBuffers(file);
    if (ok && verify) {
        auto copy = static_cast<char *>(malloc(length));
        DWORD bytes = 0;
        LARGE_INTEGER start = {};
        ok = copy && SetFilePointerEx(file, start, nullptr, FILE_BEGIN) &&
             ReadFile(file, copy, length, &bytes, nullptr) && bytes == length &&
             !memcmp(copy, utf8, length);
        free(copy);
    }
    free(utf8);
    return ok;
}

// Write to a sibling first. A failed write must not truncate a saved case.
static bool saveToPath(const wchar_t *path, const wchar_t *body) {
    wchar_t directory[MAX_PATH], temp[MAX_PATH];
    if (wcslen(path) >= MAX_PATH || wcschr(path + 2, L':')) return false;
    lstrcpyW(directory, path);
    if (!PathRemoveFileSpecW(directory) || !GetTempFileNameW(directory, L"LDF", 0, temp)) return false;
    HANDLE file = CreateFileW(temp, GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    bool ok = false;
    if (file != INVALID_HANDLE_VALUE) {
        ok = writeText(file, body, false);
        if (!CloseHandle(file)) ok = false;
        if (ok) ok = MoveFileExW(temp, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
    }
    if (!ok) DeleteFileW(temp);
    return ok;
}

static HRESULT configureDialog(IFileSaveDialog *dialog, const wchar_t *name, bool csv) {
    const COMDLG_FILTERSPEC filter = {csv ? L"CSV files" : L"JSON cases", csv ? L"*.csv" : L"*.json"};
    FILEOPENDIALOGOPTIONS options = 0;
    HRESULT hr = dialog->GetOptions(&options);
    if (SUCCEEDED(hr)) hr = dialog->SetOptions(options | FOS_FORCEFILESYSTEM | FOS_OVERWRITEPROMPT |
                                              FOS_STRICTFILETYPES | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR);
    if (SUCCEEDED(hr)) hr = dialog->SetFileTypes(1, &filter);
    if (SUCCEEDED(hr)) hr = dialog->SetDefaultExtension(csv ? L"csv" : L"json");
    if (SUCCEEDED(hr)) hr = dialog->SetFileName(name);
    return hr;
}

static bool saveFile(wchar_t *message) {
    wchar_t *body = nullptr;
    bool csv = false;
    if (!splitExport(message, body, csv)) return false;
    IFileSaveDialog *dialog = nullptr;
    HRESULT hr = CoCreateInstance(CLSID_FileSaveDialog, nullptr, CLSCTX_INPROC_SERVER,
                                  IID_IFileSaveDialog, reinterpret_cast<void **>(&dialog));
    if (FAILED(hr)) return false;
    hr = configureDialog(dialog, message, csv);
    if (SUCCEEDED(hr)) hr = dialog->Show(window);
    IShellItem *item = nullptr;
    if (SUCCEEDED(hr)) hr = dialog->GetResult(&item);
    dialog->Release();
    if (hr == HRESULT_FROM_WIN32(ERROR_CANCELLED)) return true;
    if (FAILED(hr) || !item) return false;
    PWSTR path = nullptr;
    hr = item->GetDisplayName(SIGDN_FILESYSPATH, &path);
    item->Release();
    const bool saved = SUCCEEDED(hr) && path && !_wcsicmp(PathFindExtensionW(path), csv ? L".csv" : L".json")
                       && saveToPath(path, body);
    CoTaskMemFree(path);
    return saved;
}

static bool testFile(const wchar_t *body) {
    wchar_t directory[MAX_PATH], temp[MAX_PATH];
    DWORD length = GetTempPathW(MAX_PATH, directory);
    if (!length || length >= MAX_PATH || !GetTempFileNameW(directory, L"LDF", 0, temp)) return false;
    HANDLE file = CreateFileW(temp, GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING,
                              FILE_ATTRIBUTE_TEMPORARY | FILE_FLAG_DELETE_ON_CLOSE, nullptr);
    if (file == INVALID_HANDLE_VALUE) {
        DeleteFileW(temp);
        return false;
    }
    bool ok = writeText(file, body, true);
    return CloseHandle(file) && ok;
}

static void failCheck(int code) {
    if (!window || stage == Stage::Failed) return;
    stage = Stage::Failed;
    PostMessageW(window, startupError, code, 0);
}

static void checkMessage(wchar_t *message) {
    if (stage == Stage::Complete) {
        if (wcscmp(message, L"LDF-CHECK-OK")) return failCheck(3);
        stage = Stage::Passed;
        KillTimer(window, 1);
        PostMessageW(window, checksPassed, 0, 0);
        return;
    }
    wchar_t *body = nullptr;
    bool csv = false;
    if ((stage != Stage::Json && stage != Stage::Csv) || !splitExport(message, body, csv) ||
        csv != (stage == Stage::Csv) ||
        (csv ? !wcsstr(body, L"ultimate_loss") : !wcsstr(body, L"account-level-ldf-1"))) {
        return failCheck(3);
    }
    if (!testFile(body)) return failCheck(4);
    stage = csv ? Stage::Complete : Stage::Csv;
}

static HRESULT receiveExport(ICoreWebView2 *, ICoreWebView2WebMessageReceivedEventArgs *args) {
    LPWSTR origin = nullptr;
    if (!window || stage == Stage::Failed || pendingExport || FAILED(args->get_Source(&origin))) return S_OK;
    const bool trusted = origin && !wcscmp(origin, L"about:blank");
    CoTaskMemFree(origin);
    LPWSTR message = nullptr;
    if (!trusted || FAILED(args->TryGetWebMessageAsString(&message)) || !message) {
        if (stage != Stage::Passed) failCheck(3);
        return S_OK;
    }
    if (stage != Stage::Passed) {
        checkMessage(message);
        CoTaskMemFree(message);
    } else {
        // WebView2 callbacks must unwind before a modal dialog starts a new message loop.
        pendingExport = message;
        if (!PostMessageW(window, saveRequest, 0, 0)) {
            CoTaskMemFree(pendingExport);
            pendingExport = nullptr;
        }
    }
    return S_OK;
}

static const wchar_t *documentResource(WORD id) {
    HRSRC resource = FindResourceW(nullptr, MAKEINTRESOURCEW(id), RT_RCDATA);
    if (!resource) return nullptr;
    return static_cast<const wchar_t *>(LockResource(LoadResource(nullptr, resource)));
}

static HRESULT navigationDone(ICoreWebView2 *sender, ICoreWebView2NavigationCompletedEventArgs *args) {
    if (stage != Stage::Loading) return S_OK;
    BOOL succeeded = FALSE;
    args->get_IsSuccess(&succeeded);
    const auto script = documentResource(2);
    stage = Stage::Json;
    if (!succeeded || !script || FAILED(sender->ExecuteScript(script, nullptr))) failCheck(3);
    return S_OK;
}

static HRESULT restrictNavigation(ICoreWebView2 *, ICoreWebView2NavigationStartingEventArgs *args) {
    LPWSTR uri = nullptr;
    args->get_Uri(&uri);
    bool allowed = stage == Stage::Loading && uri && !wcscmp(uri, L"about:blank");
    CoTaskMemFree(uri);
    return args->put_Cancel(!allowed);
}

static HRESULT blockPopup(ICoreWebView2 *, ICoreWebView2NewWindowRequestedEventArgs *args) {
    return args->put_Handled(TRUE);
}

static HRESULT blockNetwork(ICoreWebView2 *, ICoreWebView2WebResourceRequestedEventArgs *args) {
    ICoreWebView2WebResourceResponse *response = nullptr;
    HRESULT result = environment->CreateWebResourceResponse(nullptr, 403, L"Offline", L"", &response);
    if (SUCCEEDED(result)) {
        result = args->put_Response(response);
        response->Release();
    }
    return result;
}

static void fitWindow() {
    RECT bounds;
    if (controller && GetClientRect(window, &bounds)) controller->put_Bounds(bounds);
}

static HRESULT loadCalculator() {
    ICoreWebView2Settings *settings = nullptr;
    if (FAILED(web->get_Settings(&settings))) return E_FAIL;
    settings->put_AreDefaultContextMenusEnabled(FALSE);
    settings->put_AreDevToolsEnabled(FALSE);
    settings->put_IsStatusBarEnabled(FALSE);
    settings->put_AreHostObjectsAllowed(FALSE);
    settings->put_IsWebMessageEnabled(TRUE);
    ICoreWebView2Settings4 *extended = nullptr;
    if (SUCCEEDED(settings->QueryInterface(__uuidof(ICoreWebView2Settings4), reinterpret_cast<void **>(&extended)))) {
        extended->put_AreBrowserAcceleratorKeysEnabled(FALSE);
        extended->put_IsGeneralAutofillEnabled(FALSE);
        extended->put_IsPasswordAutosaveEnabled(FALSE);
        extended->Release();
    }
    settings->Release();

    static Callback<ICoreWebView2NavigationStartingEventHandler, ICoreWebView2 *,
                    ICoreWebView2NavigationStartingEventArgs *> navigation(restrictNavigation);
    static Callback<ICoreWebView2NavigationCompletedEventHandler, ICoreWebView2 *,
                    ICoreWebView2NavigationCompletedEventArgs *> loaded(navigationDone);
    static Callback<ICoreWebView2NewWindowRequestedEventHandler, ICoreWebView2 *,
                    ICoreWebView2NewWindowRequestedEventArgs *> popup(blockPopup);
    static Callback<ICoreWebView2WebMessageReceivedEventHandler, ICoreWebView2 *,
                    ICoreWebView2WebMessageReceivedEventArgs *> message(receiveExport);
    static Callback<ICoreWebView2WebResourceRequestedEventHandler, ICoreWebView2 *,
                    ICoreWebView2WebResourceRequestedEventArgs *> network(blockNetwork);
    EventRegistrationToken token;
    if (FAILED(web->add_NavigationStarting(&navigation, &token)) ||
        FAILED(web->add_NavigationCompleted(&loaded, &token)) ||
        FAILED(web->add_NewWindowRequested(&popup, &token)) ||
        FAILED(web->add_WebMessageReceived(&message, &token)) ||
        FAILED(web->AddWebResourceRequestedFilter(L"http*://*", COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL)) ||
        FAILED(web->add_WebResourceRequested(&network, &token))) return E_FAIL;

    const auto html = documentResource(1);
    if (!html) return E_FAIL;
    fitWindow();
    controller->put_IsVisible(FALSE);
    return web->NavigateToString(html);
}

static HRESULT controllerReady(HRESULT status, ICoreWebView2Controller *created) {
    if (!window) return S_OK;
    if (SUCCEEDED(status) && created) {
        controller = created;
        controller->AddRef();
        if (SUCCEEDED(controller->get_CoreWebView2(&web)) && SUCCEEDED(loadCalculator())) return S_OK;
    }
    failCheck(2);
    return S_OK;
}

static HRESULT environmentReady(HRESULT status, ICoreWebView2Environment *created) {
    if (!window) return S_OK;
    static Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler, HRESULT,
                    ICoreWebView2Controller *> ready(controllerReady);
    if (SUCCEEDED(status) && created) {
        environment = created;
        environment->AddRef();
        if (SUCCEEDED(environment->CreateCoreWebView2Controller(window, &ready))) return S_OK;
    }
    failCheck(2);
    return S_OK;
}

// Load exactly the SDK's original small, signed loader from the application folder.
// Keep a read lock through LoadLibraryEx so the checked bytes cannot be replaced.
static HMODULE loadMicrosoftLoader() {
    wchar_t path[MAX_PATH];
    DWORD count = GetModuleFileNameW(nullptr, path, MAX_PATH);
    if (!count || count >= MAX_PATH || !PathRemoveFileSpecW(path) ||
        !PathAppendW(path, L"WebView2Loader.dll")) return nullptr;
    HANDLE file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (file == INVALID_HANDLE_VALUE) return nullptr;
    HMODULE result = nullptr;
    DWORD length = GetFileSize(file, nullptr), read = 0;
    BYTE hash[32];
    DWORD size = sizeof(hash);
    if (length == loaderSize) {
        auto data = static_cast<BYTE *>(malloc(length));
        if (data && ReadFile(file, data, length, &read, nullptr) && read == length &&
            CryptHashCertificate2(L"SHA256", 0, nullptr, data, read, hash, &size) &&
            size == sizeof(hash) && !memcmp(hash, loaderHash, sizeof(hash))) {
            result = LoadLibraryExW(path, nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
        }
        free(data);
    }
    CloseHandle(file);
    return result;
}

static HRESULT launch(HMODULE loader) {
    static Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler, HRESULT,
                    ICoreWebView2Environment *> ready(environmentReady);
    auto create = reinterpret_cast<decltype(&CreateCoreWebView2EnvironmentWithOptions)>(
        GetProcAddress(loader, "CreateCoreWebView2EnvironmentWithOptions"));
    wchar_t profile[MAX_PATH];
    if (!create || FAILED(SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA | CSIDL_FLAG_CREATE,
                                           nullptr, 0, profile)) ||
        !PathAppendW(profile, L"Account-Level LDF Calculator\\WebView2")) return E_FAIL;
    return create(nullptr, profile, nullptr, &ready);
}

static int clampSize(int requested, int available) { return requested < available ? requested : available; }

static RECT workArea(HWND hwnd) {
    MONITORINFO info = {};
    info.cbSize = sizeof(info);
    GetMonitorInfoW(MonitorFromWindow(hwnd, MONITOR_DEFAULTTOPRIMARY), &info);
    return info.rcWork;
}

static LRESULT CALLBACK windowProcedure(HWND hwnd, UINT message, WPARAM w, LPARAM l) {
    switch (message) {
    case WM_GETMINMAXINFO: {
        RECT area = workArea(hwnd);
        int dpi = GetDpiForWindow(hwnd);
        auto limits = reinterpret_cast<MINMAXINFO *>(l);
        limits->ptMinTrackSize.x = clampSize(MulDiv(820, dpi, 96), area.right - area.left);
        limits->ptMinTrackSize.y = clampSize(MulDiv(620, dpi, 96), area.bottom - area.top);
        return 0;
    }
    case WM_DPICHANGED: {
        auto r = reinterpret_cast<const RECT *>(l);
        SetWindowPos(hwnd, nullptr, r->left, r->top, r->right-r->left, r->bottom-r->top,
                     SWP_NOACTIVATE | SWP_NOZORDER);
        return 0;
    }
    case WM_SIZE:
        if (controller) {
            controller->put_IsVisible(stage == Stage::Passed && w != SIZE_MINIMIZED);
            fitWindow();
        }
        return 0;
    case WM_MOVE:
        if (controller) controller->NotifyParentWindowPositionChanged();
        return 0;
    case WM_SETFOCUS:
        if (controller && stage == Stage::Passed) controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        return 0;
    case saveRequest:
        if (pendingExport && !saveFile(pendingExport))
            MessageBoxW(hwnd, L"Unable to save the export. Choose a writable folder and keep the original file extension.",
                        title, MB_ICONERROR);
        CoTaskMemFree(pendingExport);
        pendingExport = nullptr;
        return 0;
    case checksPassed:
        if (stage != Stage::Passed) return 0;
        if (selfTest) {
            exitCode = 0;
            DestroyWindow(hwnd);
        } else {
            SetWindowTextW(hwnd, L"Account-Level LDF Calculator - Windows check passed");
            fitWindow();
            if (FAILED(controller->put_IsVisible(!IsIconic(hwnd)))) failCheck(2);
            else if (GetForegroundWindow() == hwnd)
                controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        }
        return 0;
    case WM_TIMER:
        if (w == 1 && stage != Stage::Passed) failCheck(5);
        return 0;
    case startupError: {
        KillTimer(hwnd, 1);
        exitCode = static_cast<int>(w);
        const wchar_t *reason = L"Check 2 failed. Windows could not start WebView2. Ask IT to check the "
                                L"WebView2 Runtime and access to your local app data folder.";
        if (w == 3) reason = L"Check 3 failed. The calculator or its Windows export connection did not pass.";
        if (w == 4) reason = L"Check 4 failed. Windows could not write and read a temporary sample file.";
        if (w == 5) reason = L"Check 5 failed. The calculator did not respond within 30 seconds.";
        if (!selfTest) MessageBoxW(hwnd, reason, L"Account-Level LDF Calculator - Windows check failed", MB_ICONERROR);
        DestroyWindow(hwnd);
        return 0;
    }
    case WM_DESTROY:
        window = nullptr;
        if (controller) controller->Close();
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, message, w, l);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, LPWSTR args, int show) {
    selfTest = !wcscmp(args, L"--self-test");
    exitCode = selfTest ? 1 : 0;
    HMODULE loader = loadMicrosoftLoader();
    if (!loader) {
        if (!selfTest) MessageBoxW(nullptr, L"Check 1 failed. Extract the complete ZIP before opening Account-Level LDF Calculator. Keep the original "
                             L"WebView2Loader.dll beside Account-Level-LDF.exe.", title, MB_ICONERROR);
        return 1;
    }
    if (FAILED(OleInitialize(nullptr))) {
        if (!selfTest) MessageBoxW(nullptr, L"Windows could not initialize the application.", title, MB_ICONERROR);
        return 2;
    }
    WNDCLASSW wc = {};
    wc.hInstance = instance;
    wc.lpszClassName = L"LocalAccountLevelLdf";
    wc.lpfnWndProc = windowProcedure;
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.hIcon = LoadIconW(instance, MAKEINTRESOURCEW(1));
    wc.hbrBackground = GetSysColorBrush(COLOR_WINDOW);
    if (!RegisterClassW(&wc)) return 1;
    RECT area = workArea(nullptr);
    int dpi = GetDpiForSystem();
    int width = clampSize(MulDiv(1200, dpi, 96), area.right - area.left);
    int height = clampSize(MulDiv(830, dpi, 96), area.bottom - area.top);
    window = CreateWindowW(wc.lpszClassName, L"Account-Level LDF Calculator - Checking Windows...", WS_OVERLAPPEDWINDOW,
                           (area.left + area.right - width) / 2, (area.top + area.bottom - height) / 2,
                           width, height, nullptr, nullptr, instance, nullptr);
    if (!window) return 1;
    if (!selfTest) ShowWindow(window, show);
    if (!SetTimer(window, 1, 30000, nullptr) || FAILED(launch(loader))) failCheck(2);
    MSG event;
    while (GetMessageW(&event, nullptr, 0, 0) > 0) {
        TranslateMessage(&event);
        DispatchMessageW(&event);
    }
    CoTaskMemFree(pendingExport);
    if (web) web->Release();
    if (controller) controller->Release();
    if (environment) environment->Release();
    OleUninitialize();
    return exitCode;
}
