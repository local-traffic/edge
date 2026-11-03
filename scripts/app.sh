#!/usr/bin/env bash
# Runs the app headless in the background on a test video, so an agent can use the API and the built UI.
# It runs in test_results/app/ with a copy of the video's zones: the real zones.yaml, traffic_stats.db and
# snapshots/ stay untouched.
#
# usage: scripts/app.sh start [video] [model_path]   default test_videos/cars_2.avi yolov8n.pt, waits for the API
#        scripts/app.sh open [page]                  open a page in the browser, default $APP_PAGE
#        scripts/app.sh status | stop | logs
#
# environment:
#   APP_PORT=9191         port of the app (9090 stays free for the user's own instance)
#   APP_FPS_LIMIT=0       replay speed in fps, e.g. 5 for counting by hand; 0 = as fast as detection runs
#   APP_PAGE=/stream      page opened by start
#   APP_OPEN_BROWSER=1    start opens the browser only from a terminal (never in tests or agent runs); 0 = never
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_RUN_DIR="$REPO_ROOT/test_results/app"
APP_PID_FILE="$APP_RUN_DIR/app.pid"
APP_LOG_FILE="$APP_RUN_DIR/app.log"
APP_PORT="${APP_PORT:-9191}"
APP_FPS_LIMIT="${APP_FPS_LIMIT:-0}"
APP_PAGE="${APP_PAGE:-/stream}"
APP_OPEN_BROWSER="${APP_OPEN_BROWSER:-1}"
APP_URL="http://localhost:$APP_PORT"
READY_TIMEOUT_SECONDS=90
STOP_TIMEOUT_SECONDS=10

print_usage() {
    sed -n '/^# usage:/,/^#$/p' "$0" | sed 's/^# \{0,1\}//'
}

is_app_running() {
    [[ -f "$APP_PID_FILE" ]] && kill -0 "$(cat "$APP_PID_FILE")" 2>/dev/null
}

require_running_app() {
    is_app_running && return 0
    echo "not running" >&2
    exit 1
}

# Returns 1 when the app exits or the url does not answer within READY_TIMEOUT_SECONDS.
wait_for_url() {
    local url="$1" waited_seconds
    for ((waited_seconds = 0; waited_seconds < READY_TIMEOUT_SECONDS; waited_seconds++)); do
        curl -sf "$url" >/dev/null && return 0
        is_app_running || return 1
        sleep 1
    done
    return 1
}

launch_app_in_background() {
    local video_path="$1" model_path="$2"
    local app_command=(
        "$REPO_ROOT/.venv/bin/python" "$REPO_ROOT/main.py"
        --web_stream --web_port "$APP_PORT"
        --source "$REPO_ROOT/$video_path" --loop
        --model_path "$REPO_ROOT/$model_path"
        --zone_config "$APP_RUN_DIR/zones.yaml"
        --audio_device -1
        --fps_limit "$APP_FPS_LIMIT"
    )
    # exec, so $! is the python process and stop_app kills the app itself
    (cd "$APP_RUN_DIR" && POSTGRES_CONNECTION_STRING="" exec "${app_command[@]}") >"$APP_LOG_FILE" 2>&1 &
    echo $! >"$APP_PID_FILE"
}

should_open_browser() {
    [[ -t 1 && "$APP_OPEN_BROWSER" != 0 ]]
}

start_app() {
    local video_path="${1:-test_videos/cars_2.avi}" model_path="${2:-yolov8n.pt}"
    if is_app_running; then echo "already running: $APP_URL"; return 0; fi
    if curl -s "$APP_URL" >/dev/null; then echo "port $APP_PORT is used by another process" >&2; return 1; fi

    rm -rf "$APP_RUN_DIR" && mkdir -p "$APP_RUN_DIR"
    cp "$REPO_ROOT/${video_path%.*}.zones.yaml" "$APP_RUN_DIR/zones.yaml" || return 1
    launch_app_in_background "$video_path" "$model_path"

    if ! wait_for_url "$APP_URL/api/zones"; then
        echo "app did not start, last log lines:"
        tail -n 20 "$APP_LOG_FILE"
        stop_app >/dev/null
        return 1
    fi
    echo "running: $APP_URL (log test_results/app/app.log)"
    should_open_browser || return 0
    # /metrics answers only after the first processed frame, so the page opens with a running video
    if ! wait_for_url "$APP_URL/metrics"; then
        echo "no frames after $READY_TIMEOUT_SECONDS s, see scripts/app.sh logs" >&2
        return 1
    fi
    open_page "$APP_PAGE"
}

open_page() {
    local page_url="$APP_URL${1:-$APP_PAGE}"
    xdg-open "$page_url" >/dev/null 2>&1 &
    echo "opened $page_url"
}

stop_app() {
    if is_app_running; then
        local app_pid waited_seconds
        app_pid="$(cat "$APP_PID_FILE")"
        kill "$app_pid"
        for ((waited_seconds = 0; waited_seconds < STOP_TIMEOUT_SECONDS; waited_seconds++)); do
            kill -0 "$app_pid" 2>/dev/null || break
            sleep 1
        done
    fi
    rm -f "$APP_PID_FILE"
    echo "stopped"
}

case "${1:-}" in
    start) shift; start_app "$@" ;;
    stop) stop_app ;;
    open) require_running_app; open_page "${2:-}" ;;
    status) require_running_app; echo "running: $APP_URL" ;;
    logs) tail -n 50 "$APP_LOG_FILE" ;;
    *) print_usage >&2; exit 2 ;;
esac
