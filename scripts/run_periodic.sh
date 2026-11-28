#!/bin/sh
set -eu

interval="$1"
shift

if [ "${INITIAL_DELAY:-0}" -gt 0 ]; then
  sleep "$INITIAL_DELAY"
fi

while true; do
  "$@" || true
  sleep "$interval"
done
