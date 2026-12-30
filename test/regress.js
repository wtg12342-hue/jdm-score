/* JDM 악보 플레이어 자동 점검 (3.63)
   쓰는 법:  node test/regress.js <악보 PDF 폴더> [--update]
   - 폴더 안 PDF를 하나씩 열어 마디 수·템포·박자표를 test/expect.json 과 비교해요. (악보는 저작물이라 저장소에 넣지 않아요)
   - --update: 지금 결과를 새 기준으로 저장해요 (의도해서 바꾼 뒤에만).
   - Pro·원장님 모드 잠금, 메트로놈 자리도 같이 확인해요.
   필요한 것: playwright, 크롬. 저장소 폴더에서 python3 -m http.server 8811 이 떠 있어야 해요(없으면 직접 띄워요). */
const fs=require('fs'),path=require('path'),{spawn}=require('child_process'),crypto=require('crypto');
let chromium;try{({chromium}=require('playwright'))}catch(e){({chromium}=require('/opt/node22/lib/node_modules/playwright'))}
const ROOT=path.join(__dirname,'..'),DIR=process.argv[2],UPDATE=process.argv.includes('--update'),EXP=path.join(__dirname,'expect.json');
const PORT=8811,URL=`http://localhost:${PORT}/index.html`;
const up=async()=>{try{const r=await fetch(URL);return r.ok}catch(e){return false}};
(async()=>{
  if(!(await up())){spawn('python3',['-m','http.server',String(PORT)],{cwd:ROOT,detached:true,stdio:'ignore'}).unref();for(let i=0;i<20&&!(await up());i++)await new Promise(r=>setTimeout(r,300))}
  const exe=['/usr/bin/google-chrome','/usr/bin/chromium'].find(f=>fs.existsSync(f));
  const b=await chromium.launch(exe?{executablePath:exe}:{});const fails=[];const ok=(c,m)=>{if(!c)fails.push(m);console.log((c?'  ok  ':'  FAIL ')+m)};
  const page=async()=>{const p=await b.newPage({viewport:{width:1300,height:850}});p.errs=[];p.on('pageerror',e=>p.errs.push(String(e)));await p.goto(URL);await p.waitForTimeout(1200);return p};
  // 1) 잠금
  {const p=await page();const st=()=>p.evaluate(()=>({own:OWN.ok(),has:PRO.has()}));
    ok(!(await st()).has,'처음 연 기기는 Pro가 아님');
    await p.evaluate(()=>localStorage.setItem('jdmOwner','HACK'));ok(!(await st()).own,'틀린 원장님 코드는 안 통함');
    await p.evaluate(()=>{localStorage.removeItem('jdmOwner');localStorage.setItem('jdmOwnerU','x')});ok(!(await st()).own,'가짜 관리자 표시는 안 통함');
    for(const k of [null,'store','play','promo','polar','web','gift']){await p.evaluate(k=>{localStorage.removeItem('jdmOwnerU');localStorage.setItem('jdmPro.lic',JSON.stringify(Object.assign({ok:1,key:'AAAA',until:Date.now()+9e9},k?{kind:k}:{})))},k);ok(!(await st()).has,'가짜 Pro 표시('+(k||'종류 없음')+')는 안 통함')}
    ok(await p.evaluate(async()=>{const x='jdm|한글 test';const d=[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(x)))].map(b=>b.toString(16).padStart(2,'0')).join('');return d===sha256hex(x)}),'sha256 계산이 브라우저와 같음');
    await p.close()}
  // 2) 메트로놈 자리 (예시 악보)
  {const p=await page();await p.evaluate(()=>loadSample());await p.waitForTimeout(4000);
    const g=s=>p.evaluate(s=>{setSub(s);const o=[];let x=nextGrid(0);while(x<4.01){o.push(+x.toFixed(3));x=nextAfter(x)}return o.join(' ')},s);
    ok(await g(1)==='0 1 2 3 4','메트로놈 4분');ok(await g(2)==='0 0.5 1 1.5 2 2.5 3 3.5 4','메트로놈 8분');
    ok(await g(3)==='0 0.333 0.667 1 1.333 1.667 2 2.333 2.667 3 3.333 3.667 4','메트로놈 셋잇단');ok(await g(5)==='0 0.667 1 1.667 2 2.667 3 3.667 4','메트로놈 셔플(1_3)');
    ok(!p.errs.length,'예시 악보에서 오류 없음 '+p.errs.join('|'));await p.close()}
  // 3) 악보 읽기
  if(DIR){const exp=fs.existsSync(EXP)?JSON.parse(fs.readFileSync(EXP,'utf8')):{};const now={};
    const files=fs.readdirSync(DIR).filter(f=>/\.pdf$/i.test(f)).sort();
    for(const f of files){const buf=fs.readFileSync(path.join(DIR,f));if(buf.length>3e6)continue;const key=crypto.createHash('sha1').update(buf).digest('hex').slice(0,12);
      const p=await page();let r=null;
      try{await p.setInputFiles('#scoreFile',path.join(DIR,f));for(let i=0;i<60;i++){await p.waitForTimeout(500);if(await p.evaluate(()=>S.measures.length>0&&document.getElementById('busy').hidden))break}
        await p.waitForTimeout(400);
        r=await p.evaluate(()=>({n:S.measures.length,sys:S.systems.length,bpm:S.scoreBpm||0,ts:[...new Set(S.measures.map(m=>(m.ts||[]).join('/')))].join(','),pages:S.pages.length}))}catch(e){r={err:String(e).slice(0,80)}}
      await p.close();now[key]=r;const e=exp[key];
      if(!e)console.log('  new  '+key+' '+JSON.stringify(r));else ok(JSON.stringify(e)===JSON.stringify(r),key+' '+JSON.stringify(r)+(JSON.stringify(e)===JSON.stringify(r)?'':'  ← 기준 '+JSON.stringify(e)))}
    if(UPDATE||!fs.existsSync(EXP)){fs.writeFileSync(EXP,JSON.stringify(now,null,1));console.log('기준을 저장했어요: '+Object.keys(now).length+'곡')}}
  await b.close();console.log(fails.length?'\n실패 '+fails.length+'개':'\n모두 통과');process.exit(fails.length?1:0)})();
