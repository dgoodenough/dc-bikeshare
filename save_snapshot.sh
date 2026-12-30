#!/bin/bash
# Takes one snapshot with log_bikes.py and commits it to the log branch.
# Run by .github/workflows/log-bikes.yml, which sets REPO, BRANCH and GH_TOKEN.
# It goes through GitHub's API, so it never has to download the whole log.
set -eo pipefail

rm -rf snapshot
python3 log_bikes.py snapshot
[ -d snapshot ] || exit 0  # the feed was down
cd snapshot
find . -name '*.csv' | sed 's|^\./||' | while read -r file; do
  saved=$(gh api "$REPO/contents/$file?ref=$BRANCH" --jq .sha 2>/dev/null) || saved=""
  if [ "$saved" = "$(git hash-object "$file")" ]; then continue; fi
  base64 -w0 "$file" > ../content
  jq -n --rawfile content ../content --arg message "Log $file" --arg branch "$BRANCH" --arg sha "$saved" \
    '{$message, $branch, $content} + (if $sha == "" then {} else {$sha} end)' |
    gh api -X PUT "$REPO/contents/$file" --input - --silent
done
