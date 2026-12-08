#!/usr/bin/env python3
"""App Store Connect: version 1.1.0 (login + JDM Pro monthly subscription).

STEP=prepare (default): make/fill the 1.1.0 page (text, what's new, build, review notes) and print what is still missing.
STEP=submit: also send the subscription (first one goes with this version) and the version to App Review.
App Privacy and the age-rating questions are answered in the website (not in the public API).
"""
import os, sys, time
import jwt, requests

APP_ID = "6839452283"
VER = "1.1.0"
SUB_PID = "kr.jdmstudio.scoreplayer.pro.monthly"
API = "https://api.appstoreconnect.apple.com/v1"
STEP = os.environ.get("STEP", "prepare")
PRIVATE = open(os.environ["KEY"]).read()

def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                      PRIVATE, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

def call(m, p, body=None, params=None, ok=(200, 201, 204), soft=False):
    url = p if p.startswith("http") else API + p
    r = requests.request(m, url, params=params, json=body, headers={"Authorization": "Bearer " + token()})
    if r.status_code not in ok:
        print(f"!! {m} {p} -> {r.status_code}\n{r.text[:2000]}")
        if soft: return None
        sys.exit(1)
    return r.json() if r.text else {}

def step(t): print(f"\n== {t}", flush=True)
def rel(t, i): return {"data": {"type": t, "id": i}}

EULA = "https://www.apple.com/legal/internet-services/itunes/dev/stdeula/"
PRIVACY = "https://wtg12342-hue.github.io/jdm-score/privacy.html"

DESCRIPTION = f"""드럼 치면서 악보 넘기기 힘드셨죠?
JDM 악보 플레이어는 악보를 읽고, 지금 치는 마디를 따라가며 알아서 넘겨 줘요.

■ 이런 걸 해요
• PDF·MusicXML 악보를 열면 마디와 박자표를 자동으로 읽어요
• 음원 파일이나 유튜브 영상에 맞춰 악보가 따라가요
• 도돌이표, 박자 변화도 그대로 따라가요
• 메트로놈, 예비박(진동으로도 알려 줘요), 속도 조절
• 파일 앱이나 공유하기에서 "JDM 악보"로 바로 열기
• 연주 중에는 화면이 꺼지지 않아요, 무음 모드에서도 소리가 나요
• 아이패드 큰 화면에서 두 장 보기

■ JDM Pro (월 구독)
• 구간 반복, 곡 무제한 저장 (무료는 3곡)
• 월 2,900원, 처음 구독하면 첫 7일 무료
• 결제는 Apple ID로 하고, 다음 결제 24시간 전까지 해지하지 않으면 매달 자동 갱신돼요
• 해지는 앱의 '구독 관리' 또는 설정 › Apple ID › 구독에서 언제든 할 수 있어요

■ 안심하세요
• 로그인 없이도 쓸 수 있어요 (로그인은 Apple·구글로, 원할 때만)
• 광고 없음
• 계정은 앱 안 '내 계정'에서 언제든 삭제할 수 있어요

이용약관(EULA): {EULA}
개인정보처리방침: {PRIVACY}

드럼 학원 원장이 수업에 쓰려고 직접 만든 앱이에요."""

WHATS_NEW = """• JDM Pro 월 구독이 생겼어요 (월 2,900원, 첫 7일 무료): 구간 반복, 곡 무제한 저장
• Apple·구글로 로그인할 수 있어요 (선택). 계정은 '내 계정'에서 언제든 삭제할 수 있어요
• 자잘한 개선"""

