#!/usr/bin/env bash
# Publish the Veracross API docs mirror's GitHub Wiki.
#
# The wiki tree is GENERATED from the repo (docs/ + reference/) on every
# run — scripts/build_wiki_source.py — replacing the old frozen
# wiki-source.tar.gz flow. Idempotent: an unchanged tree means no commit
# and no push.
#
# GitHub creates a repo's backing wiki git repository (*.wiki.git) lazily —
# the FIRST wiki page must be saved via the logged-in web UI. That one-time
# step is long done; the script verifies it anyway.
#
# Then, from a machine with `gh`/git credentialed for bernie-nyc:
#   bash wiki_bootstrap.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
REPO="bernie-nyc/veracross-api-docs-mirror"
SRC="$(mktemp -d)/wiki-source"

# 1) generate the wiki tree from the current mirror state
echo "[*] generating wiki tree ..."
python3 "$DIR/scripts/build_wiki_source.py" --repo "$DIR" --out "$SRC"

# 2) verify the backing wiki repo is pushable
if ! git ls-remote "https://github.com/$REPO.wiki.git" >/dev/null 2>&1; then
  echo "ERROR: the wiki git repo is not materialized yet."
  echo "Do the one-time web step first: create a 'Home' page at"
  echo "  https://github.com/$REPO/wiki"
  exit 1
fi
echo "✓ wiki git repo is live"

# 3) clone the wiki. GitHub renders the wiki from its DEFAULT branch, which
#    is `master` (NOT gh-pages), so we force-push to master.
#    WIKI_TOKEN (Actions: secrets.GITHUB_TOKEN) authenticates the clone and
#    push — the runner's shared outbound IP is often rate-limited into a 401
#    challenge on anonymous clones, and the force-push needs auth regardless.
WIKI_URL="https://github.com/$REPO.wiki.git"
if [ -n "${WIKI_TOKEN:-}" ]; then
  [ -n "${GITHUB_ACTIONS:-}" ] && echo "::add-mask::$WIKI_TOKEN"
  echo "[debug] WIKI_TOKEN length: ${#WIKI_TOKEN}"
  WIKI_URL="https://x-access-token:***@github.com/$REPO.wiki.git"
fi
rm -rf /tmp/wiki_push
git clone -q "$WIKI_URL" /tmp/wiki_push
cd /tmp/wiki_push
git checkout -q -B master origin/master 2>/dev/null || git checkout -q -B master

# 4) replace ALL contents with the generated pages
find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -a "$SRC"/. .

PAGES=$(find . -name '*.md' ! -path './.git/*' | wc -l | tr -d ' ')
git add -A
if git diff --cached --quiet; then
  echo "✓ wiki up to date ($PAGES pages); nothing to push"
  exit 0
fi
git -c user.email="bernie-nyc@users.noreply.github.com" -c user.name="bernie-nyc" \
  commit -qm "Mirror Veracross API docs left menu as wiki pages ($PAGES, flat links)"
git push -f origin master
echo "✓ pushed $PAGES pages to master. Wiki live at https://github.com/$REPO/wiki"