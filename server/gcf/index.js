/* © 2025–2026 JDM 드럼 스튜디오 (장세형). All rights reserved. Unauthorized copying, modification, distribution or sale is prohibited. 무단 복제·배포·판매 금지. */
/* JDM Pro 웹 구독 서버 (Google Cloud Functions, 같은 Firebase 프로젝트 안. 키 파일 없이 프로젝트 권한으로 Firestore에 써요)
   POST /payapp : 페이앱 결제 결과 통보(feedbackurl)  →  users/{uid}/billing/pro 에 "언제까지 Pro"
   POST /cancel : 앱의 '구독 해지' (로그인 토큰으로 본인 확인 후 페이앱 정기결제 해지)
   비밀값(Secret Manager): PAYAPP_USERID, PAYAPP_LINKKEY, PAYAPP_LINKVAL, PAYAPP_REQUESTKEY   */
const functions = require('@google-cloud/functions-framework');
const admin = require('firebase-admin');
const crypto = require('crypto');
admin.initializeApp();
const db = admin.firestore();
const PRICE = Number(process.env.PRICE || 2900);
const ORIGIN = process.env.ALLOW_ORIGIN || 'https://wtg12342-hue.github.io';
const DAY = 864e5, UID_RE = /^[A-Za-z0-9_-]{6,128}$/;
const sha256 = s => crypto.createHash('sha256').update(s).digest('hex');
const E = k => String(process.env[k] || '').trim();

functions.http('app', async (req, res) => {
  res.set('Access-Control-Allow-Origin', ORIGIN);
  res.set('Access-Control-Allow-Headers', 'Authorization, Content-Type');
  if (req.method === 'OPTIONS') return res.status(204).send('');
  try {
    if (req.path === '/payapp' && req.method === 'POST') return res.status(200).send(await feedback(req.body || {}));
    if (req.path === '/cancel' && req.method === 'POST') return res.json(await cancel(req));
    if (req.path === '/ev' && req.method === 'POST') { await ev(req.body); return res.status(204).send(''); }
    if (req.path === '/admin/summary' && req.method === 'GET') return res.json(await adminSummary(req));
    if (req.path === '/admin/gift' && req.method === 'POST') return res.json(await adminGift(req));
    if (req.path === '/admin/errors' && req.method === 'GET') return res.json(await adminErrors(req));
    return res.send('JDM Pro server OK');
  } catch (e) {
    console.error(e);
    if (req.path === '/payapp') return res.status(e.code || 500).send('FAIL');
    if (req.path === '/ev') return res.status(204).send('');
    return res.status(500).json({ ok: false, error: String(e.message || e) });
  }
});

const fail = (code, msg) => Object.assign(new Error(msg), { code });

/* 결제 장부 (ledger): 결제·해지·환불이 생길 때마다 한 줄씩 영구 기록. 지우거나 고칠 수 없어요(규칙: 관리자 읽기만).
   카드번호 같은 결제수단 정보는 절대 저장하지 않아요 (그건 결제 회사만 보관). */
const STATE = { 4: '결제 완료', 8: '요청 취소', 32: '요청 취소', 9: '승인 취소(환불)', 64: '승인 취소(환불)', 70: '부분 취소', 71: '부분 취소', 99: '결제 실패' };
async function emailOf(uid) { try { return (await admin.auth().getUser(uid)).email || '' } catch (e) { return '' } }
async function ledger(id, entry) {
  try { await db.collection('ledger').doc(id.replace(/[^\w-]/g, '_').slice(0, 140)).create({ ...entry, at: admin.firestore.FieldValue.serverTimestamp(), t: Date.now() }) }
  catch (e) { if (e.code !== 6) console.error('ledger write', e.message) }   // 6 = 이미 있음 (같은 통보 두 번)
}
function payRow(f, uid, email, verified) {
  const st = Number(f.pay_state);
  return { source: 'payapp', uid, email, state: st, stateName: STATE[st] || ('상태 ' + st), verified,
    price: Number(f.price || f.goodprice || 0), goodname: String(f.goodname || ''), mul_no: String(f.mul_no || ''), rebill_no: String(f.rebill_no || ''),
    pay_type: String(f.pay_type || ''), pay_date: String(f.pay_date || f.reqdate || ''), card_name: String(f.card_name || '') };
}

