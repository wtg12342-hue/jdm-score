#!/usr/bin/env python3
"""App Store Connect helper for 나는야 박자킹. usage: asc.py setup | status"""
import os, sys, time, jwt, requests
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
if __name__ == "__main__": {"setup": setup}[sys.argv[1]]()
