#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

usage_help() {
  echo "Usage: $(basename "$0") [-h|--help]"
  echo "  Install linux-framebuffer, loadframebuffer (vendor), and photoframebuffer."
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
python -m pip install -e "."

cd "${ROOT}/vendor/image"
python -m pip install -e "."

cd "${ROOT}"
python -m pip install -e "."