#!/bin/sh
# Launches a plugin hook script with the first Python 3.9+ on PATH (`python3`, else `python`): run-python.sh <script> [args...]
# With none, prints one stderr line and exits 1 (a non-blocking hook error).
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    exec "$py" "$@"
  fi
done
echo "cdk: Python 3.9+ is required for the plugin hooks and was not found" >&2
exit 1
