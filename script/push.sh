#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

usage_help() {
  echo "Usage: $(basename "$0") [-h|--help] [git-push-options...]"
  echo "  Push each git submodule, then push the root photoframebuffer repository."
  echo "  Extra arguments are passed to git push in every repository."
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h | --help)
      usage_help
      exit 0
      ;;
    *)
      break
      ;;
  esac
done

cd "${ROOT}"

while read -r _ path; do
  echo "==> pushing ${path}"
  git -C "${path}" push "$@"
done < <(git config -f .gitmodules --get-regexp '^submodule\..*\.path$')

echo "==> pushing root"
git push "$@"