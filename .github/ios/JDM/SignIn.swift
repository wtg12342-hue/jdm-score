import UIKit
import AuthenticationServices
import CryptoKit

/// Sign in for the JDM account (Firebase). The page cannot open Google's sign-in inside the app's web view
/// (Google blocks embedded web views), so the app gets the token and hands it to the page:
/// - Apple: Sign in with Apple → identity token + the raw nonce (+ authorization code, used to revoke on account deletion)
/// - Google: Google's sign-in page in a system browser sheet (ASWebAuthenticationSession, PKCE) → ID token
final class SignIn: NSObject, ASAuthorizationControllerDelegate, ASAuthorizationControllerPresentationContextProviding,
                    ASWebAuthenticationPresentationContextProviding {
    /// iOS OAuth client of the Firebase project (Firebase console → project settings → iOS app → CLIENT_ID). Not a secret.
    static let googleClientID = "745176821355-0qlje5m5kru95s4ucd1tcn2ake4a7jpn.apps.googleusercontent.com"

    enum Failure: Error { case cancelled, failed(String) }

    private weak var host: UIViewController?
    private var done: ((Result<[String: Any], Error>) -> Void)?
    private var nonce = ""
    private var webSession: ASWebAuthenticationSession?

    init(host: UIViewController) { self.host = host }

    /// Shows "Apple로 계속하기 / Google로 계속하기" and signs in with the one picked.
    func start(from anchor: UIView, _ done: @escaping (Result<[String: Any], Error>) -> Void) {
        self.done = done
        let sheet = UIAlertController(title: "JDM 계정", message: "맞춘 박자·메모·곡 정보와 Pro를 다른 기기에서도 쓰려면 로그인해요.", preferredStyle: .actionSheet)
        sheet.addAction(UIAlertAction(title: "Apple로 계속하기", style: .default) { [weak self] _ in self?.apple() })
        if !Self.googleClientID.hasPrefix("__") {
            sheet.addAction(UIAlertAction(title: "Google로 계속하기", style: .default) { [weak self] _ in self?.google() })
        }
        sheet.addAction(UIAlertAction(title: "취소", style: .cancel) { [weak self] _ in self?.finish(.failure(Failure.cancelled)) })
        if let pop = sheet.popoverPresentationController {
            pop.sourceView = anchor
            pop.sourceRect = CGRect(x: anchor.bounds.midX, y: anchor.bounds.midY, width: 1, height: 1)
            pop.permittedArrowDirections = []
        }
        host?.present(sheet, animated: true)
    }

    private func finish(_ r: Result<[String: Any], Error>) { let d = done; done = nil; d?(r) }

    // MARK: Apple
    private func apple() {
        nonce = Self.randomNonce()
        let req = ASAuthorizationAppleIDProvider().createRequest()
        req.requestedScopes = [.email]
        req.nonce = Self.sha256(nonce)
        let c = ASAuthorizationController(authorizationRequests: [req])
        c.delegate = self
        c.presentationContextProvider = self
        c.performRequests()
    }
    func authorizationController(controller: ASAuthorizationController, didCompleteWithAuthorization a: ASAuthorization) {
        guard let cred = a.credential as? ASAuthorizationAppleIDCredential,
              let tok = cred.identityToken.flatMap({ String(data: $0, encoding: .utf8) }) else {
            return finish(.failure(Failure.failed("no token")))
        }
        var r: [String: Any] = ["p": "apple", "idToken": tok, "nonce": nonce]
        if let code = cred.authorizationCode.flatMap({ String(data: $0, encoding: .utf8) }) { r["code"] = code }
        finish(.success(r))
    }
    func authorizationController(controller: ASAuthorizationController, didCompleteWithError e: Error) {
        let cancelled = (e as? ASAuthorizationError)?.code == .canceled
        finish(.failure(cancelled ? Failure.cancelled : e))
    }
    func presentationAnchor(for controller: ASAuthorizationController) -> ASPresentationAnchor { window() }

    // MARK: Google (OAuth 2.0 for installed apps, PKCE, no client secret)
    private var reversed: String { Self.googleClientID.components(separatedBy: ".").reversed().joined(separator: ".") }
    private func google() {
        let verifier = Self.randomNonce(64)
        let challenge = Data(SHA256.hash(data: Data(verifier.utf8))).base64URL
        let redirect = "\(reversed):/oauth2redirect"
        var c = URLComponents(string: "https://accounts.google.com/o/oauth2/v2/auth")!
        c.queryItems = [
            .init(name: "client_id", value: Self.googleClientID), .init(name: "redirect_uri", value: redirect),
            .init(name: "response_type", value: "code"), .init(name: "scope", value: "openid email profile"),
            .init(name: "code_challenge", value: challenge), .init(name: "code_challenge_method", value: "S256"),
            .init(name: "prompt", value: "select_account"),
        ]
        let s = ASWebAuthenticationSession(url: c.url!, callbackURLScheme: reversed) { [weak self] url, err in
            guard let self else { return }
            if let err { return self.finish(.failure((err as? ASWebAuthenticationSessionError)?.code == .canceledLogin ? Failure.cancelled : err)) }
            guard let code = url.flatMap({ URLComponents(url: $0, resolvingAgainstBaseURL: false) })?.queryItems?.first(where: { $0.name == "code" })?.value else {
                return self.finish(.failure(Failure.failed("no code")))
            }
            self.googleToken(code: code, verifier: verifier, redirect: redirect)
        }
        s.presentationContextProvider = self
        s.prefersEphemeralWebBrowserSession = false
        webSession = s
        s.start()
    }
    private func googleToken(code: String, verifier: String, redirect: String) {
        var req = URLRequest(url: URL(string: "https://oauth2.googleapis.com/token")!)
        req.httpMethod = "POST"
        req.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        let body = ["code": code, "client_id": Self.googleClientID, "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier]
        req.httpBody = body.map { "\($0.key)=\($0.value.addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? "")" }.joined(separator: "&").data(using: .utf8)
        URLSession.shared.dataTask(with: req) { [weak self] data, _, err in
            DispatchQueue.main.async {
                guard let self else { return }
                guard let data, let j = try? JSONSerialization.jsonObject(with: data) as? [String: Any], let id = j["id_token"] as? String else {
                    return self.finish(.failure(err ?? Failure.failed("google token")))
                }
                self.finish(.success(["p": "google", "idToken": id]))
            }
        }.resume()
    }
    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor { window() }

    // MARK: helpers
    private func window() -> ASPresentationAnchor { host?.view.window ?? ASPresentationAnchor() }
    static func randomNonce(_ n: Int = 32) -> String {
        let chars = Array("0123456789ABCDEFGHIJKLMNOPQRSTUVXYZabcdefghijklmnopqrstuvwxyz-._")
        var out = ""
        var g = SystemRandomNumberGenerator()
        for _ in 0..<n { out.append(chars[Int(g.next() % UInt64(chars.count))]) }
        return out
    }
    static func sha256(_ s: String) -> String { SHA256.hash(data: Data(s.utf8)).map { String(format: "%02x", $0) }.joined() }
}

private extension Data {
    var base64URL: String {
        base64EncodedString().replacingOccurrences(of: "+", with: "-").replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "=", with: "")
    }
}
