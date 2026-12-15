#!/usr/bin/env bash
# Deploy Saqi to Cloud Run (WP-04). Adapted for Saqi from silah's scripts/deploy.sh at
# silah commit 1b30f56. Run bare from anywhere in the repository:
#   bash scripts/deploy.sh [saqi]            gates, build, deploy, check what is served
#   DRY_RUN=1 bash scripts/deploy.sh [saqi]  print every step, change nothing
#   MIN_INSTANCES=1 bash scripts/deploy.sh   field and demo days (docs/DEPLOY.md calendar)
# The last line is exactly one of:
#   DEPLOYED <commit> <url>
#   DRY RUN OK, nothing deployed
#   DEPLOY FAILED: <step>            (exit 1)
# Refuses to deploy a dirty tree, an unpushed commit or a commit whose gates are not
# green. Never reads, prints or writes a secret. Logs go to var/deploy/ (gitignored).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# The project, region and service name are constants: no environment variable overrides them.
PROJECT=tatweer-visionary-7595
REGION=me-central1
SERVICE=saqi-web
FROZEN_URL="https://saqi-web-3vbnfaojgq-ww.a.run.app" # first deployed 10 Dec 2026; a deploy whose URL differs fails
REPO=tatweer
RUN_SA="saqi-run@${PROJECT}.iam.gserviceaccount.com"
BUILD_SA="projects/${PROJECT}/serviceAccounts/cloud-build@${PROJECT}.iam.gserviceaccount.com"
PRESENTER_SECRET=presenter-code
MIN_INSTANCES="${MIN_INSTANCES:-0}"
MAX_INSTANCES=2 # Saqi serves plain files and keeps no state in memory
DRY="${DRY_RUN:-0}"
LOG=var/deploy

fail() {
  echo "DEPLOY FAILED: $1"
  exit 1
}
step() { echo "-- $*"; }
dry() { [ "$DRY" = "1" ]; }

[ "${1:-saqi}" = "saqi" ] || fail "this repository deploys saqi only (got '${1}')"
case "$MIN_INSTANCES" in 0 | 1) ;; *) fail "MIN_INSTANCES must be 0 or 1" ;; esac
mkdir -p "$LOG"

step "1 tools"
for t in git gcloud uv curl; do command -v "$t" >/dev/null || fail "tools ($t not found)"; done

step "2 clean working tree"
[ -z "$(git status --short)" ] || fail "working tree not clean (git status --short is not empty)"

step "3 commit pushed"
git fetch -q origin || fail "git fetch"
[ -n "$(git branch -r --contains HEAD)" ] || fail "commit not pushed to origin"
COMMIT=$(git rev-parse HEAD)
SHORT=${COMMIT:0:12}
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/${REPO}/${SERVICE}:${COMMIT}"
echo "   commit $COMMIT"

step "4 gates (bash scripts/gates.sh, last line must be ALL GATES PASS)"
if dry; then
  echo "   would run: bash scripts/gates.sh"
else
  bash scripts/gates.sh >"$LOG/gates.log" 2>&1
  grep -E "^G[0-9]" "$LOG/gates.log" | sed 's/^/   /'
  LAST=$(tail -n 1 "$LOG/gates.log")
  [ "$LAST" = "ALL GATES PASS" ] || fail "gates ($LAST)"
  [ -z "$(git status --short)" ] || fail "the gates changed tracked files"
fi

step "5 build dist/site/ (uv run python scripts/build.py)"
if dry; then
  echo "   would run: uv run python scripts/build.py"
else
  uv run --quiet python scripts/build.py >"$LOG/build.log" 2>&1 || fail "build (see $LOG/build.log)"
  BUILT=$(uv run --quiet python -c 'import json;print(json.load(open("dist/site/version.json"))["commit"])')
  # build.py writes the short commit; it must be a prefix of HEAD.
  [ -n "$BUILT" ] && [ "${COMMIT#"$BUILT"}" != "$COMMIT" ] || fail "build (dist/site/version.json says $BUILT, HEAD is $COMMIT)"
