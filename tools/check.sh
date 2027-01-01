#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Fails with the message when a file outside fixtures/ matches.
forbid() {
  local message=$1
  shift
  if git grep --untracked -nI "$@" -- . ':!fixtures'; then
    echo "$message" >&2
    exit 1
  fi
}

# The explorer's tests run the page's modules under Node. Said here, ahead of a dozen failed tests.
node -e 'DecompressionStream' 2>/dev/null || {
  echo "node 18 or newer not found: the explorer's tests run the page's modules under it" >&2
  exit 1
}

uv run ruff format --check .
uv run ruff check .
# The em-dash and the en-dash, as octal so this file holds neither.
forbid "long dash found: use a hyphen, a comma or a colon" -e "$(printf '\342\200\224')" -e "$(printf '\342\200\223')"
# Written so this line does not match itself.
forbid "local path found: this history is meant to be public" -e '/Use[r]s/'
uv run pytest -q
