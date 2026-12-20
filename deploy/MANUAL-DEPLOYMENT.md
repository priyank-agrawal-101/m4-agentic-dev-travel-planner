# Manual deployment checklist

Use the [final Railway and Vercel deployment plan](../docs/deployment-plan.md) for
full dashboard/CLI instructions, exact variables, verification and promotion.
Hosting remains pending until actual deployment evidence is recorded.

1. Confirm Railway billing is active and select the release commit. Choose available
   stable acceptance and production frontend origins.
2. Generate the private Production pack with `scripts/prepare_deployment.py
   --environment production --frontend-origin https://YOUR-ACCEPTANCE-HOST`.
   Its frontend backend URL remains pending until Railway provides a public domain.
3. Create/link Railway project `m4-dubai-travel-planner`, service `dubai-planner-api`,
   environment `production`. Attach volume `/data` before application start. Import
   `backend.env`, confirm live Groq main/reviewer configuration, one replica/worker,
   exact frontend allowlist and database `/data/planner.sqlite3`.
4. Deploy the root Dockerfile and generate a public HTTPS domain targeting port
   8000. Verify `/health` returns HTTP 200, `status: "ok"`, `execution_mode: "live"`.
5. Regenerate the pack with both actual origins and run `--check`; require
   `ready_for_manual_deployment`. Import the four frontend variables into the
   existing Vercel project's Production environment with root `frontend`, Node 22,
   install `npm ci` and build `npm run typecheck && npm run build`.
6. From the **repository root**, run `vercel deploy --prod --skip-domain`, record the
   deployment URL, and assign the exact acceptance alias with `vercel alias set`.
7. From `frontend/`, run `scripts/check-hosted.mjs` with `TARGET_FRONTEND_ORIGIN` set
   to the acceptance origin and an explicit ignored `HOSTED_EVIDENCE_DIR`. Require
   both a passing replay and live mode; verify the extended cases in the full plan.
8. Record the Railway deployment ID, actually redeploy with the same volume/secrets,
   wait for health, then run `check-hosted.mjs --verify-restart` with the same origin
   and evidence directory. Verify paused/in-flight recovery and revision evidence
   separately; fill the private release record.
9. Update Railway's frontend allowlist and Vercel `APP_ORIGIN` to the final origin,
   regenerate/check the pack and build a new held Production deployment. Promote
   that deployment and immediately verify the final origin before announcing it.
10. Record the final URL/commit/deployments/evidence and update Phase 6 completion
    only from successful hosted checks. Keep Preview isolated from Production.

Private packs are under `data/runtime/phase-6-hosting/manual/{production,preview}/`.
The helper reuses existing shared secrets and preserves existing release records.
Fresh clones need a private local model key. Never publish these generated files.
For operations, use [persistence, backups and rollback](../docs/deployment.md).