fi

step "6 image with Cloud Build: $IMAGE"
CFG=$(mktemp "${TMPDIR:-/tmp}/saqi-build.XXXXXX")
trap 'rm -f "$CFG"' EXIT
cat >"$CFG" <<EOF
steps:
  - name: gcr.io/cloud-builders/docker
    args: ["build", "--pull", "-f", "server/Dockerfile", "-t", "${IMAGE}", "."]
images: ["${IMAGE}"]
serviceAccount: "${BUILD_SA}"
options:
  logging: CLOUD_LOGGING_ONLY
EOF
if dry; then
  echo "   would run: gcloud builds submit . --config=<temp> --project=$PROJECT"
else
  gcloud builds submit . --config="$CFG" --project="$PROJECT" \
    --gcs-source-staging-dir="gs://${PROJECT}_cloudbuild/source" --quiet >"$LOG/cloudbuild.log" 2>&1 ||
    fail "cloud build (see $LOG/cloudbuild.log)"
fi

step "7 deploy $SERVICE in $REGION (min $MIN_INSTANCES, max $MAX_INSTANCES)"
ENVS="GOOGLE_CLOUD_PROJECT=${PROJECT},RUN_REGION=${REGION}"
for v in VERTEX_LOCATION VERTEX_TEXT_MODEL VERTEX_TTS_MODEL; do # names from .env.example; values from the shell only
  [ -n "${!v:-}" ] && ENVS="${ENVS},${v}=${!v}"
done
SECRET_ARGS=(--clear-secrets)
if gcloud secrets describe "$PRESENTER_SECRET" --project="$PROJECT" >/dev/null 2>&1; then
  SECRET_ARGS=(--set-secrets="PRESENTER_CODE=${PRESENTER_SECRET}:latest")
fi
DEPLOY_ARGS=(run deploy "$SERVICE" --project="$PROJECT" --region="$REGION" --image="$IMAGE"
  --service-account="$RUN_SA" --min-instances="$MIN_INSTANCES" --max-instances="$MAX_INSTANCES"
  --memory=512Mi --cpu=1 --concurrency=80 --timeout=30s --port=8080
  --allow-unauthenticated --ingress=all
  --set-env-vars="$ENVS" "${SECRET_ARGS[@]}"
  --labels="product=saqi,commit=${SHORT}" --quiet)
if dry; then
  echo "   would run: gcloud ${DEPLOY_ARGS[*]}"
  echo "DRY RUN OK, nothing deployed"
  exit 0
fi
gcloud "${DEPLOY_ARGS[@]}" >"$LOG/run-deploy.log" 2>&1 || fail "cloud run deploy (see $LOG/run-deploy.log)"

step "8 service address"
URL=$(gcloud run services describe "$SERVICE" --project="$PROJECT" --region="$REGION" --format='value(status.url)')
[ -n "$URL" ] || fail "no service URL"
if [ -n "$FROZEN_URL" ] && [ "$URL" != "$FROZEN_URL" ]; then fail "service URL changed: $URL is not the frozen $FROZEN_URL"; fi
echo "   $URL"

step "9 what is served (version, every built file, key pages, headers, browser)"
uv run --quiet python - "$URL" "$COMMIT" "$PROJECT" >"$LOG/served.log" 2>&1 <<'PY' || { sed 's/^/   /' "$LOG/served.log"; fail "served checks (see $LOG/served.log)"; }
import hashlib, os, sys
from pathlib import Path
from urllib.parse import quote

import httpx

url, commit, project = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
problems = []
c = httpx.Client(timeout=30, follow_redirects=False)


def get(path):
    return c.get(url + path)


# Cloud Run reserves paths ending in "z": /healthz is answered by Google's front end
# with its own 404 and never reaches the app. /version.json is the health check here.
r = get("/version.json")
built = r.json().get("commit") if r.status_code == 200 else None
if not built or not commit.startswith(built):
    problems.append(f"/version.json says {r.text[:120]}")

