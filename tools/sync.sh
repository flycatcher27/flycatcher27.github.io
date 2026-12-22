#!/usr/bin/env bash
# One-word sync: bash tools/sync.sh
cd "$(dirname "$0")/.." || exit 1
python3 tools/sync_hugo.py /mnt/c/Photo/site-source/export --site . \
  --min-rating 4 --root-series "Selected work" --always-include Foundry "$@"
