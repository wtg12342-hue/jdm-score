#!/usr/bin/env python3
"""Submit iOS version 1.0.0 for App Review (reuses an open draft submission if one exists)."""
import os, sys, time, jwt, requests

APP_ID = "6839452283"
API = "https://api.appstoreconnect.apple.com/v1"
PRIVATE = open(os.environ["KEY"]).read()

def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                      PRIVATE, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

def call(m, p, body=None, params=None, ok=(200, 201, 204)):
    r = requests.request(m, API + p, params=params, json=body, headers={"Authorization": "Bearer " + token()})
    if r.status_code not in ok:
        print(f"!! {m} {p} -> {r.status_code}\n{r.text[:2000]}"); sys.exit(1)
    return r.json() if r.text else {}

vs = call("GET", f"/apps/{APP_ID}/appStoreVersions", params={"filter[platform]": "IOS"})["data"]
for v in vs: print("version", v["attributes"]["versionString"], v["attributes"]["appStoreState"])
ver = next(v for v in vs if v["attributes"]["versionString"] == "1.0.0")
state = ver["attributes"]["appStoreState"]
if state in ("WAITING_FOR_REVIEW", "IN_REVIEW", "READY_FOR_SALE", "PENDING_DEVELOPER_RELEASE"):
    print("already submitted:", state); sys.exit(0)

subs = call("GET", "/reviewSubmissions", params={"filter[app]": APP_ID, "filter[platform]": "IOS"})["data"]
for s in subs: print("submission", s["id"], s["attributes"]["state"])
if any(s["attributes"]["state"] in ("WAITING_FOR_REVIEW", "IN_REVIEW") for s in subs):
    print("already waiting for review"); sys.exit(0)
sub = next((s for s in subs if s["attributes"]["state"] == "READY_FOR_REVIEW"), None)
if not sub:
    sub = call("POST", "/reviewSubmissions", {"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"},
               "relationships": {"app": {"data": {"type": "apps", "id": APP_ID}}}}})["data"]
SID = sub["id"]
items = call("GET", f"/reviewSubmissions/{SID}/items")["data"]
if not items:
    call("POST", "/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {
         "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": SID}},
         "appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver["id"]}}}}})
r = call("PATCH", f"/reviewSubmissions/{SID}", {"data": {"type": "reviewSubmissions", "id": SID, "attributes": {"submitted": True}}})
print("SUBMITTED:", r["data"]["attributes"]["state"])
