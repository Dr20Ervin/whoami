#!/bin/sh
set -eu

UMAMI_WEBSITE_ID="${UMAMI_WEBSITE_ID:-}"
UMAMI_SCRIPT_SRC="${UMAMI_SCRIPT_SRC:-https://analytics.205hlab.com/pulse.js}"
UMAMI_DOMAINS="${UMAMI_DOMAINS:-me.205hlab.com}"
CONF_PATH="/tmp/umami-sub-filter.conf"

if [ -n "$UMAMI_WEBSITE_ID" ]; then
    case "$UMAMI_WEBSITE_ID" in
        [0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]-[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]-[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]-[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F]-[0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F][0-9a-fA-F])
            ;;
        *)
            printf 'ERROR: UMAMI_WEBSITE_ID must be a valid UUID (got: %s)\n' "$UMAMI_WEBSITE_ID" >&2
            exit 1
            ;;
    esac

    NL=$(printf '\nx')
    NL=${NL%x}
    CR=$(printf '\rx')
    CR=${CR%x}

    case "$UMAMI_SCRIPT_SRC" in
        *"$NL"*|*"$CR"*|*../*|*/..|*..*)
            printf 'ERROR: UMAMI_SCRIPT_SRC contains invalid characters or traversal: %s\n' "$UMAMI_SCRIPT_SRC" >&2
            exit 1
            ;;
    esac

    case "$UMAMI_DOMAINS" in
        *"$NL"*|*"$CR"*)
            printf 'ERROR: UMAMI_DOMAINS contains invalid newline characters\n' >&2
            exit 1
            ;;
    esac

    if ! printf '%s' "$UMAMI_SCRIPT_SRC" | grep -Eq '^(https://[A-Za-z0-9.-]+)?/[A-Za-z0-9._/-]+$'; then
        printf 'ERROR: UMAMI_SCRIPT_SRC contains invalid characters: %s\n' "$UMAMI_SCRIPT_SRC" >&2
        exit 1
    fi

    if ! printf '%s' "$UMAMI_DOMAINS" | grep -Eq '^[A-Za-z0-9.,_-]+$'; then
        printf 'ERROR: UMAMI_DOMAINS contains invalid characters: %s\n' "$UMAMI_DOMAINS" >&2
        exit 1
    fi

    cat > "$CONF_PATH" <<EOF
sub_filter '<!--UMAMI_TRACKER-->' '<script defer src="${UMAMI_SCRIPT_SRC}" data-website-id="${UMAMI_WEBSITE_ID}" data-domains="${UMAMI_DOMAINS}" data-do-not-track="true"></script>';
sub_filter_once on;
sub_filter_last_modified on;
EOF
else
    cat > "$CONF_PATH" <<'EOF'
sub_filter '<!--UMAMI_TRACKER-->' '';
sub_filter_once on;
sub_filter_last_modified on;
EOF
fi

exec "$@"
