import UIKit
import GoogleMobileAds

/// The only ads in the game: rewarded videos the player chooses to watch.
@MainActor
final class RewardAds: NSObject, FullScreenContentDelegate {
    enum Outcome: String { case ok, no, free }
    static let shared = RewardAds()
#if DEBUG
    private static let unit = "ca-app-pub-3940256099942544/1712485313" // Google's public demo ad
#else
    private static let unit = "ca-app-pub-3432489396327840/9315934302"
#endif
    private var ad: RewardedAd?
    private var loading = false
    private var earned = false
    private var done: ((Outcome) -> Void)?

    func load() {
        guard ad == nil, !loading else { return }
        loading = true
        Task {
            let r = Request()
            let x = Extras()
            x.additionalParameters = ["npa": "1"]
            r.register(x)
            do { ad = try await RewardedAd.load(with: Self.unit, request: r) } catch {
                #if DEBUG
                NSLog("MOMOLOG ad load failed %@", error.localizedDescription)
                #endif
            }
            ad?.fullScreenContentDelegate = self
            loading = false
        }
    }

    /// ok = watched to the end, no = closed early, free = no ad to show right now (the game gives the reward anyway)
    func show(from vc: UIViewController, _ cb: @escaping (Outcome) -> Void) {
        guard done == nil else { return }
        done = cb
        Task {
            if ad == nil {
                load()
                for _ in 0..<20 where ad == nil { try? await Task.sleep(nanoseconds: 200_000_000) }
            }
            guard let a = ad else { finish(.free); return }
            earned = false
            ad = nil
            a.present(from: vc) { [weak self] in self?.earned = true }
        }
    }

    private func finish(_ o: Outcome) {
        let d = done
        done = nil
        d?(o)
        load()
    }
    func adDidDismissFullScreenContent(_ ad: FullScreenPresentingAd) { finish(earned ? .ok : .no) }
    func ad(_ ad: FullScreenPresentingAd, didFailToPresentFullScreenContentWithError error: Error) { finish(.free) }
}
