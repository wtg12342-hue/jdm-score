import UIKit
import WebKit
import AVFoundation

/// Serves the game's own files from inside the app (the game itself loads nothing from the internet).
final class GameFiles: NSObject, WKURLSchemeHandler {
    static let scheme = "momo"
    private let root = Bundle.main.url(forResource: "web", withExtension: nil)!
    private let types = ["html": "text/html; charset=utf-8", "webp": "image/webp", "mp3": "audio/mpeg", "woff2": "font/woff2", "txt": "text/plain; charset=utf-8"]

    func webView(_ w: WKWebView, start t: WKURLSchemeTask) {
        guard let u = t.request.url else { return }
        let p = u.path.isEmpty || u.path == "/" ? "index.html" : String(u.path.dropFirst())
        let f = root.appendingPathComponent(p).standardizedFileURL
        guard f.path.hasPrefix(root.standardizedFileURL.path), let d = try? Data(contentsOf: f) else {
            t.didReceive(HTTPURLResponse(url: u, statusCode: 404, httpVersion: "HTTP/1.1", headerFields: nil)!)
            t.didFinish()
            return
        }
        t.didReceive(HTTPURLResponse(url: u, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: [
            "Content-Type": types[f.pathExtension.lowercased()] ?? "application/octet-stream",
            "Content-Length": "\(d.count)", "Access-Control-Allow-Origin": "*"])!)
        t.didReceive(d)
        t.didFinish()
    }
    func webView(_ w: WKWebView, stop t: WKURLSchemeTask) {}
}

final class GameViewController: UIViewController, WKScriptMessageHandler, WKNavigationDelegate {
    private var web: WKWebView!
    private let light = UIImpactFeedbackGenerator(style: .light)
    private let hard = UIImpactFeedbackGenerator(style: .rigid)
    private static let saveKey = "save.v1"

    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .portrait }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { .bottom }

    override func loadView() {
        let cfg = WKWebViewConfiguration()
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        cfg.setURLSchemeHandler(GameFiles(), forURLScheme: GameFiles.scheme)
        cfg.userContentController.add(self, name: "momo")
        // the save file also lives in the app itself, so progress is not lost if web storage is cleared
        var saved = "null"
        if let s = UserDefaults.standard.string(forKey: Self.saveKey),
           let d = try? JSONSerialization.data(withJSONObject: [s]), let j = String(data: d, encoding: .utf8) { saved = j + "[0]" }
        cfg.userContentController.addUserScript(WKUserScript(source: "window.MOMO_NATIVE={v:1,save:\(saved)};",
                                                             injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: .zero, configuration: cfg)
        web.isOpaque = false
        web.backgroundColor = UIColor(named: "LaunchBg")
        web.scrollView.isScrollEnabled = false
        web.scrollView.bounces = false
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.navigationDelegate = self
        view = web
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        web.load(URLRequest(url: URL(string: "momo://app/index.html")!))
        let n = NotificationCenter.default
        for name in [AVAudioSession.interruptionNotification, UIApplication.didBecomeActiveNotification] {
            n.addObserver(forName: name, object: nil, queue: .main) { _ in try? AVAudioSession.sharedInstance().setActive(true) }
        }
    }

    func userContentController(_ uc: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let m = message.body as? [String: Any], let t = m["t"] as? String else { return }
        switch t {
        case "save":
            if let d = m["d"] as? String { UserDefaults.standard.set(d, forKey: Self.saveKey) }
        case "buzz":
            ((m["k"] as? Int ?? 1) > 1 ? hard : light).impactOccurred()
        case "awake":
            UIApplication.shared.isIdleTimerDisabled = (m["on"] as? Bool) ?? false
        case "ad":
            RewardAds.shared.show(from: self) { [weak self] o in
                try? AVAudioSession.sharedInstance().setActive(true)
                self?.web.evaluateJavaScript("window.momoAd&&momoAd('\(o.rawValue)')")
            }
        case "share":
            share(m["text"] as? String, m["img"] as? String)
        case "open":
            if let s = m["u"] as? String, let u = URL(string: s), u.scheme == "https" || u.scheme == "mailto" { UIApplication.shared.open(u) }
        #if DEBUG
        case "log":
            NSLog("MOMOLOG %@", "\(m["m"] ?? "")")
        #endif
        default:
            break
        }
    }

    private func share(_ text: String?, _ img: String?) {
        var items: [Any] = []
        if let i = img, let c = i.firstIndex(of: ","), let d = Data(base64Encoded: String(i[i.index(after: c)...])), let im = UIImage(data: d) { items.append(im) }
        if let text { items.append(text) }
        guard !items.isEmpty else { return }
        present(UIActivityViewController(activityItems: items, applicationActivities: nil), animated: true)
    }

    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler([GameFiles.scheme, "about"].contains(a.request.url?.scheme ?? "") ? .allow : .cancel)
    }
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) {
        #if DEBUG
        NSLog("MOMOLOG web process ended, reloading")
        #endif
        w.reload()
    }

    #if DEBUG
    func webView(_ w: WKWebView, didFinish n: WKNavigation!) {
        if let s = ProcessInfo.processInfo.environment["MOMO_TEST"] { w.evaluateJavaScript(s) }
    }
    #endif
}
