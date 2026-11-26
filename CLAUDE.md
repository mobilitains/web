# Mobilitains website

Static Hugo site for https://www.mobilitains.fr/, migrated from a Django
site (`transport-nantes/tn_web`) and deployed as Cloudflare Workers static
assets.  The plan is `docs/hugo-migration-plan.md`; its "Decisions taken"
table is authoritative.  The repository is public, licensed AGPL-3.0.

## Languages

- The **website content is French (fr_FR)**: page text, front matter
  titles and descriptions, menu labels, template strings visible to
  visitors, `alt` text.  Use correct accents and French typography
  (non-breaking space before `: ; ! ?` and inside « guillemets »).
- **Everything else is British English (en_GB)**: code, identifiers,
  code comments, commit messages, documentation in `docs/`, README,
  exporter reports.

## Layout

- `config/_default/` Hugo config (language, menus, permalinks).
- `content/`, `data/`, `layouts/`, `assets/`, `static/` standard Hugo.
- `tools/export/` Python exporter from the Django Postgres dump and the
  legacy asset trees to `content/` and `data/`.  Re-runnable and
  deterministic; it writes its report outside `content/`.
- `.legacy/` (git-ignored) read-only copies of the old static/media
  trees from `nantes-6p`.  Never edit them.
- `tools/verify/` checks of the built site (links, URL coverage, content
  parity).
- `worker/`, `wrangler.jsonc` the Cloudflare Worker and its config;
  `docs/deploy.md` is the deploy runbook.
- `docs/` plans and notes.
- `docker/` optional Docker development environment (`docker/README.md`).

## Environment

Everything runs either on the host from a project-local venv, or in the
Docker development environment in `docker/` (see `docker/README.md`),
which carries the same pinned `requirements.txt` in its own venv.  Hugo
comes from PyPI in either venv; never install it system-wide.  The
exporter runs only from the host venv: it needs `tnpg`, a throwaway
Postgres container holding the production dump (see `prompt.md` for how
to start or recreate it), which the Docker network cannot reach.  The
container mounts the whole checkout read-write, `.legacy/` included.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/hugo server          # local preview
./docker/docker-manage.sh serve    # the same, in Docker
./docker/docker-manage.sh -h       # all Docker actions
```

Before running a build, test or the exporter, check which environment
you are in and say the check and its conclusion out loud.  In Docker
the working directory is `/devsrc` and `VENV=/opt/venv` is set (the
tools are on `PATH`; the host's `.venv/` is unusable there); on the
host it is a deep path like `/home/.../mobilitains/web` and `VENV` is
unset.

Jeff's interactive Bash function `dm` runs `docker/docker-manage.sh`
from the `docker/` directory, forwarding all arguments, so a request
such as `dm test` means `(cd docker && ./docker-manage.sh test)`.  Use
that explicit form when `dm` is not available in your shell.  (`dm`
prints `No docker-manage.sh present.` when the script is missing or
not executable.)

## Testing

Run `tools/check.sh` before handing off any work and before every
commit, even for changes that look unrelated.  It runs the linter, the
Python tests, the Worker tests (`node --test`), a full Hugo build that
fails on warnings, and a check of the built site's internal links.  You may
run it, and any Hugo build or test, without asking.  Never commit with
a failing check.  `./docker/docker-manage.sh test` runs the same check
in Docker and counts equally, except that the image has no Node, so it
skips the Worker tests (and says so): after changing `worker/`, run
`node --test worker/*.test.js` on the host too.  If you cannot run it either way,
say so plainly, explain why, and ask Jeff to run it; do not claim
success.

## Safety

- Never commit DB dumps, subscriber/candidate/journalist email addresses
  (`email_liste`, `email_person`, `tn_web/PRESS.txt`), mailing-list
  exports or credentials.
- `nantes-6p` (`jeff@194.195.242.20`) is read-only: read under
  `/var/www/` only; never write, restart or install there.
- Never deploy to Cloudflare without Jeff's explicit go-ahead.

## Style

- Follow the formatter/linter config (`ruff` for Python); do not impose
  your own taste or make whitespace/formatting changes unrelated to the
  task.
- Comment where it explains why, not what.
- Phase 1 does not rewrite content: record stale or broken content in
  the exporter report or the plan's "Content review list" and move on.

## Subagents

Delegate when a subtask would flood the main context with disposable
output (broad searches, large file or DB dumps, exploratory research),
or when it suits a different model (a cheaper one for a narrow,
well-specified job; a stronger one for something hard).  Do small or
tightly coupled work inline: spawning costs time and loses shared
context.

## Code review

Any non-trivial change gets an independent review before it is
committed or handed off.  Trivial means typo fixes, comment tweaks or
one-line non-logic edits; treat anything ambiguous as non-trivial.  The
same applies whatever the code's origin: your own work, another
session's, or a human's.

- During implementation, do a light self-review of each step to catch
  obvious mistakes early.
- When a change is believed complete, run a heavier review: a few
  focused reviewer subagents in parallel (correctness, security and
  privacy, compliance with these instructions), or `/code-review`.
- Say when a review starts and that you are waiting on it, count each
  launch out loud ("launching the second review subagent"), and report
  what it found and how each point was handled.
- After substantive fixes, re-review with a fresh subagent.  A review
  passes when it is clean, has only trivial findings, or only findings
  deliberately left with a stated reason.  Past about three rounds,
  suspect a loop or a deeper problem and ask Jeff.
- Reviews are read-only: they report, they do not fix or commit.
  Findings cite file and line, state the triggering condition and
  impact ("crashes when X because Y"), are ranked by severity, and stay
  within the diff plus what is needed to verify them.  Skip pre-existing
  issues, untouched lines, nitpicks and anything the linter or build
  already catches.  If nothing is found, say so.
- Judge feedback, human or subagent, on its merits.  If you disagree,
  say so and why rather than silently complying or ignoring it.

## Git

Before running any git or gh command, you must first read and follow
`GIT.md`.

When you have read this file, say so aloud: "I have read CLAUDE.md."