site = Path("dist/site")
files = sorted(p for p in site.rglob("*") if p.is_file() and p.name != "version.json")
shadowed = []
for p in files:
    rel = p.relative_to(site).as_posix()
    if rel.startswith("card/") and rel.count("/") == 1:
        # /card/<farm> (server/card.py) answers every /card/<name>, so these built copies are never
        # served at that path; the card page loads its assets from /card/assets/<name> instead.
        shadowed.append(rel)
        continue
    r = get("/" + quote(rel))
    if r.status_code != 200 or hashlib.sha256(r.content).hexdigest() != hashlib.sha256(p.read_bytes()).hexdigest():
        problems.append(f"/{rel}: {r.status_code}, not the built bytes")
print(f"built files compared: {len(files) - len(shadowed)} (shadowed by /card/<farm>, not compared: {len(shadowed)})")
r = get("/card/assets/card.css")
if r.status_code != 200 or r.content != (site / "card" / "card.css").read_bytes():
    problems.append(f"/card/assets/card.css: {r.status_code}, not the built bytes")

pages = [
    ("/", 200, 'data-test="home"'),
    ("/map/", 200, 'data-test="cluster-map"'),
    ("/no-such-page", 404, ""),
    ("/private/", 404, ""),
    ("/.env", 404, ""),
    ("/card/F-00?lang=en", 200, 'data-test="farm-card"'),
    ("/card/F-00?lang=ar", 200, 'data-test="farm-card"'),
    ("/card/F-01", 404, ""),  # a real farm id: never served without its owner's key or link
    ("/api/morning-line?farm=F-00&lang=en", 200, '"run_minutes"'),
    ("/api/morning-line?farm=F-01&lang=en", 404, ""),
    ("/api/agent/token", 404, ""),  # development-only token route stays off on the cloud
    ("/talk", 200, 'data-test="talk"'),
]
for path, want, marker in pages:
    r = get(path)
    ok = r.status_code == want and marker in r.text and project not in r.text and "gs://" not in r.text
    print(f"{path}: {r.status_code}{' ' + marker if marker else ''} {'ok' if ok else 'WRONG'}")
    if not ok:
        problems.append(f"{path}: {r.status_code}, wanted {want} with {marker!r}")

r = get("/map/")
names = {k.lower() for k in r.headers}
if "x-powered-by" in names:
    problems.append("header x-powered-by present")
server = r.headers.get("server", "")
if any(w in server.lower() for w in ("uvicorn", "python", "fastapi")):
    problems.append(f"server header names the software: {server}")
for k, v in r.headers.items():
    if project in v or "saqi-run" in v or "secret" in v.lower():
        problems.append(f"header {k} leaks a cloud name")
print("headers:", ", ".join(sorted(names)))

from playwright.sync_api import sync_playwright

chrome = os.environ.get("SAQI_CHROME") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome if os.path.exists(chrome) else None)
    for path in ("/", "/map/", "/card/F-00?lang=en", "/talk"):
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        # The home page's film streams in ranges and the browser cancels the ones it no longer needs.
        page.on("requestfailed", lambda q: None if q.url.endswith(".mp4") and "ERR_ABORTED" in (q.failure or "")
                else errors.append("failed " + q.url))
        # A playing film keeps a request open, so the network is never idle: load, then let late scripts run.
        page.goto(url + path, wait_until="load")
        page.wait_for_timeout(3000)
        print(f"browser {path}: {len(errors)} errors")
        problems += [f"browser {path}: {e}" for e in errors]
        ctx.close()
    browser.close()

for p in problems:
    print("PROBLEM", p)
sys.exit(1 if problems else 0)
PY
sed 's/^/   /' "$LOG/served.log"

echo "DEPLOYED $COMMIT $URL"