async function feedback(f) {
  const V = k => String(f[k] || '').trim();
  console.log('payapp notice', 'state', f.pay_state, 'fields', Object.keys(f).sort().join(','));
  if (V('userid') !== E('PAYAPP_USERID')) throw fail(403, 'bad userid');
  const linkOk = V('linkkey') === E('PAYAPP_LINKKEY') && V('linkval') === E('PAYAPP_LINKVAL');
  const hashOk = !!(f.hash && f.responsedate) && sha256(f.userid + f.responsedate + E('PAYAPP_REQUESTKEY')).toLowerCase() === String(f.hash).toLowerCase();
  if (f.hash && f.responsedate && !hashOk) throw fail(403, 'bad hash');
  if ((V('linkkey') || V('linkval')) && !linkOk) throw fail(403, 'bad link values');
  if (Number(f.pay_state) === 1 && !linkOk && !hashOk) return 'SUCCESS';   // 결제 요청 생성 알림: 아무것도 쓰지 않음
  if (!linkOk && !hashOk) {   // 증명 없는 결제 통보: Pro는 열지 않고, 손님 결제가 실패 처리되지 않게 SUCCESS만 돌려줌 (기록 남겨서 확인)
    console.error('NO PROOF notice', JSON.stringify({ st: f.pay_state, var1: f.var1, mul_no: f.mul_no, rebill_no: f.rebill_no, price: f.price || f.goodprice }));
    const u0 = UID_RE.test(String(f.var1 || '')) ? String(f.var1) : '';
    await ledger(`payapp_${f.mul_no || f.rebill_no || Date.now()}_${f.pay_state}_unverified`, payRow(f, u0, u0 ? await emailOf(u0) : '', false));
    return 'SUCCESS';
  }
  const uid = String(f.var1 || '');
  if (!UID_RE.test(uid)) throw fail(400, 'bad uid');
  const st = Number(f.pay_state), price = Number(f.price || f.goodprice || 0);
  const ref = db.doc(`users/${uid}/billing/pro`);
  if (st === 1) return 'SUCCESS';                       // 결제 요청 생성
  if (STATE[st]) await ledger(`payapp_${f.mul_no || f.rebill_no}_${st}`, payRow(f, uid, await emailOf(uid), true));
  if (st === 4) {                                        // 결제 완료 (첫 결제·매달 결제)
    if (price !== PRICE) throw fail(400, 'bad price ' + price);
    await db.runTransaction(async t => {
      const cur = (await t.get(ref)).data() || null;
      if (cur && (cur.mul || []).includes(String(f.mul_no))) return;     // 같은 통보 또 옴
      const until = Math.max((cur && cur.until) || 0, Date.now() + 33 * DAY);  // 한 달 + 이틀 여유
      t.set(ref, { active: true, until, rebill_no: String(f.rebill_no || (cur && cur.rebill_no) || ''), mul: [String(f.mul_no), ...((cur && cur.mul) || [])].slice(0, 24),
        price, canceled: !!(cur && cur.canceled && String(f.rebill_no) === cur.rebill_no), updated: Date.now() });
    });
    return 'SUCCESS';
  }
  if ([9, 64, 70, 71].includes(st)) {                    // 승인 취소·환불
    const cur = (await ref.get()).data();
    if (cur && (cur.mul || [])[0] === String(f.mul_no)) await ref.set({ ...cur, active: false, until: Date.now(), updated: Date.now() });
  }
  return 'SUCCESS';
}

async function cancel(req) {
  const tok = String(req.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  let uid; try { uid = (await admin.auth().verifyIdToken(tok)).uid } catch (e) { return { ok: false, error: 'login-required' } }
  const ref = db.doc(`users/${uid}/billing/pro`), cur = (await ref.get()).data();
  if (!cur || !cur.rebill_no) return { ok: false, error: 'no-subscription' };
  if (cur.canceled) return { ok: true, already: true, until: cur.until };
  const d = new Date(Date.now() + 9 * 3600e3), p = n => String(n).padStart(2, '0');
  const requestdate = d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds());
  const body = new URLSearchParams({ cmd: 'rebillCancel', userid: E('PAYAPP_USERID'), rebill_no: cur.rebill_no, linkkey: E('PAYAPP_LINKKEY'), requestdate,
    hash: sha256(E('PAYAPP_USERID') + requestdate + E('PAYAPP_REQUESTKEY')) });
  const r = Object.fromEntries(new URLSearchParams(await (await fetch('https://api.payapp.kr/oapi/apiLoad.html', { method: 'POST', body })).text()));
  if (r.state !== '1') return { ok: false, error: r.errorMessage || 'payapp' };
  await ref.update({ canceled: true, updated: Date.now() });
  await ledger(`payapp_${cur.rebill_no}_usercancel_${Date.now()}`, { source: 'payapp', uid, email: await emailOf(uid), state: 0, stateName: '구독 해지(앱에서)', verified: true,
    price: 0, mul_no: '', rebill_no: cur.rebill_no, until: cur.until });
  return { ok: true, until: cur.until };
}

/* 익명 이용 통계: 기기마다 무작위 번호 하나(이름·이메일·위치 없음). 날짜별 숫자만 올려요.
   stats/{날짜} : 들어온 기기 수(웹·아이폰·갤럭시), 악보 열기·노래 붙이기·맞추기·저장·보내기 횟수
   devices/{번호} : 처음·마지막으로 온 날 (7일·30일 기기 수 세기용)  */
