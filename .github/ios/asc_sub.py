#!/usr/bin/env python3
"""App Store Connect: JDM Pro as a monthly auto-renewable subscription (does not submit anything).

- group "JDM Pro" (ko/en display name)
- kr.jdmstudio.scoreplayer.pro.monthly: 1 month, ₩2,900 in Korea (other countries: Apple's equalized prices)
- introductory offer: first week free, every country
- ko/en name + description, review screenshot and note
Run again any time: what already exists is kept and updated.
"""
import hashlib, os, sys, time
import jwt, requests

APP_ID = "6839452283"
PID = "kr.jdmstudio.scoreplayer.pro.monthly"
KRW = 2900
V1 = "https://api.appstoreconnect.apple.com/v1"
SHOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "store", "sub-review.png")
PRIVATE = open(os.environ["KEY"]).read()
NOTE = ("Monthly auto-renewable subscription (₩2,900, first 7 days free for new subscribers) that unlocks Pro: "
        "loop a section and save unlimited songs (free: 3). To see it: open the sample score (\"예시 악보로 둘러보기\") "
        "and tap the loop button. The Pro sheet shows the price, the free week, auto-renewal terms, Terms of Use (EULA) "
        "and Privacy Policy links, Restore, and '구독 관리' (Apple's manage subscriptions sheet) once subscribed.")

def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                      PRIVATE, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

class Refused(Exception): pass

def call(m, url, body=None, params=None, ok=(200, 201, 204), soft=False):
    if not url.startswith("http"): url = V1 + url
    r = requests.request(m, url, params=params, json=body, headers={"Authorization": "Bearer " + token()})
    if r.status_code not in ok:
        print(f"!! {m} {url.split('.com')[-1]} -> {r.status_code}\n{r.text[:1500]}")
        if soft: raise Refused(r.text)
        sys.exit(1)
    return r.json() if r.text else {}

def all_pages(url, params=None):
    out = []
    while url:
        j = call("GET", url, params=params); out += j["data"]; url = j.get("links", {}).get("next"); params = None
    return out

def rel(t, i): return {"data": {"type": t, "id": i}}

# ---- group ----
groups = all_pages(f"/apps/{APP_ID}/subscriptionGroups", {"limit": 50})
g = next((x for x in groups if x["attributes"]["referenceName"] == "JDM Pro"), None)
gid = g["id"] if g else call("POST", "/subscriptionGroups", {"data": {"type": "subscriptionGroups",
      "attributes": {"referenceName": "JDM Pro"}, "relationships": {"app": rel("apps", APP_ID)}}})["data"]["id"]
print("group", gid)
have = {l["attributes"]["locale"]: l for l in all_pages(f"/subscriptionGroups/{gid}/subscriptionGroupLocalizations")}
for loc, name in {"ko": "JDM Pro", "en-US": "JDM Pro"}.items():
    if loc not in have:
        call("POST", "/subscriptionGroupLocalizations", {"data": {"type": "subscriptionGroupLocalizations",
             "attributes": {"locale": loc, "name": name, "customAppName": "JDM 악보" if loc == "ko" else "JDM Score"},
             "relationships": {"subscriptionGroup": rel("subscriptionGroups", gid)}}})
print("  group names ok")

# ---- subscription ----
subs = all_pages(f"/subscriptionGroups/{gid}/subscriptions", {"limit": 50})
s = next((x for x in subs if x["attributes"]["productId"] == PID), None)
if s:
    sid = s["id"]
    call("PATCH", f"/subscriptions/{sid}", {"data": {"type": "subscriptions", "id": sid, "attributes": {"reviewNote": NOTE}}})
else:
    sid = call("POST", "/subscriptions", {"data": {"type": "subscriptions", "attributes": {
        "name": "JDM Pro monthly", "productId": PID, "subscriptionPeriod": "ONE_MONTH", "familySharable": False,
        "reviewNote": NOTE, "groupLevel": 1}, "relationships": {"group": rel("subscriptionGroups", gid)}}})["data"]["id"]
print("subscription", sid)

have = {l["attributes"]["locale"]: l for l in all_pages(f"/subscriptions/{sid}/subscriptionLocalizations")}
for loc, (name, desc) in {"ko": ("JDM Pro 월 구독", "구간 반복과 곡 무제한 저장. 첫 7일 무료."),
                          "en-US": ("JDM Pro Monthly", "Loop practice and unlimited songs. First week free.")}.items():
    a = {"name": name, "description": desc}
    if loc in have:
        call("PATCH", f"/subscriptionLocalizations/{have[loc]['id']}", {"data": {"type": "subscriptionLocalizations", "id": have[loc]["id"], "attributes": a}})
    else:
        call("POST", "/subscriptionLocalizations", {"data": {"type": "subscriptionLocalizations", "attributes": dict(a, locale=loc),
             "relationships": {"subscription": rel("subscriptions", sid)}}})
