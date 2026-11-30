#!/usr/bin/env python3
"""App Store Connect: the two in-app purchases for JDM Pro (does not submit anything).

- kr.jdmstudio.scoreplayer.pro     non-consumable, ₩4,900 (Korea base price; other countries follow Apple's table)
- kr.jdmstudio.scoreplayer.trial7  non-consumable, ₩0, named "7일 무료 체험" (Apple 3.1.1: free trial for non-subscription apps)

Each item: Korean + English name/description, all countries, review screenshot, review note.
The price step needs the Paid Apps Agreement; if Apple refuses it, the rest is still saved and the script says so.
"""
import hashlib, os, sys, time
import jwt, requests

APP_ID = "6839452283"
V1, V2 = "https://api.appstoreconnect.apple.com/v1", "https://api.appstoreconnect.apple.com/v2"
SHOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "store", "iap-review.png")
PRIVATE = open(os.environ["KEY"]).read()

def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                      PRIVATE, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

class Refused(Exception): pass

def call(m, url, body=None, params=None, ok=(200, 201, 204), soft=False):
    r = requests.request(m, url, params=params, json=body, headers={"Authorization": "Bearer " + token()})
    if r.status_code not in ok:
        print(f"!! {m} {url.split('.com')[-1]} -> {r.status_code}\n{r.text[:1200]}")
        if soft: raise Refused(r.text)
        sys.exit(1)
    return r.json() if r.text else {}

ITEMS = [
    dict(pid="kr.jdmstudio.scoreplayer.pro", ref="JDM Pro (lifetime)", krw=4900, family=True,
         loc={"ko": ("JDM Pro", "구간 반복, 곡 무제한 저장, 학생에게 보내기를 계속 써요."),
              "en-US": ("JDM Pro", "Loop practice, unlimited saved songs and sharing, for good.")},
         note="One-time purchase that unlocks Pro: loop a section, save unlimited songs (free: 3), and send a synced score to a student. "
              "To see it: open the sample score (\"예시 악보로 둘러보기\") and tap the loop button; the Pro sheet shows Buy and Restore."),
    dict(pid="kr.jdmstudio.scoreplayer.trial7", ref="7-day free trial", krw=0, family=False,
         loc={"ko": ("7일 무료 체험", "Pro의 모든 기능을 7일 동안 무료로 써 봐요."),
              "en-US": ("7-day Trial", "Try every Pro feature free for 7 days.")},
         note="Free trial for this non-subscription app, set up as a ₩0 non-consumable as described in guideline 3.1.1. "
              "Its purchase date starts a 7-day Pro trial; after that the person can buy JDM Pro or keep using the free features."),
]

def iaps():
    return {i["attributes"]["productId"]: i for i in call("GET", f"{V1}/apps/{APP_ID}/inAppPurchasesV2", params={"limit": 50})["data"]}

def ensure_item(it, have):
    if it["pid"] in have:
        iid = have[it["pid"]]["id"]
    else:
        iid = call("POST", f"{V2}/inAppPurchases", {"data": {"type": "inAppPurchases", "attributes": {
            "name": it["ref"], "productId": it["pid"], "inAppPurchaseType": "NON_CONSUMABLE", "familySharable": it["family"]},
            "relationships": {"app": {"data": {"type": "apps", "id": APP_ID}}}}})["data"]["id"]
        print("created", it["pid"], iid)
    call("PATCH", f"{V2}/inAppPurchases/{iid}", {"data": {"type": "inAppPurchases", "id": iid,
         "attributes": {"reviewNote": it["note"], "familySharable": it["family"]}}})
    return iid

