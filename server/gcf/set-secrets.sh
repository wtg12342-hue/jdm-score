#!/bin/bash
# 페이앱 연동 값 4개를 구글 Secret Manager에 넣어요. 입력한 값은 화면에 안 보이고, 어디에도 기록되지 않아요.
P=jdm-score-778b3
put(){ local name=$1 label=$2 v
  while true; do read -r -s -p "$label 붙여넣고 Enter: " v; echo; v="$(printf '%s' "$v" | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')"; [ -n "$v" ] && break; echo "  비어 있어요. 다시 붙여넣어 주세요."; done
  if gcloud secrets describe "$name" --project=$P >/dev/null 2>&1; then printf '%s' "$v" | gcloud secrets versions add "$name" --data-file=- --project=$P >/dev/null
  else printf '%s' "$v" | gcloud secrets create "$name" --data-file=- --replication-policy=automatic --project=$P >/dev/null; fi
  echo "  ✔ $label 저장됨 (${#v}글자)"; }
echo "페이앱 판매자 관리자 → 설정메뉴 → 연동정보 화면을 옆에 열어 두세요."
put PAYAPP_USERID "① 페이앱 아이디(wtg9698)"
put PAYAPP_LINKKEY "② 연동 KEY"
put PAYAPP_LINKVAL "③ 연동 VALUE"
put PAYAPP_REQUESTKEY "④ 결제 KEY(requestkey)"
echo; echo "다 넣었어요. Claude에게 '넣었어'라고 알려 주세요."