const EVK = ['visit', 'open', 'song', 'sync', 'save', 'share', 'freeloop', 'err'];
async function ev(b) {
  if (typeof b === 'string') { try { b = JSON.parse(b) } catch (e) { return } }
  if (Buffer.isBuffer(b)) { try { b = JSON.parse(b.toString('utf8')) } catch (e) { return } }
  if (!b || typeof b !== 'object') return;
  const d = String(b.d || ''); if (!/^[a-z0-9]{16}$/.test(d)) return;
  const p = ['web', 'ios', 'android'].includes(b.p) ? b.p : 'web';
  const day = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
  const inc = admin.firestore.FieldValue.increment, upd = {};
  for (const k of EVK) { const n = Math.min(50, Math.max(0, parseInt((b.c || {})[k]) || 0)); if (n) upd['c_' + k] = inc(n) }
  let first = false;
  try { await db.doc(`stats/${day}/dev/${d}`).create({ p, t: Date.now() }); first = true } catch (e) { if (e.code !== 6) throw e }
  if (first) {
    upd.devices = inc(1); upd['dev_' + p] = inc(1);
    const g = db.doc(`devices/${d}`), gs = await g.get();
    if (!gs.exists) { upd.newdev = inc(1); await g.set({ p, first: day, last: day }) } else await g.set({ p, last: day }, { merge: true });
  }
  if (Object.keys(upd).length) await db.doc(`stats/${day}`).set({ day, ...upd }, { merge: true });
  // 앱에서 난 오류 (익명): 한 번에 3개까지, 글자 수 제한. 같은 오류는 하루에 한 줄로 모아 횟수만 올려요
  const es = Array.isArray(b.e) ? b.e.slice(0, 3) : [];
  for (const m0 of es) {
    const m = String(m0 || '').replace(/[\u0000-\u001f]/g, ' ').slice(0, 300); if (!m) continue;
    const id = day + '_' + require('crypto').createHash('sha1').update(m).digest('hex').slice(0, 16);
    await db.doc(`errors/${id}`).set({ day, m, v: String(b.v || '').slice(0, 12), p, n: inc(1), t: Date.now() }, { merge: true });
  }
}
async function adminErrors(req) {
  if (!(await adminUid(req))) return { ok: false, error: 'not-admin' };
  const q = await db.collection('errors').orderBy('t', 'desc').limit(60).get();
  return { ok: true, rows: q.docs.map(d => d.data()) };
}
/* 학생 Pro 선물: 관리자가 이메일로 계정을 찾아 Pro를 켜거나 끔. 장부에 한 줄 남김 */
async function adminUid(req) {
  const tok = String(req.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  let uid; try { uid = (await admin.auth().verifyIdToken(tok)).uid } catch (e) { return null }
  return (await db.doc(`admins/${uid}`).get()).exists ? uid : null;
}
async function adminGift(req) {
  const by = await adminUid(req); if (!by) return { ok: false, error: 'not-admin' };
  const b = req.body || {}; const email = String(b.email || '').trim().toLowerCase(); const on = b.on !== false;
  let u; try { u = b.uid && UID_RE.test(b.uid) ? await admin.auth().getUser(b.uid) : await admin.auth().getUserByEmail(email) } catch (e) { return { ok: false, error: 'no-user' } }
  const ref = db.doc(`users/${u.uid}/billing/pro`); const cur = (await ref.get()).data() || null;
  if (on && cur && cur.active && cur.until > Date.now() && cur.kind !== 'gift') return { ok: false, error: 'already-paid' };
  if (!on && !(cur && cur.kind === 'gift')) return { ok: false, error: 'not-gift' };
  const note = String(b.note || '').slice(0, 40);
  await ref.set(on ? { active: true, kind: 'gift', until: 4102444800000, note, email: u.email || '', by, at: Date.now() } : { active: false, kind: 'gift', until: 0, note: cur.note || '', email: u.email || '', by, at: Date.now() });
  await ledger(`gift_${u.uid}_${Date.now()}`, { source: 'gift', uid: u.uid, email: u.email || '', state: on ? 1 : 0, stateName: on ? '학생 Pro 선물' : '학생 Pro 취소', price: 0, goodname: note, by, verified: true });
  return { ok: true, uid: u.uid, email: u.email || '' };
}
async function adminSummary(req) {
  const tok = String(req.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  let uid; try { uid = (await admin.auth().verifyIdToken(tok)).uid } catch (e) { return { ok: false, error: 'login-required' } }
  if (!(await db.doc(`admins/${uid}`).get()).exists) return { ok: false, error: 'not-admin' };
  let users = 0, verifiedPw = 0; const by = {}; let pt;
  do { const r = await admin.auth().listUsers(1000, pt);
    for (const u of r.users) { users++; const pr = ((u.providerData || [])[0] || {}).providerId || 'unknown'; by[pr] = (by[pr] || 0) + 1; if (pr === 'password' && u.emailVerified) verifiedPw++ }
    pt = r.pageToken } while (pt);
  return { ok: true, users, byProvider: by, verifiedEmail: verifiedPw };
}
