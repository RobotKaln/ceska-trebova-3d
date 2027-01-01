#!/bin/sh
# Puts the built viewer on the branch gh-pages, which GitHub Pages shows. The branch always holds one commit, so that
# the repository does not grow by the whole town with each publishing.
set -eu
cd "$(dirname "$0")/.."
[ -z "$(git status --porcelain)" ] || { echo "commit first: what is published must be in the repository"; exit 1; }
npm run --silent build
npm run --silent check
index=$(mktemp -u)
GIT_INDEX_FILE=$index git --work-tree=dist add --all --force .
tree=$(GIT_INDEX_FILE=$index git write-tree)
rm -f "$index"
commit=$(git commit-tree "$tree" -m "The viewer built from $(git rev-parse --short HEAD)")
git push --force origin "$commit:refs/heads/gh-pages"
