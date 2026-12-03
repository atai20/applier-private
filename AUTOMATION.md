# Daily unattended apply run

This is Atai Kydyrov's private copy of apply-engine. A scheduled cloud agent runs this
once a day. Follow it exactly; if something is not covered, stop and report it.

## Run

From the repository root:

1. If `.venv/bin/python` is missing, run `bash .cursor/install.sh`.
2. Check the Workday secret exists without printing it:
   `test -n "$WORKDAY_DEFAULT_PASSWORD" && echo ok`. If it is missing, still run, and report it.
3. `cd apply-engine && ../.venv/bin/python scripts/daily_run.py --targets 15 --submit 5`
   (it takes up to about an hour; wait for it). It installs `private/` into
   `internship-apps/`, picks postings from the SimplifyJobs feed (New York and remote
   first), fills each one, submits only what the engine's gate passes, and writes the
   digest. Parse the final `DAILY_RUN_RESULT: {json}` line.
4. Save state so tomorrow does not repeat today:
   `git add internship-apps && git commit -m "Daily apply run <YYYY-MM-DD>"` and push to `master`.
   If pushing to `master` is rejected, push the branch you are on and say so in the report.
5. Report: number tried, the companies and titles submitted, and every held item with
   its reason (from the digest file under `internship-apps/digests/`).

## Never

- Edit anything under `apply-engine/`, `private/`, or `.cursor/`.
- Run `confirm`, `approve`, or pass `--tailored-resume` / `--headed`.
- Print, echo, or commit environment variables or secrets.
- Fill, type into, or submit any job form outside this engine, or create accounts yourself.
- Retry a posting the engine marked `do_not_retry`, `already_submitted`, or `needs_browser`.
- Push this repository anywhere except its own private `origin`.
