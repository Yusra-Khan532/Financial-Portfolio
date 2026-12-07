#!/bin/sh
# Optional Oracle Always Free helper (docs/WORLD.md, Part 24): the same contract as GitHub Actions and Kaggle, from an always-on Ampere VM.
# Never load-bearing: GitHub Actions stays the dispatched runner and the server's reduced fallback covers a miss.
#
# Once on the VM (as an ordinary user):
#   git clone --depth 1 --filter=blob:none --sparse https://github.com/Yusra-Khan532/Financial-Portfolio.git ~/finlit
#   git -C ~/finlit sparse-checkout set finlit-platform/backend/finlit/world/offload
#   printf 'OFFLOAD_SECRET=%s\n' '<the same value as on the server>' > ~/.finlit-offload && chmod 600 ~/.finlit-offload
#   crontab -e   and add:   23 22 * * *  sh ~/finlit/finlit-platform/backend/finlit/world/offload/runners/oracle_helper.sh world-betas
# (22:23 UTC is 03:53 IST: after the server's NIGHT dispatch; the client stops at once when tonight's full results are already in.)
# Output: counts only (the client's own lines), appended to ~/finlit-offload.log.
set -eu
TASK="${1:-world-betas}"
git -C "$HOME/finlit" pull --quiet --ff-only
set -a; . "$HOME/.finlit-offload"; set +a
cd "$HOME/finlit/finlit-platform/backend"
python3 -m finlit.world.offload.client "$TASK" --runner oracle --skip-if-fresh-hours 20 >> "$HOME/finlit-offload.log" 2>&1
