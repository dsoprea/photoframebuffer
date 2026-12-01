#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

usage_help() {
  echo "Usage: $(basename "$0") [-h|--help]"
  echo "  Run unit tests for linux-framebuffer, loadframebuffer, and photoframebuffer."
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h | --help)
      usage_help
      exit 0
      ;;
    *)
      echo "error: unknown option: $1" >&2
      usage_help >&2
      exit 2
      ;;
  esac
done

cd "${ROOT}/vendor/framebuffer"
python -m unittest discover -v tests/

cd "${ROOT}/vendor/fbkit"
python -m unittest discover -v tests/

cd "${ROOT}"
python -m unittest discover -v tests/