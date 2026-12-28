# shellcheck shell=sh
# Shared step runner for the git hooks (sourced, not executed).
#
#   step_run [--log FILE] NAME CMD...  run CMD, print PASS/FAIL/TIMEOUT with its duration;
#                                      never stops the hook, so every step reports a result.
#                                      --log tees the output to FILE and puts the last
#                                      "=== ... ===" line (pytest summary) into the table.
#   step_skip NAME REASON              record a step that did not need to run.
#   step_fail NAME REASON              record a step that could not run (missing tool).
#   step_summary HOOK                  print the summary table; returns 1 if a step failed.
#                                      In GitHub Actions ($GITHUB_STEP_SUMMARY set) the same
#                                      table is also appended to the job summary as Markdown.
#
# STEPS_BUDGET (seconds, optional): total time budget shared by all step_run calls.
# STEPS_TMPDIR: private temporary directory, removed when the hook exits.
# Terminal output is ASCII only so that it renders on any Windows console.

STEPS_BUDGET=${STEPS_BUDGET:-}
STEPS_TMPDIR=$(mktemp -d) || {
    echo "hooks: mktemp -d failed" >&2
    exit 1
}
trap 'rm -rf "$STEPS_TMPDIR"' EXIT
trap 'exit 130' INT TERM

_steps_now_ms() {
    _ms=$(date +%s%3N 2>/dev/null)
    case "$_ms" in
        '' | *[!0-9]*) _ms=$(($(date +%s) * 1000)) ;;  # date without %N support
    esac
    printf '%s\n' "$_ms"
}

# 1234 -> 1.23
_steps_fmt_ms() {
    printf '%d.%02d' $(($1 / 1000)) $((($1 % 1000) / 10))
}

_steps_t0=$(_steps_now_ms)
_steps_records=""
_steps_total=0
_steps_bad=0

# _steps_record STATUS NAME MS NOTE
_steps_record() {
    _steps_records="${_steps_records}$1|$2|$3|$4
"
    _steps_total=$((_steps_total + 1))
    case "$1" in
        FAIL | TIMEOUT) _steps_bad=$((_steps_bad + 1)) ;;
    esac
}

step_skip() {
    echo "SKIP [$1] $2"
    _steps_record SKIP "$1" "" "$2"
}

step_fail() {
    echo "FAIL [$1] $2" >&2
    _steps_record FAIL "$1" "" "$2"
}

step_run() {
    _log=""
    if [ "$1" = "--log" ]; then
        _log=$2
        shift 2
    fi
    _name=$1
    shift

    _timeout=""
    if [ -n "$STEPS_BUDGET" ]; then
        _left=$((STEPS_BUDGET - ($(_steps_now_ms) - _steps_t0) / 1000))
        if [ "$_left" -le 0 ]; then
            echo "TIMEOUT [$_name] not started: total budget of ${STEPS_BUDGET} s exhausted" >&2
            _steps_record TIMEOUT "$_name" "" "budget ${STEPS_BUDGET} s exhausted"
            return 0
        fi
        _timeout="timeout $_left"
    fi

    echo "==> [$_name]"
    _start=$(_steps_now_ms)
    if [ -n "$_log" ]; then
        # The pipe hides the command's exit status from sh: keep it in a file.
        # shellcheck disable=SC2086
        { $_timeout "$@" 2>&1; echo $? >"$STEPS_TMPDIR/rc"; } | tee "$_log"
        _rc=$(cat "$STEPS_TMPDIR/rc")
    else
        # shellcheck disable=SC2086
        $_timeout "$@"
        _rc=$?
    fi
    _ms=$(($(_steps_now_ms) - _start))
    _secs=$(_steps_fmt_ms "$_ms")

    _note=""
    if [ -n "$_log" ] && [ -s "$_log" ]; then
        # "===== 19 passed, 2 failed in 6.64s =====" -> "19 passed, 2 failed"
        _note=$(tail -n 1 "$_log" | tr -d '\r' | sed -n -E 's/^=+ (.*) =+$/\1/p' | sed -E 's/ in [0-9.]+s( \([^)]*\))?$//')
    fi

    if [ "$_rc" -eq 0 ]; then
        echo "PASS [$_name] $_secs s"
        _steps_record PASS "$_name" "$_ms" "$_note"
    elif [ -n "$_timeout" ] && [ "$_rc" -eq 124 ]; then
        echo "TIMEOUT [$_name] $_secs s (total budget ${STEPS_BUDGET} s)" >&2
        _steps_record TIMEOUT "$_name" "$_ms" "budget ${STEPS_BUDGET} s"
    else
        echo "FAIL [$_name] $_secs s (exit $_rc)" >&2
        _steps_record FAIL "$_name" "$_ms" "${_note:-exit $_rc}"
    fi
    return 0
}

# _steps_markdown TITLE TOTAL_MS: append the records as a Markdown table to $GITHUB_STEP_SUMMARY.
_steps_markdown() {
    if [ "$_steps_bad" -eq 0 ]; then
        _verdict="PASSED ($_steps_total steps)"
    else
        _verdict="FAILED ($_steps_bad of $_steps_total steps)"
    fi
    {
        printf '### %s: %s\n\n' "$1" "$_verdict"
        printf '| Result | Step | Time | Note |\n|---|---|---:|---|\n'
        printf '%s' "$_steps_records" | while IFS='|' read -r _st _nm _ms _nt; do
            if [ -n "$_ms" ]; then
                _t="$(_steps_fmt_ms "$_ms") s"
            else
                _t="-"
            fi
            case "$_st" in
                PASS) _icon="✅ PASS" ;;
                SKIP) _icon="⏭️ SKIP" ;;
                *) _icon="❌ $_st" ;;
            esac
            # A literal | would break the Markdown table.
            printf '| %s | `%s` | %s | %s |\n' "$_icon" "$_nm" "$_t" "$(printf '%s' "$_nt" | sed 's/|/\\|/g')"
        done
        printf '| | **total** | %s s | |\n\n' "$(_steps_fmt_ms "$2")"
    } >>"$GITHUB_STEP_SUMMARY"
}

step_summary() {
    _total_ms=$(($(_steps_now_ms) - _steps_t0))
    if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
        _steps_markdown "$1" "$_total_ms"
    fi
    _line="--------------------------------------------------"
    echo ""
    printf -- '---------------- %s summary ----------------\n' "$1"
    printf '%s' "$_steps_records" | while IFS='|' read -r _st _nm _ms _nt; do
        if [ -n "$_ms" ]; then
            _t="$(_steps_fmt_ms "$_ms") s"
        else
            _t="-"
        fi
        if [ -n "$_nt" ]; then
            printf '%-8s %-20s %9s   %s\n' "$_st" "$_nm" "$_t" "$_nt"
        else
            printf '%-8s %-20s %9s\n' "$_st" "$_nm" "$_t"
        fi
    done
    echo "$_line"
    if [ "$_steps_bad" -eq 0 ]; then
        printf '%-29s %9s   -> PASSED (%d steps)\n' "total" "$(_steps_fmt_ms "$_total_ms") s" "$_steps_total"
        return 0
    fi
    printf '%-29s %9s   -> FAILED (%d of %d steps)\n' "total" "$(_steps_fmt_ms "$_total_ms") s" "$_steps_bad" "$_steps_total"
    return 1
}
