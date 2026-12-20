# Deployment handoff

Start with the [final Railway and Vercel deployment plan](../docs/deployment-plan.md).
Use [the manual checklist](MANUAL-DEPLOYMENT.md) during setup after renewing Railway.
The [operations guide](../docs/deployment.md) covers persistence and recovery.

| File | Purpose |
| --- | --- |
| `../Dockerfile` | Python 3.13 backend image and start command |
| `../requirements-runtime.lock` | Exact runtime/build dependency closure |
| `../railway.json` | One replica, health check and restart policy |
| `../frontend/vercel.json` | Next.js build and short proxy function limit |
| `backend.env.example` | Backend fields without credentials |
| `frontend.env.example` | Four server-only Vercel fields without credentials |
| `release-record.example.json` | Actual URLs, deployment IDs and verification record |
| `../scripts/prepare_deployment.py` | Generate/check private matching Production/Preview files locally |

Prepared private packs are under `data/runtime/phase-6-hosting/manual/production`
and `preview` at the project root. Credentials are populated from existing local
configuration; only exact hosting URLs remain to be supplied. These ignored files
are intended for manual environment import and must stay private.

No new remote changes or deployments were performed while preparing this handoff.
