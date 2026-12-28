#!/usr/bin/env python3
"""App Store signing for the CI Mac, with the App Store Connect API key only.

  signing.py setup    → makes a temporary Apple Distribution certificate + an App Store provisioning profile,
                        puts them into a temporary keychain, and writes PROFILE_NAME / SIGN_IDS to $GITHUB_ENV
  signing.py cleanup  → revokes that certificate and deletes the profile (apps already uploaded are not affected)

Why: Xcode's automatic signing on CI wants a development certificate, which needs a registered test device,
and an unsigned archive loses the app's entitlements (Sign in with Apple). A team may hold only a few
distribution certificates, so each run removes the one it made.
"""
import base64, json, os, subprocess, sys, time
import jwt, requests

API = "https://api.appstoreconnect.apple.com/v1"
BUNDLE = "kr.jdmstudio.beatking"
TMP = os.environ.get("RUNNER_TEMP", "/tmp")
KC = os.path.join(TMP, "sign.keychain-db")
KC_PW = "ci-" + str(os.getpid())

def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                      open(os.environ["KEY"]).read(), algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

def call(m, p, body=None, params=None, ok=(200, 201, 204)):
    r = requests.request(m, API + p, params=params, json=body, headers={"Authorization": "Bearer " + token()})
    if r.status_code not in ok:
        print(f"!! {m} {p} -> {r.status_code}\n{r.text[:1500]}"); sys.exit(1)
    return r.json() if r.text else {}

def sh(*a, **k): return subprocess.run(a, check=True, **k)

def env(k, v):
    with open(os.environ.get("GITHUB_ENV", os.devnull), "a") as f: f.write(f"{k}={v}\n")

def setup():
    key = os.path.join(TMP, "dist.key"); csr = os.path.join(TMP, "dist.csr")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", csr, "-subj", "/CN=JDM CI/C=KR")
    csr_b64 = "".join(l for l in open(csr).read().splitlines() if "-----" not in l)
    cert = call("POST", "/certificates", {"data": {"type": "certificates",
                "attributes": {"certificateType": "DISTRIBUTION", "csrContent": csr_b64}}})["data"]
    env("SIGN_IDS", f"{cert['id']},")  # so cleanup revokes it even if a later step fails
    der = base64.b64decode(cert["attributes"]["certificateContent"])
    open(os.path.join(TMP, "dist.cer"), "wb").write(der)
    sh("openssl", "x509", "-inform", "DER", "-in", os.path.join(TMP, "dist.cer"), "-out", os.path.join(TMP, "dist.pem"))
    p12 = os.path.join(TMP, "dist.p12")
    args = ["-export", "-inkey", key, "-in", os.path.join(TMP, "dist.pem"), "-out", p12, "-passout", "pass:ci"]
    # OpenSSL 3 needs -legacy for a .p12 that macOS can import; LibreSSL (macOS's openssl) has no such flag
    if subprocess.run(["openssl", "pkcs12", "-legacy", *args], capture_output=True).returncode != 0:
        sh("openssl", "pkcs12", *args)

    bid = call("GET", "/bundleIds", params={"filter[identifier]": BUNDLE})["data"]
    bid = next(b for b in bid if b["attributes"]["identifier"] == BUNDLE)["id"]
    name = f"BeatKing AppStore CI {int(time.time())}"
    prof = call("POST", "/profiles", {"data": {"type": "profiles", "attributes": {"name": name, "profileType": "IOS_APP_STORE"},
                "relationships": {"bundleId": {"data": {"type": "bundleIds", "id": bid}},
                                  "certificates": {"data": [{"type": "certificates", "id": cert["id"]}]}}}})["data"]
    pdir = os.path.expanduser("~/Library/MobileDevice/Provisioning Profiles"); os.makedirs(pdir, exist_ok=True)
    open(os.path.join(pdir, prof["attributes"]["uuid"] + ".mobileprovision"), "wb").write(base64.b64decode(prof["attributes"]["profileContent"]))

    sh("security", "create-keychain", "-p", KC_PW, KC)
    sh("security", "set-keychain-settings", "-lut", "3600", KC)
    sh("security", "unlock-keychain", "-p", KC_PW, KC)
    sh("security", "import", p12, "-k", KC, "-P", "ci", "-A", "-t", "cert", "-f", "pkcs12")
    sh("security", "set-key-partition-list", "-S", "apple-tool:,apple:,codesign:", "-s", "-k", KC_PW, KC, stdout=subprocess.DEVNULL)
    old = subprocess.run(["security", "list-keychains", "-d", "user"], capture_output=True, text=True).stdout.split()
    sh("security", "list-keychains", "-d", "user", "-s", KC, *[o.strip('"') for o in old])
    for f in ("dist.key", "dist.p12"): os.remove(os.path.join(TMP, f))
    env("PROFILE_NAME", name); env("SIGN_IDS", f"{cert['id']},{prof['id']}"); env("SIGN_KEYCHAIN", KC)
    print("certificate", cert["id"], "profile", prof["id"], name)

def cleanup():
    ids = os.environ.get("SIGN_IDS", "")
    if ids:
        cid, pid = (ids.split(",") + [""])[:2]
        if pid: call("DELETE", f"/profiles/{pid}", ok=(204, 404, 409))
        if cid: call("DELETE", f"/certificates/{cid}", ok=(204, 404, 409))
        print("removed certificate", cid, "and profile", pid or "-")
    if os.path.exists(KC): subprocess.run(["security", "delete-keychain", KC])

def listing():
    for c in call("GET", "/certificates", params={"limit": 50})["data"]:
        a = c["attributes"]; print("cert", c["id"], a.get("certificateType"), a.get("name"), a.get("displayName"), a.get("expirationDate"))
    for p in call("GET", "/profiles", params={"limit": 50})["data"]:
        a = p["attributes"]; print("profile", p["id"], a.get("name"), a.get("profileType"), a.get("createdDate"))

def revoke(cid):
    call("DELETE", f"/certificates/{cid}", ok=(204, 404, 409)); print("revoked", cid)

cmd = sys.argv[1]
if cmd == "revoke": revoke(sys.argv[2])
else: {"setup": setup, "cleanup": cleanup, "list": listing}[cmd]()
