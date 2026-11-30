package kr.jdmdrum.score;

import android.content.Context;
import android.os.Bundle;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.browser.trusted.TrustedWebActivityCallbackRemote;

import com.android.billingclient.api.AcknowledgePurchaseParams;
import com.android.billingclient.api.BillingClient;
import com.android.billingclient.api.BillingClientStateListener;
import com.android.billingclient.api.BillingResult;
import com.android.billingclient.api.PendingPurchasesParams;
import com.android.billingclient.api.Purchase;
import com.android.billingclient.api.QueryPurchasesParams;
import com.google.androidbrowserhelper.playbilling.digitalgoods.DigitalGoodsRequestHandler;
import com.google.androidbrowserhelper.trusted.ExtraCommandHandler;

/**
 * The TWA service: Google Play billing for the web page (Digital Goods API), plus one thing the web page
 * can't do itself: acknowledge a one-time purchase (Play refunds it after 3 days if nobody does).
 * Every time the page asks Play something (prices, purchases), unacknowledged purchases get acknowledged.
 */
public class DelegationService extends com.google.androidbrowserhelper.trusted.DelegationService {
    @Override
    public void onCreate() {
        super.onCreate();
        registerExtraCommandHandler(new AckHandler());
        registerExtraCommandHandler(new DigitalGoodsRequestHandler(getApplicationContext()));
        ackAll(getApplicationContext());
    }

    /** Never handles a command itself: it only starts the acknowledging, then lets Digital Goods answer. */
    static class AckHandler implements ExtraCommandHandler {
        @NonNull
        @Override
        public Bundle handleExtraCommand(Context context, String commandName, Bundle args,
                                         @Nullable TrustedWebActivityCallbackRemote callback) {
            if ("listPurchases".equals(commandName) || "getDetails".equals(commandName)) ackAll(context);
            Bundle b = new Bundle();
            b.putBoolean(EXTRA_COMMAND_SUCCESS, false);
            return b;
        }
    }

    static void ackAll(Context context) {
        final BillingClient client = BillingClient.newBuilder(context.getApplicationContext())
                .setListener((r, list) -> { })
                .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
                .build();
        client.startConnection(new BillingClientStateListener() {
            @Override
            public void onBillingSetupFinished(@NonNull BillingResult result) {
                if (result.getResponseCode() != BillingClient.BillingResponseCode.OK) { client.endConnection(); return; }
                client.queryPurchasesAsync(
                        QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.INAPP).build(),
                        (r, purchases) -> {
                            int[] left = {0};
                            for (Purchase p : purchases) {
                                if (p.getPurchaseState() == Purchase.PurchaseState.PURCHASED && !p.isAcknowledged()) left[0]++;
                            }
                            if (left[0] == 0) { client.endConnection(); return; }
                            for (Purchase p : purchases) {
                                if (p.getPurchaseState() != Purchase.PurchaseState.PURCHASED || p.isAcknowledged()) continue;
                                client.acknowledgePurchase(
                                        AcknowledgePurchaseParams.newBuilder().setPurchaseToken(p.getPurchaseToken()).build(),
                                        ar -> { if (--left[0] == 0) client.endConnection(); });
                            }
                        });
            }

            @Override
            public void onBillingServiceDisconnected() { }
        });
    }
}
