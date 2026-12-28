#!/bin/bash
# 시뮬레이터에서 실제로 켜고, 스스로 몇 층 쌓아 보고, 화면과 기록을 남긴다
APP=/tmp/dd/Build/Products/Debug-iphonesimulator/BeatKing.app; ID=kr.jdmstudio.beatking; O=/tmp/out
du -sh "$APP" > $O/size.txt; ls "$APP" | head -40 >> $O/size.txt
DEV=$(xcrun simctl list devices available | grep -E "iPhone 1[67]( Pro)? \(" | tail -1 | grep -oE "[0-9A-F-]{36}")
xcrun simctl list devices available | grep "$DEV" >> $O/size.txt
xcrun simctl boot "$DEV"; xcrun simctl bootstatus "$DEV" -b >/dev/null
xcrun simctl install "$DEV" "$APP"
read -r -d '' JS <<'J'
(async()=>{const L=m=>webkit.messageHandlers.momo.postMessage({t:'log',m:String(m)}),W=t=>new Promise(r=>setTimeout(r,t));
window.onerror=(m,u,l)=>L('ERR '+m+' '+l);window.onunhandledrejection=e=>L('REJ '+e.reason);
await W(4000);const q=s=>document.querySelector(s);L('title '+(q('h1')?.textContent||''));L('home '+!!q('[data-a=go]')+' font '+document.fonts.check('20px Jua')+' '+innerWidth+'x'+innerHeight+' dpr '+devicePixelRatio);
const r=await fetch('art/sfx.mp3');L('fetch '+r.status+' '+(await r.arrayBuffer()).byteLength);
await W(5000);q('[data-a=go]').click();await W(2500);const cv=q('#cv');for(let i=0;i<14;i++){cv.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));await W(1090)}
await W(1500);L('floor '+q('#floor').textContent);await W(9000);L('over '+!!q('.main')+' '+(q('.box')?.textContent||'').slice(0,60));
L('store '+(localStorage.getItem('moon-tteok')||'').length);await W(16000);
const a=q('[data-a=x2]')||q('[data-a=aditem]')||q('[data-a=adgo]');L('ad button '+(a&&a.dataset.a));a&&a.click();await W(9000);L('after ad cover '+!!q('.adwait'));})();
J
xcrun simctl launch "$DEV" com.apple.Preferences >/dev/null; sleep 40
touch /tmp/mark; xcrun simctl spawn "$DEV" log stream --style compact --predicate 'process == "BeatKing" OR ((process CONTAINS "WebKit" OR process == "ReportCrash" OR process == "runningboardd" OR process == "SpringBoard") AND (messageType == error OR messageType == fault OR eventMessage CONTAINS[c] "terminat" OR eventMessage CONTAINS[c] "jetsam" OR eventMessage CONTAINS[c] "unresponsive"))' > /tmp/stream.log 2>&1 &
SIMCTL_CHILD_MOMO_TEST="$JS" xcrun simctl launch "$DEV" $ID -AppleLanguages "(ko)" -AppleLocale ko_KR
for n in $(seq -w 1 26); do sleep 4; xcrun simctl io "$DEV" screenshot $O/s$n.png; ps -axo rss,pid,comm | grep -E 'WebKit.(WebContent|GPU)|BeatKing' | grep -v grep | awk -v n=$n '{print n,$1/1024"MB",$2,$NF}' | sed 's#/.*/##' >> $O/mem.txt; done
grep -E "MOMOLOG|erminat|nresponsive|jetsam|crash" /tmp/stream.log | cut -c1-420 | head -n 150 > $O/app.log
for c in $(find ~/Library/Logs/DiagnosticReports /Library/Logs/DiagnosticReports -newer /tmp/mark -name "*.ips" 2>/dev/null); do echo "== $c" >> $O/crash.txt; head -c 6000 "$c" >> $O/crash.txt; done
uptime >> $O/size.txt; sysctl -n machdep.cpu.brand_string hw.ncpu hw.memsize >> $O/size.txt
for f in $O/*.png; do sips -Z 700 "$f" >/dev/null; done
xcrun simctl spawn "$DEV" launchctl list | grep -i beatking >> $O/app.log || echo "NOT RUNNING" >> $O/app.log
