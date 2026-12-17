import AppKit
import UniformTypeIdentifiers
import WebKit

// Load the packaged calculator as an isolated document. It has no base URL,
// no file-system read scope and no need for a loopback or remote server.
@MainActor
final class Desktop: NSObject, NSApplicationDelegate, WKUIDelegate, WKNavigationDelegate,
                     WKScriptMessageHandler {
    private let testing = CommandLine.arguments.contains("--self-test")
    private var window: NSWindow!
    private var view: WKWebView!
    private var loadingDocument = true

    func applicationDidFinishLaunching(_ notification: Notification) {
        if !testing { installMenus() }
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.userContentController.add(self, name: "saveFile")
        let frame = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1190, height: 850)
        let rect = NSRect(x: 0, y: 0, width: min(1190, frame.width - 24),
                          height: min(820, frame.height - 54))
        window = NSWindow(contentRect: rect, styleMask: [.titled, .closable, .resizable, .miniaturizable],
                          backing: .buffered, defer: false)
        window.title = "Account-Level LDF Calculator"
        window.contentMinSize = NSSize(width: min(840, rect.width), height: min(640, rect.height))
        window.isReleasedWhenClosed = false
        view = WKWebView(frame: rect, configuration: config)
        view.uiDelegate = self
        view.navigationDelegate = self
        window.contentView = view
        if testing {
            DispatchQueue.main.asyncAfter(deadline: .now() + 30) { self.fail("Self-test timed out.") }
        } else {
            window.center()
            window.makeKeyAndOrderFront(nil)
            window.makeFirstResponder(view)
            NSApp.activate(ignoringOtherApps: true)
        }

        guard let url = Bundle.main.url(forResource: "calculator", withExtension: "html"),
              var html = try? String(contentsOf: url, encoding: .utf8),
              let head = html.range(of: "<head>", options: .caseInsensitive) else {
            fail("The bundled calculator is missing or unreadable.")
            return
        }
        let restriction = """
        <meta http-equiv="Content-Security-Policy" content="default-src 'none';
        script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:;
        font-src data:; base-uri 'none'; form-action 'none'; frame-src 'none'; connect-src 'none'">
        """
        html.insert(contentsOf: restriction, at: head.upperBound)
        view.loadHTMLString(html, baseURL: nil)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    private func fail(_ detail: String) {
        if testing {
            FileHandle.standardError.write(Data("Account-Level LDF Calculator self-test failed. \(detail)\n".utf8))
            exit(1)
        }
        let alert = NSAlert()
        alert.messageText = "Account-Level LDF Calculator couldn't open."
        alert.informativeText = detail
        alert.runModal()
        NSApp.terminate(nil)
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let allowed = loadingDocument && action.targetFrame?.isMainFrame == true &&
            action.request.url?.absoluteString == "about:blank"
        if allowed { loadingDocument = false }
        decisionHandler(allowed ? .allow : .cancel)
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!,
                 withError error: Error) { fail(error.localizedDescription) }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!,
                 withError error: Error) { fail(error.localizedDescription) }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        fail("The local rendering process stopped. Please reopen the application.")
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard testing else { return }
        webView.callAsyncJavaScript("""
            try {
                if (document.documentElement.dataset.ready !== '1') throw Error('Calculator not ready');
                if (!window.webkit.messageHandlers.saveFile) throw Error('Save dialog missing');
                return await window.ldfSelfTest();
            } catch (error) {
                return String(error);
            }
            """, arguments: [:], in: nil, in: .page) { result in
            switch result {
            case .success(let value) where value as? String == "OK":
                print("Account-Level LDF Calculator WKWebView self-test OK")
                exit(0)
            case .success(let value): self.fail("Unexpected test result \(value)")
            case .failure(let error): self.fail(error.localizedDescription)
            }
        }
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping ([URL]?) -> Void) {
        guard !testing, frame.isMainFrame else { return completionHandler(nil) }
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = false
        panel.allowedContentTypes = [.commaSeparatedText, .json]
        panel.beginSheetModal(for: window) { response in
            completionHandler(response == .OK ? panel.urls : nil)
        }
    }

    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard !testing, message.webView === view, message.frameInfo.isMainFrame,
              message.name == "saveFile", let body = message.body as? [String: String],
              let name = body["name"], let content = body["content"],
              !name.hasPrefix("."), name.rangeOfCharacter(from: .controlCharacters) == nil,
              !name.contains(where: { "/\\:".contains($0) }) else { return }
        let suffix = (name as NSString).pathExtension.lowercased()
        guard suffix == "csv" || suffix == "json" else { return }
        let panel = NSSavePanel()
        panel.allowedContentTypes = [suffix == "csv" ? .commaSeparatedText : .json]
        panel.nameFieldStringValue = name
        panel.isExtensionHidden = false
        panel.beginSheetModal(for: window) { response in
            guard response == .OK, let url = panel.url, url.isFileURL,
                  url.pathExtension.lowercased() == suffix else { return }
            do {
                try Data(content.utf8).write(to: url, options: .atomic)
            } catch {
                NSAlert(error: error).beginSheetModal(for: self.window)
            }
        }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        guard !testing, frame.isMainFrame else { return completionHandler(false) }
        let dialog = NSAlert()
        dialog.messageText = message
        dialog.addButton(withTitle: "Continue")
        dialog.addButton(withTitle: "Cancel")
        dialog.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        guard !testing, frame.isMainFrame else { return completionHandler() }
        let dialog = NSAlert()
        dialog.messageText = message
        dialog.beginSheetModal(for: window) { _ in completionHandler() }
    }

    @objc private func runCommand(_ item: NSMenuItem) {
        guard let id = item.representedObject as? String else { return }
        // Reuse the same import, validation and confirmation paths as the toolbar.
        view.callAsyncJavaScript("""
            if (!document.querySelector('dialog[open]')) document.getElementById(id)?.click();
            """, arguments: ["id": id], in: nil, in: .page, completionHandler: nil)
    }

    private func installMenus() {
        let bar = NSMenu()
        func menu(_ name: String) -> NSMenu {
            let menu = NSMenu(title: name)
            bar.addItem(withTitle: name, action: nil, keyEquivalent: "").submenu = menu
            return menu
        }
        let app = menu("Account-Level LDF Calculator")
        app.addItem(withTitle: "About Account-Level LDF Calculator", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "Hide Account-Level LDF Calculator", action: #selector(NSApp.hide), keyEquivalent: "h")
        app.addItem(withTitle: "Hide Others", action: #selector(NSApp.hideOtherApplications),
                    keyEquivalent: "h").keyEquivalentModifierMask = [.command, .option]
        app.addItem(withTitle: "Show All", action: #selector(NSApp.unhideAllApplications), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "Quit Account-Level LDF Calculator", action: #selector(NSApp.terminate), keyEquivalent: "q")

        let file = menu("File")
        for (title, key, id) in [("Open Case…", "o", "openCase"), ("Save Case…", "s", "saveCase"),
                                 ("Import CSV…", "i", "import"), ("Export CSV…", "e", "export")] {
            let item = file.addItem(withTitle: title, action: #selector(runCommand(_:)), keyEquivalent: key)
            item.target = self
            item.representedObject = id
        }
        file.addItem(.separator())
        file.addItem(withTitle: "Close", action: #selector(NSWindow.performClose), keyEquivalent: "w")
        let edit = menu("Edit")
        edit.addItem(withTitle: "Undo", action: Selector(("undo:")), keyEquivalent: "z")
        edit.addItem(withTitle: "Redo", action: Selector(("redo:")), keyEquivalent: "Z")
        edit.addItem(.separator())
        for (title, key, action) in [("Cut", "x", "cut:"), ("Copy", "c", "copy:"),
                                     ("Paste", "v", "paste:"), ("Select All", "a", "selectAll:")] {
            edit.addItem(withTitle: title, action: NSSelectorFromString(action), keyEquivalent: key)
        }
        let windows = menu("Window")
        windows.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize), keyEquivalent: "m")
        windows.addItem(withTitle: "Zoom", action: #selector(NSWindow.performZoom), keyEquivalent: "")
        NSApp.windowsMenu = windows
        NSApp.mainMenu = bar
    }
}

@main
struct Launcher {
    @MainActor
    static func main() {
        let application = NSApplication.shared
        let desktop = Desktop()
        application.delegate = desktop
        application.setActivationPolicy(CommandLine.arguments.contains("--self-test") ? .prohibited : .regular)
        withExtendedLifetime(desktop) { application.run() }
    }
}
