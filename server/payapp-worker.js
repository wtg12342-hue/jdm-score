/* JDM Pro 웹 구독 서버 (Cloudflare Worker, 무료 요금제로 충분)
   - POST /payapp : 페이앱이 결제 결과를 알려 주는 곳(feedbackurl). 진짜 페이앱 통보인지 확인하고,
                    결제가 되면 Firestore users/{uid}/billing/pro 에 "언제까지 Pro"를 적어요.
   - POST /cancel : 앱의 '구독 해지' 버튼. 로그인 토큰으로 본인 확인 후 페이앱 정기결제를 해지해요.
   비밀값은 모두 Worker 비밀(secret)로만 넣어요. 이 파일은 공개 저장소에 있어도 괜찮아요.
     PAYAPP_USERID, PAYAPP_LINKKEY, PAYAPP_LINKVAL, PAYAPP_REQUESTKEY   (페이앱 판매자 관리 → 설정 → 연동 정보)
     GCP_SA_EMAIL, GCP_SA_KEY                                            (Firebase 서비스 계정: client_email, private_key)
   일반 값(vars): FIREBASE_PROJECT=jdm-score-778b3, PRICE=2900, ALLOW_ORIGIN=https://wtg12342-hue.github.io */

const PAYAPP_API = 'https://api.payapp.kr/oapi/apiLoad.html';
const DAY = 864e5;

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const cors = { 'Access-Control-Allow-Origin': env.ALLOW_ORIGIN || '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    try {
      if (url.pathname === '/payapp' && req.method === 'POST') return await feedback(req, env);
      if (url.pathname === '/cancel' && req.method === 'POST') return json(await cancel(req, env), 200, cors);
      if (url.pathname === '/') return new Response('JDM Pro server OK');
      return new Response('not found', { status: 404 });
    } catch (e) {
      console.log('error', e && e.stack || e);
      if (url.pathname === '/payapp') return new Response('FAIL', { status: 500 });
      return json({ ok: false, error: String(e && e.message || e) }, 500, cors);
    }
  }
};

const json = (o, s, h) => new Response(JSON.stringify(o), { status: s || 200, headers: { 'Content-Type': 'application/json; charset=utf-8', ...(h || {}) } });
const hex = buf => [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
const sha256 = async s => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));
const UID_RE = /^[A-Za-z0-9_-]{6,128}$/;

/* ---------- 1) 페이앱 결과 통보 ---------- */
async function feedback(req, env) {
  const f = Object.fromEntries(new URLSearchParams(await req.text()));
  // 진짜 페이앱 통보인지: 판매자 아이디·연동 KEY·연동 VALUE가 우리 값과 같아야 해요
  if (f.userid !== env.PAYAPP_USERID || f.linkkey !== env.PAYAPP_LINKKEY || f.linkval !== env.PAYAPP_LINKVAL) {
    console.log('bad link values'); return new Response('FAIL', { status: 403 });
  }
  // 결제·취소 통보에는 hash가 붙어요: sha256(userid + responsedate + requestkey)
  if (f.hash && f.responsedate) {
    const h = await sha256(f.userid + f.responsedate + env.PAYAPP_REQUESTKEY);
    if (h.toLowerCase() !== String(f.hash).toLowerCase()) { console.log('bad hash'); return new Response('FAIL', { status: 403 }); }
  }
  const uid = f.var1 || '';
  if (!UID_RE.test(uid)) { console.log('bad uid'); return new Response('FAIL', { status: 400 }); }
  const st = Number(f.pay_state);
  const price = Number(f.price || f.goodprice || 0);
  if (st === 1) return new Response('SUCCESS');                 // 결제 요청이 만들어짐 (JS 방식은 이때도 SUCCESS가 있어야 진행)
  if (st === 4) {                                                // 결제 완료 (첫 결제와 매달 결제 모두)
    if (price !== Number(env.PRICE || 2900)) { console.log('bad price', price); return new Response('FAIL', { status: 400 }); }
    const cur = await fsGet(env, uid);
    if (cur && cur.mul && cur.mul.includes(String(f.mul_no))) return new Response('SUCCESS'); // 같은 통보가 또 옴
    const until = Math.max((cur && cur.until) || 0, Date.now() + 33 * DAY);   // 결제한 날부터 한 달 + 이틀 여유 (다음 결제가 하루 이틀 늦어도 안 끊기게)
    const mul = [String(f.mul_no), ...((cur && cur.mul) || [])].slice(0, 24);
    await fsSet(env, uid, { active: true, until, rebill_no: String(f.rebill_no || (cur && cur.rebill_no) || ''), mul, price, canceled: !!(cur && cur.canceled && f.rebill_no === cur.rebill_no), updated: Date.now() });
    return new Response('SUCCESS');
  }
  if (st === 9 || st === 64 || st === 70 || st === 71) {         // 승인 취소·환불: 그 결제로 늘린 기간을 거둬요
    const cur = await fsGet(env, uid);
    if (cur && cur.mul && cur.mul[0] === String(f.mul_no)) await fsSet(env, uid, { ...cur, active: false, until: Date.now(), updated: Date.now() });
    return new Response('SUCCESS');
  }
  return new Response('SUCCESS');                                 // 8/32 요청 취소, 10 대기, 99 실패 등: 상태만 받고 끝
}

