#!/usr/bin/env python3
"""App Store Connect helper for 나는야 박자킹. usage: asc.py setup | meta | status | submit"""
import glob, hashlib, os, sys, time, jwt, requests
BUNDLE = "kr.jdmstudio.beatking"
API = "https://api.appstoreconnect.apple.com/v1"
PRIVATE = open(os.environ["KEY"]).read()
def token():
    n = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": n, "exp": n + 1100, "aud": "appstoreconnect-v1"}, PRIVATE, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})
def call(m, p, body=None, params=None, ok=(200, 201, 204), soft=False):
    r = requests.request(m, p if p.startswith("http") else API + p, params=params, json=body, headers={"Authorization": "Bearer " + token()})
    if r.status_code not in ok:
        print(f"!! {m} {p} -> {r.status_code}\n{r.text[:2500]}", flush=True)
        if soft: return None
        sys.exit(1)
    return r.json() if r.text else {}
def step(t): print(f"\n== {t}", flush=True)
def rel(t, i): return {"data": {"type": t, "id": i}}
def app():
    d = call("GET", "/apps", params={"filter[bundleId]": BUNDLE})["data"]
    return d[0] if d else None
def setup():
    step("bundle id")
    d = [b for b in call("GET", "/bundleIds", params={"filter[identifier]": BUNDLE})["data"] if b["attributes"]["identifier"] == BUNDLE]
    if d: print("exists", d[0]["id"])
    else:
        r = call("POST", "/bundleIds", {"data": {"type": "bundleIds", "attributes": {"identifier": BUNDLE, "name": "Beat King", "platform": "IOS"}}})
        print("created", r["data"]["id"])
    a = app(); print("app record:", a["id"] if a else "none yet")

APP = "6853089862"; DRUM = "6839452283"; VER = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "https://wtg12342-hue.github.io/jdm-score/beatking/"
KO = dict(name="나는야 박자킹", sub="햄스터와 쌓는 한 손가락 박자 게임", kw="리듬게임,박자,햄스터,쌓기,케이크,모모,한손게임,타이밍,캐주얼,옷입히기,꾸미기,클래식,혼자하는,미니게임,힐링,원터치",
  promo="모모가 가장 높이 뛰는 순간 톡! 박자에 맞춰 케이크를 쌓고 달까지 올라가요.",
  desc="""햄스터 모모가 폴짝! 가장 높이 뛰는 순간 화면을 톡 누르세요.
박자가 딱 맞으면 케이크가 그대로 쌓이고, 어긋나면 케이크가 좁아져요. 몇 층까지 갈 수 있을까요?

■ 한 손가락이면 돼요
• 누르기 하나로 끝나는 쉬운 조작, 한 판은 1~2분
• 높이 올라갈수록 노래가 빨라져요
• 연속으로 맞추면 피버! 케이크가 두 층씩 쌓여요

■ 모모 꾸미기
• 옷 102벌: 감자튀김, 붕어빵, 공룡, 곤룡포, 우주복까지
• 모자 36개, 얼굴 장식 24개
• 밟는 소리, 떨어지는 소리도 골라요: 뿅망치, 고무닭, 양 소리…

■ 귀에 익은 클래식
• 캐논, 터키 행진곡, 캉캉, 윌리엄 텔 서곡 등 7곡을 신나게 편곡했어요

■ 매일 새로운 재미
• 날마다 바뀌는 오늘 무대, 출석 선물, 도전 과제
• 내 기록 카드를 친구에게 보내서 겨뤄 보세요

■ 안심하세요
• 회원가입 없음, 앱 안 결제 없음
• 광고는 직접 고를 때만 나와요. 게임 중간에 끼어들지 않아요
• 인터넷이 없어도 할 수 있어요

드럼 학원 원장이 만든 박자 게임이에요.""")
EN = dict(name="Beat King: Hamster Stack", sub="One-tap rhythm stacking game", kw="rhythm,tap,timing,cake,tower,music,casual,cute,dress up,one hand,offline,classical,arcade,pet,momo",
  promo="Tap at the top of Momo's jump, stack cakes on the beat and climb to the moon.",
  desc="""Momo the hamster is jumping! Tap at the very top of the jump.
Hit the beat and the cake lands whole. Miss and it gets narrower. How high can you go?

ONE FINGER IS ENOUGH
• One tap controls, one or two minutes a run
• The music speeds up as you climb
• Chain perfect taps for a fever: two floors at a time

DRESS UP MOMO
• 102 outfits: french fries, dino, space suit, royal robe and more
• 36 hats and 24 face items
• Pick silly landing and falling sounds

CLASSICS YOU KNOW
• Seven lively remixes, including Canon, Turkish March, Can-Can and William Tell

EVERY DAY
• A new daily stage, attendance gifts and quests
• Send your score card to a friend

NO WORRIES
• No sign-up and no in-app purchases
• Ads play only when you choose one, never in the middle of a run
• Works offline

Made by the owner of a drum school in Korea.""")
NOTES = """Beat King is a one-tap rhythm stacking game. No login is needed and there are no in-app purchases.

How to play
1. Close the daily gift sheet if it appears (bottom orange button), then tap the big orange button (Play).
2. Tap anywhere when the hamster is at the TOP of the jump. On the beat, the cake lands whole; off the beat, it is trimmed. The run ends when the cake is gone or the time bar runs out.
3. The yellow button on the start screen opens the wardrobe (outfits, hats, face items, sounds) bought with coins earned by playing. Coins cannot be bought.
The last small button on the start screen switches between Korean and English.

Ads
- Only rewarded video ads from Google AdMob, and only after the player taps a green "Watch ad" button (double coins, continue once, some items, double daily gift). There are no banners, no interstitials and no ads during play.
- We request non-personalized ads rated G. The app does not use the IDFA and does not track, so there is no App Tracking Transparency prompt.
- This is a new AdMob app, so ads may not fill during review. When no ad is available, the game gives the reward for free and says so.

Everything (art, music, code) is inside the app and it works offline; it is not a website wrapper. Native features: rewarded ads, haptics on each landing, the iOS share sheet for score cards, saving progress on the device, keeping the screen awake during a run. The music consists of our own arrangements of public-domain classical pieces.
The privacy policy is under 내 기록 (My records) in the app: """ + SITE + """privacy.html"""
EXCLUDE = set("AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE ISL NOR GBR CHE CHN VNM".split())

