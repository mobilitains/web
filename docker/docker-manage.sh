#!/bin/bash
set -euo pipefail

# Resolve Compose relative to this script, regardless of the caller's cwd.
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
docker_compose() {
    docker compose -f "$script_dir/compose.yml" "$@"
}

BUILD_NOCACHE=""
# Keep in step with docker/README.md.
usage() {
    cat <<EOF
Usage: $0 [-h] [-b] ACTION [arguments...]

Options (before ACTION):
  -h     Show this help
  -b     Rebuild the image without Docker cache first (test, serve, sh)

Actions:
  test   Without arguments, run tools/check.sh: lint, Python tests, a
         strict Hugo build and the link check (no Node in the image, so
         the Worker tests are skipped).  With arguments, run only
         pytest with them (for example: test -k slug)
  serve  Run hugo server on http://localhost:1313/ (loopback only);
         arguments are added to it (for example: serve -D)
  sh     Open a bash shell; later calls join the same container, which
         stops when the last shell exits.  Arguments go to bash
  down   Stop and remove the stack's containers and network
EOF
}
while getopts ":hb" opt; do
    case "$opt" in
        h) usage; exit 0 ;;
        b) BUILD_NOCACHE=1 ;;
        *) usage >&2; exit 1 ;;
    esac
done
shift $((OPTIND - 1))
action="${1:-}"
if [ "$#" -gt 0 ]; then shift; fi

maybe_build_nocache() {
    if [ -n "$BUILD_NOCACHE" ]; then
        docker_compose build --no-cache "$1"
    fi
}

case "$action" in
    test)
        maybe_build_nocache dev-test
        if [ "$#" -eq 0 ]; then
            docker_compose run --rm --build dev-test
        else
            docker_compose run --rm --build dev-test pytest "$@"
        fi
        ;;
    serve)
        maybe_build_nocache dev-serve
        # run does not publish ports without --service-ports.
        docker_compose run --rm --build --service-ports dev-serve \
            hugo server --bind 0.0.0.0 --port 1313 "$@"
        ;;
    sh)
        maybe_build_nocache dev-sh
        docker_compose up -d --build dev-sh
        shell_status=0
        docker_compose exec dev-sh /usr/local/bin/entrypoint.sh /bin/bash "$@" || shell_status=$?

        # Count interactive bash terminals, excluding the sleep process.
        # Cleanup must also run when the shell returns a nonzero status.
        cleanup_status=0
        num_shells=$(docker_compose exec -T dev-sh ps -eo tty,comm |
            awk '$1 ~ /^pts\// && $2=="bash" {print $1}' | sort -u | wc -l) || cleanup_status=$?
        if [ "$cleanup_status" -ne 0 ]; then
            echo "Could not check remaining shells; leaving dev-sh running." >&2
        elif [ "$num_shells" -ne 0 ]; then
            echo "${num_shells} shells still running."
        else
            docker_compose stop dev-sh || cleanup_status=$?
            if [ "$cleanup_status" -ne 0 ]; then
                echo "Could not stop dev-sh." >&2
            fi
        fi
        if [ "$shell_status" -eq 0 ]; then shell_status=$cleanup_status; fi
        exit "$shell_status"
        ;;
    down)
        docker_compose down
        ;;
    *)
        usage >&2
        if [ -n "$action" ]; then
            echo "Unrecognised action: $action" >&2
        fi
        exit 1
        ;;
esac
