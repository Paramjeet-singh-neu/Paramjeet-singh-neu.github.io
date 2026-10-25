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

Vercel serves the page. Supabase stores jobs, feedback, and reference vectors. A long-running Python worker (the Docker image in `render.yaml`, or the same image on Fly or Railway) runs ffmpeg and Twelve Labs. Uploads go from the browser straight to the worker. A Vercel function cannot accept a 50 MB clip or wait out a coaching run.

1. Create a Supabase project and run `supabase/schema.sql` in the SQL editor. That creates `jobs`, `feedback`, `reference_embeddings`, and two private Storage buckets: `references` and `uploads`.
2. Upload the boxing reference clips into the `references` bucket. Those clips are not in this repo.
3. Deploy the worker with its root directory set to `coachme-beta`. Set `APP_ENV=production`, `TWELVELABS_API_KEY`, `INVITE_CODES`, `SESSION_SECRET`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `APP_ORIGIN`. `APP_ORIGIN` is the exact Vercel origin, including `https`, with no trailing slash.
4. In Vercel, import this repo and set the project root to `coachme-beta/frontend`. Set `WORKER_URL` to the worker origin, for example `https://coachme-athlete-beta.onrender.com`. Leave the Twelve Labs key and the Supabase service-role key off Vercel.

`APP_ENV=production` refuses to boot until the Supabase settings are present, so a restart cannot fall back to an empty SQLite file. The worker copies the `references` bucket down, embeds any clip whose sha256 is not already in `reference_embeddings`, and then skips those files. Each athlete clip is stored in the `uploads` bucket for the analysis and deleted with the local file after the report is saved. Reference clips stay indexed.

The page loads `/config.js`, which sets `window.COACHME_WORKER`. On the worker that value is empty and the page calls itself. On Vercel it is `WORKER_URL`, and the browser sends the session cookie with `SameSite=None`. The cookie is only issued to `APP_ORIGIN`.
