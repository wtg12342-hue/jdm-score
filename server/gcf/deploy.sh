#!/bin/bash
# Google Cloud Shell에서 한 번 실행: bash server/gcf/deploy.sh
set -e
P=jdm-score-778b3; R=asia-northeast3
gcloud config set project $P >/dev/null
gcloud services enable cloudfunctions.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com >/dev/null
for S in PAYAPP_USERID PAYAPP_LINKKEY PAYAPP_LINKVAL PAYAPP_REQUESTKEY; do
  gcloud secrets describe $S >/dev/null 2>&1 || { echo "!! 비밀값 $S 이(가) 아직 없어요. Secret Manager에서 먼저 만들어 주세요."; exit 1; }
done
N=$(gcloud projects describe $P --format='value(projectNumber)')
for S in PAYAPP_USERID PAYAPP_LINKKEY PAYAPP_LINKVAL PAYAPP_REQUESTKEY; do
  gcloud secrets add-iam-policy-binding $S --member="serviceAccount:$N-compute@developer.gserviceaccount.com" --role=roles/secretmanager.secretAccessor >/dev/null
done
cd "$(dirname "$0")"
gcloud functions deploy jdmpay --gen2 --runtime=nodejs22 --region=$R --source=. --entry-point=app --trigger-http --allow-unauthenticated \
  --memory=256Mi --max-instances=3 \
  --set-env-vars=PRICE=2900,ALLOW_ORIGIN=https://wtg12342-hue.github.io \
  --set-secrets=PAYAPP_USERID=PAYAPP_USERID:latest,PAYAPP_LINKKEY=PAYAPP_LINKKEY:latest,PAYAPP_LINKVAL=PAYAPP_LINKVAL:latest,PAYAPP_REQUESTKEY=PAYAPP_REQUESTKEY:latest
echo; echo "서버 주소:"; gcloud functions describe jdmpay --region=$R --gen2 --format='value(serviceConfig.uri)'