def upload_set(lid, display, files):
    sets = call("GET", f"/appStoreVersionLocalizations/{lid}/appScreenshotSets")["data"]
    x = next((x for x in sets if x["attributes"]["screenshotDisplayType"] == display), None)
    if x:
        for shot in call("GET", f"/appScreenshotSets/{x['id']}/appScreenshots")["data"]: call("DELETE", f"/appScreenshots/{shot['id']}")
    else:
        x = call("POST", "/appScreenshotSets", {"data": {"type": "appScreenshotSets", "attributes": {"screenshotDisplayType": display}, "relationships": {"appStoreVersionLocalization": rel("appStoreVersionLocalizations", lid)}}})["data"]
    for fn in files:
        data = open(fn, "rb").read()
        shot = call("POST", "/appScreenshots", {"data": {"type": "appScreenshots", "attributes": {"fileName": os.path.basename(fn), "fileSize": len(data)}, "relationships": {"appScreenshotSet": rel("appScreenshotSets", x["id"])}}})["data"]
        for op in shot["attributes"]["uploadOperations"]:
            r = requests.request(op["method"], op["url"], headers={h["name"]: h["value"] for h in op.get("requestHeaders", [])}, data=data[op["offset"]:op["offset"] + op["length"]])
            if r.status_code >= 300: print("upload part failed", r.status_code); sys.exit(1)
        call("PATCH", f"/appScreenshots/{shot['id']}", {"data": {"type": "appScreenshots", "id": shot["id"], "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
        print("  uploaded", os.path.basename(fn))

def version():
    vs = call("GET", f"/apps/{APP}/appStoreVersions", params={"filter[platform]": "IOS", "limit": 5})["data"]
    v = vs[0]; print("version", v["attributes"]["versionString"], v["attributes"]["appStoreState"]); return v

def patch(t, i, a, soft=False): return call("PATCH", f"/{t}/{i}", {"data": {"type": t, "id": i, "attributes": a}}, soft=soft)

def age(iid=None):
    iid = iid or call("GET", f"/apps/{APP}/appInfos")["data"][0]["id"]
    step("age rating")
    ar = call("GET", f"/appInfos/{iid}/ageRatingDeclaration", soft=True)
    if ar:
        cur = ar["data"]["attributes"]; print("  before", cur)
        enums = ["alcoholTobaccoOrDrugUseOrReferences", "contests", "gamblingSimulated", "gunsOrOtherWeapons", "horrorOrFearThemes", "matureOrSuggestiveThemes", "medicalOrTreatmentInformation", "profanityOrCrudeHumor", "sexualContentGraphicAndNudity", "sexualContentOrNudity", "violenceCartoonOrFantasy", "violenceRealistic", "violenceRealisticProlongedGraphicOrSadistic"]
        new = {q: ("NONE" if q in enums else (True if q == "advertising" else False)) for q in cur if q in enums or q in ("advertising", "gambling", "lootBox", "unrestrictedWebAccess", "ageAssurance", "healthOrWellnessTopics", "messagingAndChat", "parentalControls", "userGeneratedContent", "datingAndRelationships", "sharedLocation", "socialMedia", "socialMediaAgeRestricted")}
        print("  not answered here:", [q for q in cur if q not in new])
        r = patch("ageRatingDeclarations", ar["data"]["id"], new, soft=True)
        if r: print("  after", r["data"]["attributes"])

def meta():
    v = version(); vid = v["id"]
    patch("appStoreVersions", vid, {"versionString": VER, "copyright": "2026 JDM 드럼 스튜디오", "releaseType": "AFTER_APPROVAL"})
    patch("apps", APP, {"contentRightsDeclaration": "DOES_NOT_USE_THIRD_PARTY_CONTENT"}, soft=True)
    infos = call("GET", f"/apps/{APP}/appInfos")["data"]; iid = infos[0]["id"]
    step("categories")
    call("PATCH", f"/appInfos/{iid}", {"data": {"type": "appInfos", "id": iid, "relationships": {"primaryCategory": rel("appCategories", "GAMES"), "primarySubcategoryOne": rel("appCategories", "GAMES_MUSIC"), "primarySubcategoryTwo": rel("appCategories", "GAMES_CASUAL")}}}, soft=True)
    il = {l["attributes"]["locale"]: l["id"] for l in call("GET", f"/appInfos/{iid}/appInfoLocalizations")["data"]}
    vl = {l["attributes"]["locale"]: l["id"] for l in call("GET", f"/appStoreVersions/{vid}/appStoreVersionLocalizations")["data"]}
    for loc, T, k in (("ko", KO, "ko"), ("en-US", EN, "en")):
        step("text " + loc)
        ia = {"name": T["name"], "subtitle": T["sub"], "privacyPolicyUrl": SITE + "privacy.html"}
        if loc in il: patch("appInfoLocalizations", il[loc], ia)
        else: call("POST", "/appInfoLocalizations", {"data": {"type": "appInfoLocalizations", "attributes": dict(ia, locale=loc), "relationships": {"appInfo": rel("appInfos", iid)}}})
        vl = {l["attributes"]["locale"]: l["id"] for l in call("GET", f"/appStoreVersions/{vid}/appStoreVersionLocalizations")["data"]}
        va = {"description": T["desc"], "keywords": T["kw"], "promotionalText": T["promo"], "supportUrl": SITE, "marketingUrl": SITE}
        if loc in vl: patch("appStoreVersionLocalizations", vl[loc], va)
        else: vl[loc] = call("POST", "/appStoreVersionLocalizations", {"data": {"type": "appStoreVersionLocalizations", "attributes": dict(va, locale=loc), "relationships": {"appStoreVersion": rel("appStoreVersions", vid)}}})["data"]["id"]
        upload_set(vl[loc], "APP_IPHONE_67", sorted(glob.glob(os.path.join(HERE, "store", k + "-*.png"))))
    step("review contact (same as the drum app) and notes")
    contact = {}
    for o in call("GET", f"/apps/{DRUM}/appStoreVersions", params={"limit": 10})["data"]:
        d = call("GET", f"/appStoreVersions/{o['id']}/appStoreReviewDetail", ok=(200, 404)).get("data")
        if d and d["attributes"].get("contactPhone"):
            contact = {q: d["attributes"][q] for q in ("contactFirstName", "contactLastName", "contactPhone", "contactEmail")}; break
    print("  contact found:", bool(contact))
    ra = dict(contact, notes=NOTES, demoAccountRequired=False)
    d = call("GET", f"/appStoreVersions/{vid}/appStoreReviewDetail", ok=(200, 404)).get("data")
    if d: patch("appStoreReviewDetails", d["id"], ra)
    else: call("POST", "/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": ra, "relationships": {"appStoreVersion": rel("appStoreVersions", vid)}}})
    age(iid)
    step("price: free")
    pts = call("GET", f"/apps/{APP}/appPricePoints", params={"filter[territory]": "USA", "limit": 200})["data"]
    free = next(p for p in pts if float(p["attributes"]["customerPrice"]) == 0)
    r = call("POST", "/appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {"app": rel("apps", APP), "baseTerritory": rel("territories", "USA"), "manualPrices": {"data": [{"type": "appPrices", "id": "${p0}"}]}}},
        "included": [{"type": "appPrices", "id": "${p0}", "attributes": {"startDate": None}, "relationships": {"appPricePoint": rel("appPricePoints", free["id"])}}]}, soft=True)
    print("  ok" if r else "  see above")
    step("countries")
    terr = [t["id"] for t in call("GET", "/territories", params={"limit": 200})["data"]]
    have = call("GET", f"/apps/{APP}/appAvailabilityV2", ok=(200, 404), soft=True)
    if have and have.get("data"): print("  already set")
    else:
        r = call("POST", "https://api.appstoreconnect.apple.com/v2/appAvailabilities", {"data": {"type": "appAvailabilities", "attributes": {"availableInNewTerritories": False}, "relationships": {"app": rel("apps", APP), "territoryAvailabilities": {"data": [{"type": "territoryAvailabilities", "id": "${%s}" % t} for t in terr]}}},
            "included": [{"type": "territoryAvailabilities", "id": "${%s}" % t, "attributes": {"available": t not in EXCLUDE}, "relationships": {"territory": rel("territories", t)}} for t in terr]}, soft=True)
        print("  available in", len([t for t in terr if t not in EXCLUDE]), "of", len(terr) if r else "failed")
    status()

