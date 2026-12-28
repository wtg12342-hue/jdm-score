import UIKit
import AVFoundation
import GoogleMobileAds

@main
class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        // A rhythm game needs its sound even with the ring/silent switch on. There is a mute button in the game.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .default, options: [.mixWithOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        // Contextual (non-personalised) ads only, suitable for everyone. No tracking, so no tracking prompt.
        let c = MobileAds.shared.requestConfiguration
        c.maxAdContentRating = .general
        c.publisherPrivacyPersonalizationState = .disabled
        c.setPublisherFirstPartyIDEnabled(false)
        MobileAds.shared.start(completionHandler: { _ in Task { @MainActor in RewardAds.shared.load() } })
        return true
    }
    func application(_ application: UIApplication, configurationForConnecting s: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        UISceneConfiguration(name: "Default", sessionRole: s.role)
    }
}

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let ws = scene as? UIWindowScene else { return }
        let w = UIWindow(windowScene: ws)
        w.rootViewController = GameViewController()
        w.makeKeyAndVisible()
        window = w
    }
}
