#!/usr/bin/env bash
# The one check command: run it after every change. Exit code 0 = everything passed.
#   scripts/check.sh          fast (~30 s): ruff, unit tests + coverage, frontend lint + build
#   scripts/check.sh --full   + slow video pipeline tests, changed lines must be >= 80 % covered vs main
#   scripts/check.sh --ui     + Playwright UI tests against the app running a test video
#   scripts/check.sh --pi     + whole pytest suite on the rpi with Hailo (pyinfra run_tests.py)
# Each step logs to test_results/check/<step>.log; only failing steps print their tail.
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CHECK_LOG_DIR="$REPO_ROOT/test_results/check"
DIFF_COVERAGE_MIN_PERCENT=80

run_full=false run_ui=false run_pi=false
for check_option in "$@"; do
    case "$check_option" in
        --full) run_full=true ;;
        --ui) run_ui=true ;;
        --pi) run_pi=true ;;
        *) echo "unknown option $check_option" >&2; exit 2 ;;
    esac
done

cd "$REPO_ROOT" || exit 2
rm -rf "$CHECK_LOG_DIR" && mkdir -p "$CHECK_LOG_DIR"
failed_steps=()

run_step() {
    local step_name="$1"; shift
    local step_log="$CHECK_LOG_DIR/$step_name.log"
    local step_start=$SECONDS
    if "$@" >"$step_log" 2>&1; then
        echo "ok    $step_name ($((SECONDS - step_start)) s)"
    else
        echo "FAIL  $step_name ($((SECONDS - step_start)) s), log: ${step_log#"$REPO_ROOT"/}"
        tail -n 30 "$step_log" | sed 's/^/      /'
        failed_steps+=("$step_name")
    fi
}

pytest_marker_args=(-m "not slow")
$run_full && pytest_marker_args=()

run_step ruff uv run ruff check .
run_step pytest uv run pytest "${pytest_marker_args[@]}" -q -p no:cacheprovider \
    --cov --cov-report=term --cov-report=xml:test_results/coverage.xml --cov-report=html:test_results/coverage
grep -E "^TOTAL" "$CHECK_LOG_DIR/pytest.log" | sed 's/^/      coverage /'
run_step frontend-lint npm --prefix frontend run lint
run_step frontend-build npm --prefix frontend run build

if $run_full; then
    run_step diff-coverage uv run diff-cover test_results/coverage.xml --compare-branch=main \
        --fail-under="$DIFF_COVERAGE_MIN_PERCENT"
fi
$run_ui && run_step ui uv run pytest tests/ui --ui -q -p no:cacheprovider
$run_pi && run_step pi uv run pyinfra pyinfra/inventory.py pyinfra/run_tests.py --limit rpi -y

if ((${#failed_steps[@]})); then
    echo "CHECK FAILED: ${failed_steps[*]}"
    exit 1
fi
echo "CHECK PASSED"
