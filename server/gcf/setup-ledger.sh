#!/bin/bash
# 결제 장부·관리자·백업 한 번에 (Cloud Shell에서: bash server/gcf/setup-ledger.sh UID1 UID2 ...)
P=jdm-score-778b3; cd "$(dirname "$0")/../.."
echo "== 1. 결제 서버"; bash server/gcf/deploy.sh 2>&1 | tail -2
echo "== 2. DB 규칙"; bash server/gcf/rules.sh
echo "== 3. 관리자 등록"
T=$(gcloud auth print-access-token)
for U in "$@"; do
  curl -s -X PATCH -H "Authorization: Bearer $T" -H "Content-Type: application/json" -H "x-goog-user-project: $P" \
    "https://firestore.googleapis.com/v1/projects/$P/databases/(default)/documents/admins/$U" \
    -d '{"fields":{"role":{"stringValue":"owner"}}}' | python3 -c 'import json,sys;d=json.load(sys.stdin);print("ADMIN_OK" if d.get("name") else d)'
done
echo "== 4. 매일 백업 (7일 보관)"
if gcloud firestore backups schedules list --database='(default)' --format='value(name)' 2>/dev/null | grep -q .; then echo "BACKUP_ALREADY"
else gcloud firestore backups schedules create --database='(default)' --recurrence=daily --retention=7d --format='value(name)' 2>&1 | tail -1 && echo BACKUP_OK; fi
echo ALL_DONE
