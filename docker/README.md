# Docker development environment

An optional alternative to the host venv: the image carries Python 3.14
and the pinned `requirements.txt` (Hugo, ruff, pytest, psycopg) in
`/opt/venv`, and the checkout is bind-mounted at `/devsrc`.  Files the
container writes (`public/`, `resources/`, caches) belong to the host
user.  Adapted from Jeff's `docker-template`.

```
./docker/docker-manage.sh [-h] [-b] ACTION [arguments...]
```

The script works from any directory.  `./docker/docker-manage.sh -h`
prints the same summary as below; keep the two in step.

Options (before the action):

| Option | Effect |
|---|---|
| `-h` | Show the help |
| `-b` | Rebuild the image without Docker cache first (`test`, `serve`, `sh`) |

Actions:

| Action | Effect |
|---|---|
| `test` | Without arguments, run `tools/check.sh`: lint, Python tests, a strict Hugo build and the link check (the image has no Node, so the Worker tests are skipped).  With arguments, run only pytest with them (`test -k slug`) |
| `serve` | Run `hugo server` on <http://localhost:1313/> (loopback only); arguments are added to it (`serve -D`) |
| `sh` | Open a bash shell; later calls join the same container, which stops when the last shell exits.  Arguments go to bash |
| `down` | Stop and remove the stack's containers and network |

`test`, `serve` and `sh` rebuild the image from cache when needed, for
example after a change to `requirements.txt`; `-b` forces a full rebuild.

The exporter is not wired up here: it needs the `tnpg` Postgres container
and `.legacy/`, and keeps running from the host venv.
