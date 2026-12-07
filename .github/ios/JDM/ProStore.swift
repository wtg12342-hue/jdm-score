import StoreKit
import UIKit

/// JDM Pro through Apple (StoreKit 2): a monthly auto-renewable subscription, the same plan as the web (월 2,900원).
/// New subscribers get the first 7 days free (Apple's introductory offer, set in App Store Connect), so Apple keeps
/// track of who already had the trial: deleting and reinstalling the app does not give a new one.
enum ProStore {
    static let subID = "kr.jdmstudio.scoreplayer.pro.monthly"
    /// the earlier one-time item: never sold, still honored if an Apple ID owns it (TestFlight testers)
    static let lifetimeID = "kr.jdmstudio.scoreplayer.pro"

    enum Failure: Error { case noProduct, unverified }

    /// What this Apple ID has now:
    /// ["pro": Bool, "until": ms (end of the paid or free period), "inTrial": Bool, "willRenew": Bool,
    ///  "price": "₩2,900", "trial": Bool (can still get the 7 free days), "sub": true]
    static func status() async -> [String: Any] {
        var d: [String: Any] = ["pro": false, "sub": true]
        for await r in Transaction.currentEntitlements {
            guard case .verified(let t) = r, t.revocationDate == nil else { continue }
            if t.productID == lifetimeID { d["pro"] = true }
            if t.productID == subID {
                if let e = t.expirationDate, e < Date() { continue }
                d["pro"] = true
                if let e = t.expirationDate { d["until"] = e.timeIntervalSince1970 * 1000 }
                d["inTrial"] = t.offerType == .introductory
            }
        }
        if let p = try? await Product.products(for: [subID]).first {
            d["price"] = p.displayPrice
            if let s = p.subscription {
                d["trial"] = await s.isEligibleForIntroOffer && s.introductoryOffer?.paymentMode == .freeTrial
                if let st = (try? await s.status)?.first(where: { $0.state == .subscribed || $0.state == .inGracePeriod || $0.state == .inBillingRetryPeriod }),
                   case .verified(let info) = st.renewalInfo {
                    d["willRenew"] = info.willAutoRenew
                }
            }
        }
        return d
    }

    /// Starts the subscription (with the free week when this Apple ID can still get it).
    /// Returns nil when the person cancels, or when the purchase waits for a parent's approval.
    static func subscribe() async throws -> Transaction? {
        guard let p = try await Product.products(for: [subID]).first else { throw Failure.noProduct }
        switch try await p.purchase() {
        case .success(let v):
            guard case .verified(let t) = v else { throw Failure.unverified }
            await t.finish()
            return t
        default:
            return nil
        }
    }

    /// "구매 복원": asks Apple to re-sync this Apple ID's purchases, then reports them.
    static func restore() async -> [String: Any] {
        try? await AppStore.sync()
        return await status()
    }

    /// Apple's own "manage subscription" sheet (change or cancel), inside the app.
    @MainActor static func manage(from view: UIView) async {
        if let scene = view.window?.windowScene {
            do { try await AppStore.showManageSubscriptions(in: scene); return } catch {}
        }
        if let u = URL(string: "https://apps.apple.com/account/subscriptions") { await UIApplication.shared.open(u) }
    }

    /// Renewals, purchases finished on another device and Ask to Buy approvals still have to be finished.
    static func listen() -> Task<Void, Never> {
        Task.detached {
            for await u in Transaction.updates {
                if case .verified(let t) = u { await t.finish() }
            }
        }
    }
}