def builds():
    b = call("GET", "/builds", params={"filter[app]": APP, "sort": "-uploadedDate", "limit": 5})["data"]
    for x in b: print("  build", x["attributes"]["version"], x["attributes"]["processingState"], x["attributes"].get("usesNonExemptEncryption"))
    return b

def status():
    step("status"); v = version(); builds()
    b = call("GET", f"/appStoreVersions/{v['id']}/build", soft=True); print("  attached build", b and b.get("data") and b["data"]["attributes"]["version"])
    for l in call("GET", f"/appStoreVersions/{v['id']}/appStoreVersionLocalizations")["data"]:
        for x in call("GET", f"/appStoreVersionLocalizations/{l['id']}/appScreenshotSets")["data"]:
            print("  shots", l["attributes"]["locale"], x["attributes"]["screenshotDisplayType"], [(q["attributes"]["fileName"], (q["attributes"].get("assetDeliveryState") or {}).get("state")) for q in call("GET", f"/appScreenshotSets/{x['id']}/appScreenshots")["data"]])
    for i in call("GET", f"/apps/{APP}/appInfos")["data"]:
        print("  rating", i["attributes"].get("appStoreAgeRating"), i["attributes"].get("koreaAgeRating"), i["attributes"].get("state"))
        for l in call("GET", f"/appInfos/{i['id']}/appInfoLocalizations")["data"]: print("  name", l["attributes"]["locale"], l["attributes"]["name"], "/", l["attributes"]["subtitle"], l["attributes"]["privacyPolicyUrl"])
    for x in call("GET", "/reviewSubmissions", params={"filter[app]": APP, "filter[platform]": "IOS"})["data"]: print("  review", x["attributes"]["state"], x["attributes"].get("submittedDate"))

