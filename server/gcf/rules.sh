#!/bin/bash
# firebase/firestore.rules 를 Firestore에 반영해요 (Cloud Shell에서 실행)
set -e
P=jdm-score-778b3; cd "$(dirname "$0")/../.."
T=$(gcloud auth print-access-token)
BODY=$(python3 -c 'import json;print(json.dumps({"source":{"files":[{"name":"firestore.rules","content":open("firebase/firestore.rules").read()}]}}))')
RS=$(curl -s -X POST -H "Authorization: Bearer $T" -H "Content-Type: application/json" -H "x-goog-user-project: $P" \
  "https://firebaserules.googleapis.com/v1/projects/$P/rulesets" -d "$BODY" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("name") or d)')
case "$RS" in projects/*) ;; *) echo "규칙 만들기 실패: $RS"; exit 1;; esac
curl -s -X PATCH -H "Authorization: Bearer $T" -H "Content-Type: application/json" -H "x-goog-user-project: $P" \
  "https://firebaserules.googleapis.com/v1/projects/$P/releases/cloud.firestore" \
  -d "{\"release\":{\"name\":\"projects/$P/releases/cloud.firestore\",\"rulesetName\":\"$RS\"}}" | python3 -c 'import json,sys;d=json.load(sys.stdin);print("RULES_OK" if d.get("rulesetName") else d)'
