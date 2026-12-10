# Deploying Saqi (WP-04)

Saqi runs on Google Cloud Run as one service, `saqi-web`, deployed only by `bash scripts/deploy.sh`. It shares the hackathon's Google Cloud project with Silah; the cloud set-up record is in the `silah` repository's `docs/DEPLOY.md`.

| What                    | Value                                                                                                |
| ----------------------- | ---------------------------------------------------------------------------------------------------- |
| Project ID              | `tatweer-visionary-7595` (on the team's credits billing account; the account ID is not written here) |
| Region                  | `me-central1` (Doha)                                                                                 |
| Service                 | `saqi-web`                                                                                           |
| URL                     | `https://saqi-web-3vbnfaojgq-ww.a.run.app` (as `gcloud run services describe` prints it)              |
| Image registry          | `me-central1-docker.pkg.dev/tatweer-visionary-7595/tatweer/saqi-web:<commit>`                        |
| Runtime service account | `saqi-run`, with no roles: Saqi serves its built files and reads nothing from the cloud              |

## Why me-central1

`me-central1` (Doha) is the nearest Google Cloud region to Liwa. On 10 Dec 2026 it offered Cloud Run, Artifact Registry and Secret Manager for this project, so `europe-west1` was not needed.

## Deploy

```
bash scripts/deploy.sh                    # MIN_INSTANCES=0 (default)
MIN_INSTANCES=1 bash scripts/deploy.sh    # field and demo days, see the calendar
DRY_RUN=1 bash scripts/deploy.sh          # prints every step; ends "DRY RUN OK, nothing deployed"
```

The script refuses a dirty working tree and an unpushed commit, runs `bash scripts/gates.sh` and stops unless its last line is `ALL GATES PASS`, runs `scripts/build.py`, builds the image with Cloud Build (service account `cloud-build`), deploys it, and then checks what is actually served: `/version.json` (the commit), every file of `dist/site/` byte for byte (SHA-256), the home page and `/map/` with their markers, `404` for an unknown path, the response headers, and both pages in Chrome at phone size with no console error. Cloud Run reserves URL paths ending in `z`, so `/healthz` is answered by Google's front end with a 404 and never reaches the app on the cloud; it still works on a laptop. The last line is `DEPLOYED <commit> <url>` or `DEPLOY FAILED: <step>`. Logs are in `var/deploy/` (gitignored). The service URL never changes on a redeploy; the script fails if the URL it reads back differs from the recorded one.

Settings applied on every deploy: minimum instances 0 (or `MIN_INSTANCES`), maximum instances 2, 512 MiB, 1 vCPU, concurrency 80, timeout 30 s, unauthenticated access (every page is public), environment variables `GOOGLE_CLOUD_PROJECT` and `RUN_REGION` (and `VERTEX_*` only if set in the shell). If Amir has created the `presenter-code` secret, it is mounted as `PRESENTER_CODE` (grant `saqi-run` Secret Accessor on it first). The ElevenLabs key never goes to the cloud: the audio is pre-made.

## Roll back

```
gcloud run revisions list --service saqi-web --region me-central1 --project tatweer-visionary-7595
gcloud run services update-traffic saqi-web --to-revisions <revision>=100 --region me-central1 --project tatweer-visionary-7595
```

The next `scripts/deploy.sh` sends all traffic to the new revision again. A rollback never changes the URL.

## Minimum-instance calendar

1 on demo days (the hall demo and the final), 0 on other days. Change it without a redeploy:

```
gcloud run services update saqi-web --min-instances 1 --region me-central1 --project tatweer-visionary-7595
```

## Deploys

| Date | Commit | Who | Result |
| ---- | ------ | --- | ------ |
| 2026-12-10 | `9b102ad` | AI session (Lane 1, Amir's go-ahead) | `DEPLOYED 9b102ad35ebf1e918c09f174eb6168daa2e89909 https://saqi-web-3vbnfaojgq-ww.a.run.app` |