NOTES = """JDM Score Player is a practice tool for drummers: it reads a drum score (PDF or MusicXML) and follows a song bar by bar.

How to test (no login needed):
1. Close the how-to slides (X). On the start screen tap "예시 악보로 둘러보기" (sample score) and tap play.

What is new in 1.1:
- JDM Pro, an auto-renewable monthly subscription (kr.jdmstudio.scoreplayer.pro.monthly, ₩2,900, first week free
  through Apple's introductory offer). Pro unlocks loop practice and unlimited saved songs (free: 3).
  To see it: open the sample score and tap the loop button (or the gold "Pro" button). The Pro sheet shows the price,
  the free week, the auto-renewal terms, Terms of Use (EULA) and Privacy Policy links, and "구매 복원" (Restore).
  After subscribing, "구독 관리" opens Apple's manage-subscriptions sheet.
  All payments in the iPhone app go through Apple In-App Purchase; there are no links to other ways to pay.
- Optional sign-in with Apple or Google (top-right "로그인"), used to keep saved songs and notes in sync across the
  person's devices. Sign in with Apple is offered next to Google. The app works fully without signing in.
  Account deletion: 로그인 → 내 계정 → 계정 삭제 (deletes the account and its data; Apple tokens are revoked).

Other notes: videos play in the official YouTube embedded player. "JDM 드럼 스튜디오" and "드럼 강의" link to the
developer's in-person drum school (a physical service)."""

# ---------------------------------------------------------------- version
step(f"version {VER}")
vs = call("GET", f"/apps/{APP_ID}/appStoreVersions", params={"filter[platform]": "IOS", "limit": 20})["data"]
for v in vs: print(" ", v["attributes"]["versionString"], v["attributes"]["appStoreState"])
ver = next((v for v in vs if v["attributes"]["versionString"] == VER), None)
if not ver:
    ver = call("POST", "/appStoreVersions", {"data": {"type": "appStoreVersions",
          "attributes": {"platform": "IOS", "versionString": VER, "releaseType": "AFTER_APPROVAL"},
          "relationships": {"app": rel("apps", APP_ID)}}})["data"]
    print("  created")
VID = ver["id"]
state = ver["attributes"]["appStoreState"]
if state in ("WAITING_FOR_REVIEW", "IN_REVIEW", "READY_FOR_SALE", "PENDING_DEVELOPER_RELEASE"):
    print("already submitted:", state); sys.exit(0)
call("PATCH", f"/appStoreVersions/{VID}", {"data": {"type": "appStoreVersions", "id": VID,
     "attributes": {"copyright": "2026 JDM 드럼 스튜디오", "releaseType": "AFTER_APPROVAL"}}})

step("text (ko)")
locs = call("GET", f"/appStoreVersions/{VID}/appStoreVersionLocalizations")["data"]
loc = next((l for l in locs if l["attributes"]["locale"] == "ko"), None)
attrs = {"description": DESCRIPTION, "whatsNew": WHATS_NEW}
if loc:
    call("PATCH", f"/appStoreVersionLocalizations/{loc['id']}", {"data": {"type": "appStoreVersionLocalizations", "id": loc["id"], "attributes": attrs}})
else:
    loc = call("POST", "/appStoreVersionLocalizations", {"data": {"type": "appStoreVersionLocalizations",
          "attributes": dict(attrs, locale="ko", keywords="드럼,악보,드럼악보,악보넘기기,메트로놈,드럼연습,MusicXML,PDF악보,드럼레슨,커버",
                             supportUrl="https://wtg12342-hue.github.io/jdm-score/"),
          "relationships": {"appStoreVersion": rel("appStoreVersions", VID)}}})["data"]
LID = loc["id"]
sets = call("GET", f"/appStoreVersionLocalizations/{LID}/appScreenshotSets")["data"]
print("  screenshot sets:", [s["attributes"]["screenshotDisplayType"] for s in sets])

step("build")
builds = call("GET", "/builds", params={"filter[app]": APP_ID, "filter[preReleaseVersion.version]": VER,
              "sort": "-uploadedDate", "limit": 5})["data"]
for b in builds: print("  build", b["attributes"]["version"], b["attributes"]["processingState"], b["attributes"]["uploadedDate"])
want = os.environ.get("BUILD_NO", "")
ok = [b for b in builds if b["attributes"]["processingState"] == "VALID" and (not want or b["attributes"]["version"] == want)]
if not ok:
    print("no processed build to attach yet"); sys.exit(1)
