import StoreKit

/// JDM Pro through Apple (StoreKit 2).
/// - `pro`: one-time purchase (₩4,900), unlocks Pro for good on every device with the same Apple ID.
/// - `trial7`: a ₩0 item named "7일 무료 체험". Buying it starts the 7-day trial; its purchase date is the trial start,
///   so deleting and reinstalling the app does not give a new trial (Apple guideline 3.1.1, free trial for non-subscription apps).
enum ProStore {
    static let proID = "kr.jdmstudio.scoreplayer.pro"
    static let trialID = "kr.jdmstudio.scoreplayer.trial7"

    enum Failure: Error { case noProduct, unverified }

    /// What this Apple ID owns: ["pro": Bool, "t0": ms since 1970 (trial start), "price": "₩4,900"]
    static func status() async -> [String: Any] {
        var pro = false
        var t0: Double? = nil
        for await r in Transaction.currentEntitlements {
            guard case .verified(let t) = r, t.revocationDate == nil else { continue }
            if t.productID == proID { pro = true }
            if t.productID == trialID { t0 = t.purchaseDate.timeIntervalSince1970 * 1000 }
        }
        var d: [String: Any] = ["pro": pro]
        if let t0 { d["t0"] = t0 }
        if let p = try? await Product.products(for: [proID]).first { d["price"] = p.displayPrice }
        return d
    }

    /// Buys one item. Returns nil when the person cancels (or the purchase waits for a parent's approval).
    static func buy(_ id: String) async throws -> Transaction? {
        guard let p = try await Product.products(for: [id]).first else { throw Failure.noProduct }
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

    /// Purchases that finish outside the app (Ask to Buy, another device) still have to be finished.
    static func listen() -> Task<Void, Never> {
        Task.detached {
            for await u in Transaction.updates {
                if case .verified(let t) = u { await t.finish() }
            }
        }
    }
}
