#!/usr/bin/env bash
# Runs the app in the background on a test video, in test_results/app/ with a copy of the video's zones,
# so the real zones.yaml, traffic_stats.db and snapshots/ stay untouched.
#
# usage: scripts/app.sh start [video]   default test_videos/cars_2.avi, waits until the app listens
#        scripts/app.sh status | stop
#
# environment:
#   APP_FPS_LIMIT=0   replay speed in fps, e.g. 5 for a slow replay; 0 = as fast as detection runs
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_RUN_DIR="$REPO_ROOT/test_results/app"
APP_PID_FILE="$APP_RUN_DIR/app.pid"
APP_LOG_FILE="$APP_RUN_DIR/app.log"
APP_PORT=9191
APP_URL="http://127.0.0.1:$APP_PORT"
APP_FPS_LIMIT="${APP_FPS_LIMIT:-0}"
READY_TIMEOUT_SECONDS=90

is_app_running() {
    [[ -f "$APP_PID_FILE" ]] && kill -0 "$(cat "$APP_PID_FILE")" 2>/dev/null
}

start_app() {
    local video_path="${1:-test_videos/cars_2.avi}" waited_seconds
    if is_app_running; then echo "already running: $APP_URL"; return 0; fi

    rm -rf "$APP_RUN_DIR" && mkdir -p "$APP_RUN_DIR"
    cp "$REPO_ROOT/${video_path%.*}.zones.yaml" "$APP_RUN_DIR/zones.yaml" || return 1
    # exec, so $! is the python process and stop kills the app itself
    (cd "$APP_RUN_DIR" && POSTGRES_CONNECTION_STRING="" exec "$REPO_ROOT/.venv/bin/python" "$REPO_ROOT/main.py" \
        --web_stream --web_port "$APP_PORT" --source "$REPO_ROOT/$video_path" --loop \
        --model_path "$REPO_ROOT/yolov8n.pt" --zone_config "$APP_RUN_DIR/zones.yaml" \
        --audio_device -1 --fps_limit "$APP_FPS_LIMIT") >"$APP_LOG_FILE" 2>&1 &
    echo $! >"$APP_PID_FILE"

    for ((waited_seconds = 0; waited_seconds < READY_TIMEOUT_SECONDS; waited_seconds++)); do
        # the kernel's list of listening ports, no connection to the app that a sandbox or proxy could block
        if [[ -n "$(ss -Hltn "sport = :$APP_PORT")" ]]; then
            echo "running: $APP_URL (log $APP_LOG_FILE)"
            return 0
        fi
        is_app_running || break
        sleep 1
    done
    echo "app did not start, last log lines:"
    tail -n 20 "$APP_LOG_FILE"
    stop_app >/dev/null
    return 1
}

stop_app() {
    if is_app_running; then
        local app_pid
        app_pid="$(cat "$APP_PID_FILE")"
        kill "$app_pid"
        timeout 10 tail --pid="$app_pid" -f /dev/null
    fi
    rm -f "$APP_PID_FILE"
    echo "stopped"
}

case "${1:-}" in
    start) start_app "${2:-}" ;;
    stop) stop_app ;;
    status) if is_app_running; then echo "running: $APP_URL"; else echo "not running"; exit 1; fi ;;
    *) sed -n '/^# usage:/,/^#$/p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
