#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
exec python3 -B -Es -X utf8 -m sdk.center "$@"