def localize(iid, it):
    have = {l["attributes"]["locale"]: l for l in call("GET", f"{V2}/inAppPurchases/{iid}/inAppPurchaseLocalizations")["data"]}
    for loc, (name, desc) in it["loc"].items():
        a = {"name": name, "description": desc}
        if loc in have:
            call("PATCH", f"{V1}/inAppPurchaseLocalizations/{have[loc]['id']}", {"data": {"type": "inAppPurchaseLocalizations", "id": have[loc]["id"], "attributes": a}})
        else:
            call("POST", f"{V1}/inAppPurchaseLocalizations", {"data": {"type": "inAppPurchaseLocalizations", "attributes": dict(a, locale=loc),
                 "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": iid}}}}})
    print("  names ko/en ok")

def availability(iid, terr):
    try:
        call("POST", f"{V1}/inAppPurchaseAvailabilities", {"data": {"type": "inAppPurchaseAvailabilities",
             "attributes": {"availableInNewTerritories": True},
             "relationships": {"inAppPurchase": {"data": {"type": "inAppPurchases", "id": iid}},
                               "availableTerritories": {"data": [{"type": "territories", "id": t} for t in terr]}}}}, soft=True)
        print("  all countries ok")
    except Refused:
        print("  availability: not set")

def price(iid, krw):
    try:
        pts, url, params = [], f"{V2}/inAppPurchases/{iid}/pricePoints", {"filter[territory]": "KOR", "limit": 200}
        while url:
            j = call("GET", url, params=params, soft=True); pts += j["data"]; url = j.get("links", {}).get("next"); params = None
        pt = next(p for p in pts if abs(float(p["attributes"]["customerPrice"]) - krw) < 0.5)
        call("POST", f"{V1}/inAppPurchasePriceSchedules", {"data": {"type": "inAppPurchasePriceSchedules", "relationships": {
            "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iid}},
            "baseTerritory": {"data": {"type": "territories", "id": "KOR"}},
            "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${p0}"}]}}},
            "included": [{"type": "inAppPurchasePrices", "id": "${p0}", "attributes": {"startDate": None},
                          "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pt["id"]}}}}]}, soft=True)
        print(f"  price ₩{krw:,} ok")
        return True
    except (Refused, StopIteration):
        print(f"  price ₩{krw:,}: not set yet (needs the Paid Apps Agreement)")
        return False

def screenshot(iid):
    cur = call("GET", f"{V2}/inAppPurchases/{iid}/appStoreReviewScreenshot", ok=(200, 404))
    if cur.get("data"):
        call("DELETE", f"{V1}/inAppPurchaseAppStoreReviewScreenshots/{cur['data']['id']}")
    data = open(SHOT, "rb").read()
    s = call("POST", f"{V1}/inAppPurchaseAppStoreReviewScreenshots", {"data": {"type": "inAppPurchaseAppStoreReviewScreenshots",
             "attributes": {"fileName": "pro-sheet.png", "fileSize": len(data)},
             "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": iid}}}}})["data"]
    for op in s["attributes"]["uploadOperations"]:
        h = {x["name"]: x["value"] for x in op.get("requestHeaders", [])}
        r = requests.request(op["method"], op["url"], headers=h, data=data[op["offset"]: op["offset"] + op["length"]])
        if r.status_code >= 300: print("upload failed", r.status_code); sys.exit(1)
    call("PATCH", f"{V1}/inAppPurchaseAppStoreReviewScreenshots/{s['id']}", {"data": {"type": "inAppPurchaseAppStoreReviewScreenshots",
         "id": s["id"], "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
    print("  review screenshot ok")

terr, url, params = [], f"{V1}/territories", {"limit": 200}
while url:
    j = call("GET", url, params=params); terr += [t["id"] for t in j["data"]]; url = j.get("links", {}).get("next"); params = None
have = iaps()
priced = True
for it in ITEMS:
    print("==", it["pid"])
    iid = ensure_item(it, have)
    localize(iid, it)
    availability(iid, terr)
    screenshot(iid)
    priced &= price(iid, it["krw"])
for pid, i in iaps().items():
    print("state", pid, i["attributes"].get("state"))
print("\nDONE" + ("" if priced else " (prices wait for the Paid Apps Agreement — run again after it is active)"))
