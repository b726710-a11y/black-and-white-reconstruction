#!/usr/bin/env bash
# The private archive remains where the user keeps it.
set -euo pipefail
umask 077
source_zip="$HOME/BW-Pentru-Chat/BW-Referinte-01.zip"
if [[ $# -gt 0 && $1 != --* ]]; then
    source_zip=$1
    shift
fi
if [[ ! -r $source_zip ]]; then
    printf 'Alege arhiva prin ./start.sh "/cale/arhivă.zip" sau rulează python3 -m sdk.landscape --client Linux/session.x86_64 pentru proba sintetică.\n' >&2
    exit 2
fi
source_zip=$(realpath -- "$source_zip")
cd -- "$(dirname -- "$0")"
exec python3 -B -Es -m sdk.landscape --archive "$source_zip" --client "$PWD/Linux/session.x86_64" "$@"