print("  names ko/en ok")

# ---- where it is sold ----
terr = [t["id"] for t in all_pages("/territories", {"limit": 200})]
try:
    call("POST", "/subscriptionAvailabilities", {"data": {"type": "subscriptionAvailabilities",
         "attributes": {"availableInNewTerritories": True},
         "relationships": {"subscription": rel("subscriptions", sid),
                           "availableTerritories": {"data": [{"type": "territories", "id": t} for t in terr]}}}}, soft=True)
    print("  all countries ok")
except Refused:
    print("  availability: kept as it was")

# ---- price: ₩2,900 in Korea, Apple's equalized price elsewhere ----
pts = all_pages(f"/subscriptions/{sid}/pricePoints", {"filter[territory]": "KOR", "limit": 200})
krw = sorted({float(p["attributes"]["customerPrice"]) for p in pts})
pt = next((p for p in pts if abs(float(p["attributes"]["customerPrice"]) - KRW) < 0.5), None)
if not pt:
    print("no ₩2,900 price point; nearest:", [k for k in krw if 2000 <= k <= 4000]); sys.exit(1)
existing = all_pages(f"/subscriptions/{sid}/prices", {"limit": 200, "include": "territory"})
priced = {p["relationships"]["territory"]["data"]["id"] for p in existing if p.get("relationships", {}).get("territory", {}).get("data")}
def set_price(point_id, t):
    call("POST", "/subscriptionPrices", {"data": {"type": "subscriptionPrices", "attributes": {"startDate": None, "preserveCurrentPrice": False},
         "relationships": {"subscription": rel("subscriptions", sid), "subscriptionPricePoint": rel("subscriptionPricePoints", point_id),
                           "territory": rel("territories", t)}}}, soft=True)
if "KOR" not in priced:
    set_price(pt["id"], "KOR")
eq = all_pages(f"/subscriptionPricePoints/{pt['id']}/equalizations", {"limit": 200, "include": "territory"})
n = bad = 0
for p in eq:
    t = p["relationships"]["territory"]["data"]["id"]
    if t in priced or t == "KOR": continue
    try: set_price(p["id"], t); n += 1
    except Refused: bad += 1
print(f"  price ₩{KRW:,} in Korea ok, {n} more countries set" + (f", {bad} refused" if bad else ""))

# ---- first week free ----
offers = all_pages(f"/subscriptions/{sid}/introductoryOffers", {"limit": 200, "include": "territory"})
done = {o["relationships"]["territory"]["data"]["id"] for o in offers if o.get("relationships", {}).get("territory", {}).get("data")}
m = bad = 0
for t in terr:
    if t in done: continue
    try:
        call("POST", "/subscriptionIntroductoryOffers", {"data": {"type": "subscriptionIntroductoryOffers",
             "attributes": {"duration": "ONE_WEEK", "offerMode": "FREE_TRIAL", "numberOfPeriods": 1, "startDate": None},
             "relationships": {"subscription": rel("subscriptions", sid), "territory": rel("territories", t)}}}, soft=True)
        m += 1
    except Refused: bad += 1
print(f"  free week: {m} countries added ({len(done)} already)" + (f", {bad} refused" if bad else ""))

# ---- review screenshot ----
cur = call("GET", f"/subscriptions/{sid}/appStoreReviewScreenshot", ok=(200, 404))
if cur.get("data"):
    call("DELETE", f"/subscriptionAppStoreReviewScreenshots/{cur['data']['id']}")
data = open(SHOT, "rb").read()
sh = call("POST", "/subscriptionAppStoreReviewScreenshots", {"data": {"type": "subscriptionAppStoreReviewScreenshots",
          "attributes": {"fileName": "pro-sub.png", "fileSize": len(data)}, "relationships": {"subscription": rel("subscriptions", sid)}}})["data"]
for op in sh["attributes"]["uploadOperations"]:
    h = {x["name"]: x["value"] for x in op.get("requestHeaders", [])}
    r = requests.request(op["method"], op["url"], headers=h, data=data[op["offset"]: op["offset"] + op["length"]])
    if r.status_code >= 300: print("upload failed", r.status_code); sys.exit(1)
call("PATCH", f"/subscriptionAppStoreReviewScreenshots/{sh['id']}", {"data": {"type": "subscriptionAppStoreReviewScreenshots",
     "id": sh["id"], "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
print("  review screenshot ok")

print("state", call("GET", f"/subscriptions/{sid}")["data"]["attributes"].get("state"))
print("DONE")
