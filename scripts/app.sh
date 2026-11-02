#!/usr/bin/env bash
# Run the app headless in the background on a test video so an agent can use the API and the built UI.
# Runs in test_results/app/ with a copy of the zones, so the real zones.yaml, traffic_stats.db and snapshots/
# stay untouched.
#   scripts/app.sh start [video] [model_path]   default test_videos/cars_2.avi yolov8n.pt, waits until the API answers
#   scripts/app.sh status | stop | logs
#   APP_PORT=9191 by default (9090 stays free for the user's own instance)
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_RUN_DIR="$REPO_ROOT/test_results/app"
APP_PID_FILE="$APP_RUN_DIR/app.pid"
APP_PORT="${APP_PORT:-9191}"
APP_URL="http://localhost:$APP_PORT"
READY_TIMEOUT_SECONDS=90

is_app_running() {
    [[ -f "$APP_PID_FILE" ]] && kill -0 "$(cat "$APP_PID_FILE")" 2>/dev/null
}

start_app() {
    local video_path="${1:-test_videos/cars_2.avi}" model_path="${2:-yolov8n.pt}"
    if is_app_running; then echo "already running: $APP_URL"; return 0; fi
    if curl -s "$APP_URL" >/dev/null; then echo "port $APP_PORT is used by another process" >&2; return 1; fi
    rm -rf "$APP_RUN_DIR" && mkdir -p "$APP_RUN_DIR"
    cp "$REPO_ROOT/${video_path%.*}.zones.yaml" "$APP_RUN_DIR/zones.yaml" || return 1
    # exec, so $! is the python process and stop_app kills the app itself
    (cd "$APP_RUN_DIR" && POSTGRES_CONNECTION_STRING="" exec "$REPO_ROOT/.venv/bin/python" "$REPO_ROOT/main.py" \
        --web_stream --web_port "$APP_PORT" --source "$REPO_ROOT/$video_path" --loop \
        --model_path "$REPO_ROOT/$model_path" --zone_config "$APP_RUN_DIR/zones.yaml" --audio_device -1) \
        >"$APP_RUN_DIR/app.log" 2>&1 &
    echo $! >"$APP_PID_FILE"
    for ((waited_seconds = 0; waited_seconds < READY_TIMEOUT_SECONDS; waited_seconds++)); do
        if curl -sf "$APP_URL/api/zones" >/dev/null; then echo "running: $APP_URL (log test_results/app/app.log)"; return 0; fi
        is_app_running || break
        sleep 1
    done
    echo "app did not start, last log lines:"; tail -n 20 "$APP_RUN_DIR/app.log"; stop_app >/dev/null; return 1
}

stop_app() {
    if is_app_running; then
        local app_pid waited_seconds=0
        app_pid="$(cat "$APP_PID_FILE")"
        kill "$app_pid"
        while kill -0 "$app_pid" 2>/dev/null && ((waited_seconds++ < 10)); do sleep 1; done
    fi
    rm -f "$APP_PID_FILE"
    echo "stopped"
}

case "${1:-}" in
    start) shift; start_app "$@" ;;
    stop) stop_app ;;
    status) if is_app_running; then echo "running: $APP_URL"; else echo "not running"; exit 1; fi ;;
    logs) tail -n 50 "$APP_RUN_DIR/app.log" ;;
    *) echo "usage: scripts/app.sh start [video] [model_path] | status | stop | logs" >&2; exit 2 ;;
esac
