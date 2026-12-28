"""Turns the web version of the game into the app's bundled page. usage: make_web.py <index.html> [app store id]"""
import re, sys, os
s = open(sys.argv[1]).read(); APP = sys.argv[2] if len(sys.argv) > 2 else ''
def r(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:100]); s = s.replace(a, b)
def cut(a, b, new):
    global s
    assert s.count(a) == 1, (s.count(a), a[:100]); i = s.index(a); j = s.index(b, i); s = s[:i] + new + s[j:]
r('<link rel="artifact-thumbnail" href="thumb.jpg">', '')
s, n = re.subn(r'<meta name="claude:search"[^>]*>\n', '', s); assert n == 1
r('content="width=device-width,initial-scale=1"', 'content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"')
cut('<link href="https://fonts.googleapis.com', '<style>', '')
r('<style>\n', '<style>\n@font-face{font-family:Jua;src:url(jua.woff2) format("woff2");font-display:block}\n')
# 앱은 전체 이용가라 방귀 소리 대신 작은북(소리와 그림은 art 안에 이미 바꿔 둠)
r("['방귀','Fart','p300']", "['작은북','Snare drum','p300']"); r("'쪽!','뿡!'", "'쪽!','둥!'"); r("['뿡!','Toot!']", "['둥!','Boom!']")
s = s.replace('"Noto Sans KR","Apple SD Gothic Neo"', '"Apple SD Gothic Neo"').replace('"Apple SD Gothic Neo","Noto Sans KR"', '"Apple SD Gothic Neo"')
# 노치와 아래 막대를 피한다
r(':root{color-scheme:light;', ':root{--st:env(safe-area-inset-top,0px);--sb:env(safe-area-inset-bottom,0px);color-scheme:light;')
r('#hud{position:fixed;left:18px;top:12px;', '#hud{position:fixed;left:18px;top:calc(12px + var(--st));')
r('#pop{position:fixed;left:150px;right:0;top:12%;', '#pop{position:fixed;left:150px;right:0;top:calc(9% + var(--st));')
r('.purse{position:fixed;right:14px;top:14px;', '.purse{position:fixed;right:14px;top:calc(14px + var(--st));')
r('.pv{position:sticky;top:0;', '.pv{position:sticky;top:var(--st);')
r('#ui [data-a=back]{position:sticky;bottom:12px;', '#ui [data-a=back]{position:sticky;bottom:calc(12px + var(--sb));')
r('max-width:460px;padding:16px;', 'max-width:460px;padding:calc(16px + var(--st)) 16px calc(16px + var(--sb));')
r('86+Math.max(0,hF-100)*30', '86+SAT()/US()+Math.max(0,hF-100)*30')
r("const US=()=>", "let sat_=null;const SAT=()=>{if(sat_===null){const e=document.createElement('div');e.style.cssText='position:fixed;top:0;height:var(--st);width:1px;visibility:hidden';document.body.append(e);sat_=e.offsetHeight;e.remove()}return sat_};addEventListener('resize',()=>{sat_=null});const US=()=>")
# 앱과 이야기하는 통로, 저장
r("let mem={best:0,", "const app=(t,o)=>{try{webkit.messageHandlers.momo.postMessage({t,...o})}catch{}};try{if(!localStorage.getItem('moon-tteok')&&window.MOMO_NATIVE?.save)localStorage.setItem('moon-tteok',MOMO_NATIVE.save)}catch{}\nlet mem={best:0,")
r("const save=()=>{try{localStorage.setItem('moon-tteok',JSON.stringify(mem))}catch{}};", "const save=()=>{const j=JSON.stringify(mem);try{localStorage.setItem('moon-tteok',j)}catch{}app('save',{d:j})};")
r("const buzz=v=>{if(!mem.mute)try{navigator.vibrate?.(v)}catch{}};", "const buzz=v=>app('buzz',{k:Array.isArray(v)||v>60?2:1});")
s, n = re.subn(r"const LINK='[^']*'", "const LINK='" + (f'https://apps.apple.com/app/id{APP}' if APP else '') + "'", s); assert n == 1
r("${LINK}#beat-${run.f}", "${LINK}")
# 순위 대신 내 기록 (서버도 로그인도 없다)
cut("/* 순위: 로그인한 사람마다 문서 하나 */", "/* 자랑 카드 */", """/* 내 기록: 이 아이폰 안에만 있다 */
let rival=0;const upload=async()=>{};
const PRIV='https://wtg12342-hue.github.io/jdm-score/beatking/privacy.html',HELP='https://wtg12342-hue.github.io/jdm-score/beatking/';
function rank(){
  const days=Object.entries(mem.hist).sort().reverse().slice(0,7).map(([k,v])=>`<li><span>${+k.slice(5,7)}/${+k.slice(8)}</span><span></span><b>${v}층</b></li>`).join(''),row=(a,b)=>`<li style="grid-template-columns:minmax(0,1fr) auto"><span>${a}</span><b>${b}</b></li>`;
  sheet(`<h2>내 기록</h2><ol class="rank">${row('최고 높이',`${mem.best}층`)}${row('놀아 본 횟수',`${mem.runs}판`)}${row('달에 간 횟수',`${mem.moon}번`)}${row('모은 옷과 소리',`${KEYS.filter(has).length}/${KEYS.length}`)}</ol><p class="mid" style="margin-top:6px">오늘 무대 기록</p><ol class="rank">${days||`<li style="display:block;text-align:center">오늘 무대를 하면 날마다 기록돼요</li>`}</ol><div class="duo"><button data-a="priv">개인정보처리방침</button><button data-a="help">도움말과 문의</button></div>`)}
""")
r("${T('rank','순위')}", "${T('rank','내 기록')}")
cut("  rank(){hold();rank()},", "  brag(){hold();brag()},", "  rank(){hold();rank()},priv(){app('open',{u:PRIV})},help(){app('open',{u:HELP})},\n")
# 자랑하기: 아이폰 공유 창
r('<button data-a="shot">이미지 저장</button><button data-a="copy">도전장 복사</button></div><p id="bragmsg" style="text-align:center;font-size:15px">저장이 안 되면 그림을 길게 눌러 보세요</p>', '<button data-a="shot">그림 보내기</button><button data-a="copy">도전장 보내기</button></div>')
cut("  async shot(){", "  back(){", "  shot(){app('share',{img:shotURL})},copy(){app('share',{text:bragText().trim()})},\n")
cut("const readHash=", "const PLAY=", "")
# 광고: 끝까지 보면 ok, 도중에 닫으면 no, 보여 줄 광고가 없으면 free(그냥 준다)
cut("/* 광고 자리: 앱으로 낼 때", "function showAd(ok){", "/* 보상형 광고. 보여 줄 광고가 없으면 기다리게 하지 않고 그냥 준다 */\n")
i = s.index("function showAd(ok){"); j = s.index("\n}\n", i) + 3
s = s[:i] + """function showAd(ok){
  if(st==='ad')return;const back=st,u=$('ui'),y=u.scrollTop,cover=document.createElement('div');st='ad';cover.className='adwait';cover.innerHTML=tr('<b>광고를 불러오는 중</b>');$('game').append(cover);
  window.momoAd=q=>{window.momoAd=null;cover.remove();lock=perf()+.3;if(q==='no'){st=back;return}audio().then(()=>{sync();if(q==='free')toast('지금은 광고가 없어서 그냥 드려요!');ok()})};
  app('ad')}
function toast(t){const e=document.createElement('div');e.className='toast';e.textContent=tr(t);$('game').append(e);setTimeout(()=>e.remove(),2600)}
""" + s[j:]
r(".short .lead{display:none}", ".short .lead{display:none}\np{font-weight:700}.adwait{position:fixed;inset:0;z-index:9;background:#4a211ab3;display:grid;place-items:center;font-size:22px}.toast{position:fixed;left:50%;transform:translateX(-50%);top:calc(8px + var(--st));z-index:9;background:var(--ink);color:#fff;border-radius:16px;padding:10px 18px;font-size:16px;white-space:nowrap}")
r("['>전체<','>All<']", "['>내 기록<','>Records<'],['>오늘 무대 기록<','>Daily stage<'],['최고 높이','Best floor'],['놀아 본 횟수','Runs played'],['달에 간 횟수','Trips to the moon'],['모은 옷과 소리','Items collected'],['오늘 무대를 하면 날마다 기록돼요','Play the daily stage to fill this in'],['개인정보처리방침','Privacy policy'],['도움말과 문의','Help & contact'],['그림 보내기','Send picture'],['도전장 보내기','Send challenge'],['광고를 불러오는 중','Loading ad'],['지금은 광고가 없어서 그냥 드려요!','No ad right now. It is on us!'],['(\\\\d+)판</b>','$1</b>'],['(\\\\d+)번</b>','$1</b>'],['>전체<','>All<']")
# 놀 때는 화면이 꺼지지 않게
r("function resume(){st='play';", "function resume(){app('awake',{on:true});st='play';")
r("scream();buzz(120);", "scream();buzz(120);app('awake',{on:false});")
for bad in ('claude', 'googleapis', 'Noto Sans'): assert bad not in s, bad
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'App/web/index.html')
open(out, 'w').write(s); open('/tmp/x.js', 'w').write(re.search(r'<script>(.*)</script>', s, re.S)[1]); print('ok', len(s))
