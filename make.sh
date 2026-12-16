#!/usr/bin/env bash
# One command in, one short vertical video out.
#   ./make.sh "zero maida sourdough baked before sunrise"
#   ./make.sh "topic" --notes "line one|line two|line three"
set -euo pipefail
cd "$(dirname "$0")"
exec python3 pipeline.py "$@"