/* ---------- 2) 구독 해지 ---------- */
async function cancel(req, env) {
  const tok = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  const uid = await verifyIdToken(tok, env.FIREBASE_PROJECT);
  const cur = await fsGet(env, uid);
  if (!cur || !cur.rebill_no) return { ok: false, error: 'no-subscription' };
  if (cur.canceled) return { ok: true, already: true, until: cur.until };
  const requestdate = kstStamp();
  const body = new URLSearchParams({ cmd: 'rebillCancel', userid: env.PAYAPP_USERID, rebill_no: cur.rebill_no, linkkey: env.PAYAPP_LINKKEY,
    requestdate, hash: await sha256(env.PAYAPP_USERID + requestdate + env.PAYAPP_REQUESTKEY) });
  const r = await fetch(PAYAPP_API, { method: 'POST', body, headers: { 'Content-Type': 'application/x-www-form-urlencoded' } });
  const res = Object.fromEntries(new URLSearchParams(await r.text()));
  if (res.state !== '1') return { ok: false, error: res.errorMessage || 'payapp' };
  await fsSet(env, uid, { ...cur, canceled: true, updated: Date.now() });   // 이미 낸 달(until)까지는 계속 Pro
  return { ok: true, until: cur.until };
}

function kstStamp() {
  const d = new Date(Date.now() + 9 * 3600e3), p = n => String(n).padStart(2, '0');
  return d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds());
}

/* ---------- Firebase 로그인 토큰 확인 (구글 공개키로 서명 검사) ---------- */
let jwks = null, jwksAt = 0;
async function verifyIdToken(tok, project) {
  const [h, p, s] = String(tok).split('.');
  if (!s) throw new Error('login-required');
  const dec = x => JSON.parse(new TextDecoder().decode(b64u(x)));
  const head = dec(h), pay = dec(p), now = Date.now() / 1000;
  if (head.alg !== 'RS256') throw new Error('bad-token');
  if (pay.aud !== project || pay.iss !== 'https://securetoken.google.com/' + project || !(pay.exp > now) || !pay.sub) throw new Error('bad-token');
  if (!jwks || Date.now() - jwksAt > 3600e3) {
    jwks = (await (await fetch('https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com')).json()).keys; jwksAt = Date.now();
  }
  const jwk = jwks.find(k => k.kid === head.kid);
  if (!jwk) throw new Error('bad-token');
  const key = await crypto.subtle.importKey('jwk', jwk, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
  const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64u(s), new TextEncoder().encode(h + '.' + p));
  if (!ok) throw new Error('bad-token');
  return pay.sub;
}
function b64u(s) { s = s.replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '='; return Uint8Array.from(atob(s), c => c.charCodeAt(0)); }

/* ---------- Firestore (서비스 계정으로 쓰기: 사용자는 읽기만) ---------- */
let gTok = null, gTokAt = 0;
async function gToken(env) {
  if (gTok && Date.now() - gTokAt < 50 * 60e3) return gTok;
  const now = Math.floor(Date.now() / 1000), enc = o => btoa(JSON.stringify(o)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  const unsigned = enc({ alg: 'RS256', typ: 'JWT' }) + '.' + enc({ iss: env.GCP_SA_EMAIL, scope: 'https://www.googleapis.com/auth/datastore', aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 });
  const pem = String(env.GCP_SA_KEY).replace(/\\n/g, '\n').replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const key = await crypto.subtle.importKey('pkcs8', Uint8Array.from(atob(pem), c => c.charCodeAt(0)), { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const sig = btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key, new TextEncoder().encode(unsigned))))).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer', assertion: unsigned + '.' + sig }) });
  const j = await r.json(); if (!j.access_token) throw new Error('google-token');
  gTok = j.access_token; gTokAt = Date.now(); return gTok;
}
const docUrl = (env, uid) => `https://firestore.googleapis.com/v1/projects/${env.FIREBASE_PROJECT}/databases/(default)/documents/users/${uid}/billing/pro`;
async function fsGet(env, uid) {
  const r = await fetch(docUrl(env, uid), { headers: { Authorization: 'Bearer ' + await gToken(env) } });
  if (r.status === 404) return null; if (!r.ok) throw new Error('firestore-get ' + r.status);
  const f = (await r.json()).fields || {}, v = x => x == null ? undefined : x.integerValue != null ? Number(x.integerValue) : x.doubleValue != null ? x.doubleValue : x.booleanValue != null ? x.booleanValue : x.stringValue != null ? x.stringValue : x.arrayValue ? (x.arrayValue.values || []).map(v) : undefined;
  const o = {}; for (const k in f) o[k] = v(f[k]); return o;
}
async function fsSet(env, uid, o) {
  const w = x => typeof x === 'boolean' ? { booleanValue: x } : typeof x === 'number' ? { integerValue: String(Math.round(x)) } : Array.isArray(x) ? { arrayValue: { values: x.map(w) } } : { stringValue: String(x == null ? '' : x) };
  const fields = {}; for (const k in o) if (o[k] !== undefined) fields[k] = w(o[k]);
  const r = await fetch(docUrl(env, uid), { method: 'PATCH', headers: { Authorization: 'Bearer ' + await gToken(env), 'Content-Type': 'application/json' }, body: JSON.stringify({ fields }) });
  if (!r.ok) throw new Error('firestore-set ' + r.status + ' ' + (await r.text()).slice(0, 200));
}