def submit():
    vid = version()["id"]; step("build")
    want = open(os.path.join(HERE, "step")).read().split()[1]
    for n in range(40):
        ok = [b for b in builds() if b["attributes"]["processingState"] == "VALID" and b["attributes"]["version"] == want]
        if ok: break
        time.sleep(45)
    else: print("build not ready"); sys.exit(1)
    call("PATCH", f"/appStoreVersions/{vid}/relationships/build", {"data": {"type": "builds", "id": ok[0]["id"]}}); print("  attached", want)
    if open(os.path.join(HERE, "step")).read().split()[2:3] != ["send"]: print("not sent yet"); return
    step("submit")
    subs = call("GET", "/reviewSubmissions", params={"filter[app]": APP, "filter[platform]": "IOS"})["data"]
    rs = next((x for x in subs if x["attributes"]["state"] == "READY_FOR_REVIEW"), None) or call("POST", "/reviewSubmissions", {"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"}, "relationships": {"app": rel("apps", APP)}}})["data"]
    items = call("GET", f"/reviewSubmissions/{rs['id']}/items")["data"]
    if not items: call("POST", "/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {"reviewSubmission": rel("reviewSubmissions", rs["id"]), "appStoreVersion": rel("appStoreVersions", vid)}}})
    r = patch("reviewSubmissions", rs["id"], {"submitted": True}); print("SUBMITTED:", r["data"]["attributes"]["state"])

if __name__ == "__main__": {"setup": setup, "meta": meta, "age": age, "status": status, "submit": submit}[sys.argv[1]]()
