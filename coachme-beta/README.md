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

`render.yaml` and `beta/Dockerfile` expect ffmpeg and those three environment variables. The key stays on the server.

The portfolio sample at `/coachme` should link here only after a real boxing report has been saved.