b = ok[0]
call("PATCH", f"/appStoreVersions/{VID}/relationships/build", {"data": {"type": "builds", "id": b["id"]}})
print("  attached", b["attributes"]["version"])

step("review notes")
old = next((v for v in vs if v["attributes"]["versionString"] == "1.0.0"), None)
contact = {}
if old:
    od = call("GET", f"/appStoreVersions/{old['id']}/appStoreReviewDetail", ok=(200, 404))
    if od.get("data"):
        a = od["data"]["attributes"]
        contact = {k: a[k] for k in ("contactFirstName", "contactLastName", "contactPhone", "contactEmail") if a.get(k)}
ra = dict(contact, notes=NOTES, demoAccountRequired=False)
rd = call("GET", f"/appStoreVersions/{VID}/appStoreReviewDetail", ok=(200, 404))
if rd.get("data"):
    call("PATCH", f"/appStoreReviewDetails/{rd['data']['id']}", {"data": {"type": "appStoreReviewDetails", "id": rd["data"]["id"], "attributes": ra}})
else:
    call("POST", "/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": ra,
         "relationships": {"appStoreVersion": rel("appStoreVersions", VID)}}})
print("  ok")

step("subscription")
groups = call("GET", f"/apps/{APP_ID}/subscriptionGroups", params={"limit": 50})["data"]
sub = None
for g in groups:
    for s in call("GET", f"/subscriptionGroups/{g['id']}/subscriptions", params={"limit": 50})["data"]:
        if s["attributes"]["productId"] == SUB_PID: sub = s
if not sub: print("subscription missing"); sys.exit(1)
print("  state", sub["attributes"]["state"])

if STEP != "submit":
    print("\nPREPARED (not submitted)"); sys.exit(0)

step("submit")
gid = sub["relationships"]["group"]["data"]["id"] if sub.get("relationships", {}).get("group", {}).get("data") else None
if not gid:
    for g in groups:
        if any(x["id"] == sub["id"] for x in call("GET", f"/subscriptionGroups/{g['id']}/subscriptions", params={"limit": 50})["data"]): gid = g["id"]
r = call("POST", "/subscriptionGroupSubmissions", {"data": {"type": "subscriptionGroupSubmissions",
         "relationships": {"subscriptionGroup": rel("subscriptionGroups", gid)}}}, soft=True)
print("  subscription group sent with this version" if r else "  subscription group: see error above")
if sub["attributes"]["state"] in ("READY_TO_SUBMIT", "DEVELOPER_ACTION_NEEDED", "REJECTED"):
    r = call("POST", "/subscriptionSubmissions", {"data": {"type": "subscriptionSubmissions",
             "relationships": {"subscription": rel("subscriptions", sub["id"])}}}, soft=True)
    print("  subscription sent with this version" if r else "  subscription: see error above")
subs = call("GET", "/reviewSubmissions", params={"filter[app]": APP_ID, "filter[platform]": "IOS"})["data"]
if any(s["attributes"]["state"] in ("WAITING_FOR_REVIEW", "IN_REVIEW") for s in subs):
    print("already waiting for review"); sys.exit(0)
rs = next((s for s in subs if s["attributes"]["state"] == "READY_FOR_REVIEW"), None) or call("POST", "/reviewSubmissions",
     {"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"}, "relationships": {"app": rel("apps", APP_ID)}}})["data"]
RS = rs["id"]
items = call("GET", f"/reviewSubmissions/{RS}/items", params={"include": "appStoreVersion"})["data"]
if not any((i.get("relationships", {}).get("appStoreVersion", {}).get("data") or {}).get("id") == VID for i in items):
    call("POST", "/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {
         "reviewSubmission": rel("reviewSubmissions", RS), "appStoreVersion": rel("appStoreVersions", VID)}}})
r = call("PATCH", f"/reviewSubmissions/{RS}", {"data": {"type": "reviewSubmissions", "id": RS, "attributes": {"submitted": True}}})
print("SUBMITTED:", r["data"]["attributes"]["state"])
