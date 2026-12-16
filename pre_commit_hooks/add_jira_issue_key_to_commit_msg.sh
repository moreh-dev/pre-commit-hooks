#!/usr/bin/env sh

set -e

fail() {
    printf '%s: %s\n' "$(basename "$0")" "$1" >&2
    exit 1
}

add_project_key() {
    PROJECT_KEYS="${PROJECT_KEYS:+$PROJECT_KEYS }$1"
}

# Parse arguments without getopt: BSD getopt (macOS) stops at the first
# non-option argument and splits arguments that contain spaces.
while [ $# -gt 0 ]; do
    case "$1" in
    -k | --key)
        [ $# -ge 2 ] || fail "option '$1' requires an argument"
        add_project_key "$2"
        shift 2
        ;;
    --key=*)
        add_project_key "${1#--key=}"
        shift
        ;;
    -k*)
        add_project_key "${1#-k}"
        shift
        ;;
    -n | --enable-no-issue)
        ENABLE_NO_ISSUE=true
        shift
        ;;
    --)
        shift
        if [ -z "$COMMIT_MSG_FILE" ] && [ $# -gt 0 ]; then
            COMMIT_MSG_FILE=$1
        fi
        break
        ;;
    -?*)
        fail "unrecognized option '$1'"
        ;;
    *)
        # prepare-commit-msg receives the message file first; ignore the
        # commit source and SHA that git may pass after it.
        if [ -z "$COMMIT_MSG_FILE" ]; then
            COMMIT_MSG_FILE=$1
        fi
        shift
        ;;
    esac
done

[ -n "$COMMIT_MSG_FILE" ] || fail "missing commit message file"

get_branch_name() {
    if BRANCH_NAME=$(git symbolic-ref --quiet --short HEAD 2>/dev/null); then
        printf '%s\n' "$BRANCH_NAME"
        return
    fi

    for REBASE_HEAD_NAME in \
        "$(git rev-parse --git-path rebase-merge/head-name)" \
        "$(git rev-parse --git-path rebase-apply/head-name)"; do
        if [ -f "$REBASE_HEAD_NAME" ]; then
            sed 's#^refs/heads/##' "$REBASE_HEAD_NAME"
            return
        fi
    done

    printf '%s\n' unknown
}

BRANCH_NAME=$(get_branch_name)
COMMIT_MSG=$(cat "$COMMIT_MSG_FILE")

for PROJECT_KEY in $PROJECT_KEYS; do
    ISSUE_KEY=$(printf '%s\n' "$BRANCH_NAME" | grep -oiE "^$PROJECT_KEY-[0-9]+" | tr '[:lower:]' '[:upper:]')

    if [ -n "$ISSUE_KEY" ]; then
        break
    fi
done

KEYS_REGEX="NO-ISSUE"
for PROJECT_KEY in $PROJECT_KEYS; do
    KEYS_REGEX="$KEYS_REGEX|$PROJECT_KEY-[0-9]+"
done

if [ -z "$ISSUE_KEY" ]; then
    if [ "$ENABLE_NO_ISSUE" = true ]; then
        ISSUE_KEY="NO-ISSUE"
    else
        exit 0
    fi
fi

# Remove existing key (case-insensitive) from the first line of the message to prevent duplication
CLEAN_MSG=$(printf '%s\n' "$COMMIT_MSG" | awk -v re="^($KEYS_REGEX): " '
    NR == 1 && match(toupper($0), toupper(re)) { $0 = substr($0, RSTART + RLENGTH) }
    { print }
')

printf '%s: %s\n' "$ISSUE_KEY" "$CLEAN_MSG" >"$COMMIT_MSG_FILE"
