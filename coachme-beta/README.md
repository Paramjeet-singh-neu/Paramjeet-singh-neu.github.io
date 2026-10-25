# CoachMe athlete beta

Invite-only boxing beta. An athlete enters an invite code, uploads one short clip, and gets a Marengo similarity score, Pegasus coaching, and CoachCheck. They do not install FiftyOne or bring a Twelve Labs key.

This tree is the beta from the CoachMe repository: `beta/` next to the existing `coachme` package. `coachme/coach_check.py` here is the same module the plugin already uses. The FiftyOne plugin and `demo.py` stay for local demos. CounterVision, TechniqueSync, TrainingDNA, and Curate stay off this beta.

## Run

```bash
pip install -r beta/requirements.txt
```

Set `TWELVELABS_API_KEY`, `INVITE_CODES`, and `SESSION_SECRET`. Put boxing reference clips in `COACHME_REFS_DIR` (default `./demo-videos/reference`).

```bash
python -m beta
gunicorn -w 1 --timeout 120 -b 0.0.0.0:8080 beta.wsgi:app
```

The process indexes the reference library once when the cache is empty, then skips files it already stored. Each athlete clip must be mp4 or mov, at most 20 seconds and 50 MB. Each invite gets 2 analyses per day. The clip is deleted after the report is saved.

`render.yaml` and `beta/Dockerfile` expect ffmpeg. With `APP_ENV=development` the beta keeps jobs in SQLite and the reference library in `reference_cache.json`. The Twelve Labs key stays on the server.

The portfolio sample at `/coachme` should link here only after a real boxing report has been saved.

## Production

Vercel serves the page. Supabase stores jobs, feedback, and reference vectors. Render runs the Docker worker in `render.yaml` (ffmpeg and Twelve Labs). The browser uploads straight to the worker.

The code, schema, and Render blueprint are already in this repo. Accounts and secrets stay with you.

### 1. Supabase

1. Open [supabase.com/dashboard](https://supabase.com/dashboard) and create a project named CoachMe. Save the database password.
2. Open the SQL editor, paste `supabase/schema.sql`, and run it. That creates `jobs`, `feedback`, `reference_embeddings`, and private buckets `references` and `uploads`.
3. If the bucket insert fails, create those two buckets in Storage and leave them private.
4. In Project Settings → API, copy the Project URL (`https://YOUR_PROJECT_REF.supabase.co`) and the `service_role` secret.

Send those two values back. `python -m beta.publish_references` then uploads the local clips and, when `reference_cache.json` exists, the vectors already indexed on Twelve Labs.

### 2. Render

1. In Render, create a Blueprint. Connect `https://github.com/Paramjeet-singh-neu/Paramjeet-singh-neu.github.io` and branch `cursor/coachme-athlete-beta-f869`. Render reads `/render.yaml` from that branch. Do not connect the WorkLog repo.
2. Fill the secret environment variables:
   - `TWELVELABS_API_KEY`
   - `INVITE_CODES` (use `coachme-beta`, or a comma-separated list)
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_ROLE_KEY`
3. Leave `APP_ORIGIN` empty for this first deploy. Render generates `SESSION_SECRET`. `APP_ENV` is already `production`.
4. Deploy and open `https://YOUR-SERVICE.onrender.com/health`. `ready` becomes true after the worker finishes the reference index.

### 3. Vercel

1. Import this same repo and branch. Set the root directory to `coachme-beta/frontend`.
2. Set `WORKER_URL` to the Render origin, with `https` and no trailing slash. Do not put the Twelve Labs key or the service-role key on Vercel.
3. Deploy and copy the Vercel origin, for example `https://your-project.vercel.app`.

### 4. Connect the page to the worker

1. In Render, set `APP_ORIGIN` to that exact Vercel origin and redeploy.
2. Open the Vercel URL, enter an invite code, and upload an mp4 or mov of at most 20 seconds and 50 MB.

`APP_ENV=production` refuses to boot until the Supabase settings are present. The worker copies the `references` bucket down, embeds any clip whose sha256 is not already stored, and then skips those files. Each athlete clip is removed after the report is saved. Reference clips stay indexed.

The page loads `/config.js`, which sets `window.COACHME_WORKER` from `WORKER_URL`. The worker issues the session cookie only to `APP_ORIGIN`.
