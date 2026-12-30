#!/bin/sh
CDPATH='' cd -P "$(dirname "$0")" || exit 1
if ! python3 -I -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    echo 'Install Python 3.10 or newer and run Start.sh again.' >&2
    if [ -t 0 ]; then
        printf 'Press Enter to close. '
        read -r reply
    fi
    exit 1
fi
exec sh ./Start.command
