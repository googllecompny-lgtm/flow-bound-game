#!/usr/bin/env bash
# Commits and pushes whatever is in the working tree every few minutes, so that work is
# not lost when a session stops without warning (for example at an account's usage limit).
#
#   tools/handoff/auto_checkpoint.sh [minutes]      default: every 10 minutes
#
# Run it in the background from the repository root while a session is working.
# It commits only when something changed, never rewrites history, and pushes to the
# branch that is checked out. Files that .gitattributes sends to Git LFS are left out,
# because committing them as ordinary files would be hard to undo.
# To pause it, create the file .git/checkpoint.pause; delete the file to resume.
# Extra lines for the end of its commit messages can be given in CHECKPOINT_TRAILER.
set -u
INTERVAL_MIN="${1:-10}"
cd "$(git rev-parse --show-toplevel)" || exit 1
BRANCH="$(git rev-parse --abbrev-ref HEAD)"

while true; do
	sleep $((INTERVAL_MIN * 60))
	[ -f .git/checkpoint.pause ] && continue
	[ -f .git/index.lock ] && continue

	git add -A 2>/dev/null || continue
	git diff --cached --name-only -z | while IFS= read -r -d '' f; do
		if [ "$(git check-attr filter -- "$f" | awk '{print $NF}')" = "lfs" ]; then
			git reset -q -- "$f"
		fi
	done
	if git diff --cached --quiet; then
		continue
	fi

	COUNT="$(git diff --cached --name-only | wc -l | tr -d ' ')"
	git commit -q \
		-m "Auto-checkpoint $(date -u +%H:%M) UTC: ${COUNT} files, work in progress" \
		-m "Made by tools/handoff/auto_checkpoint.sh. Files may be half-finished. docs/handoff/README.md says what was being worked on." \
		-m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>${CHECKPOINT_TRAILER:+
$CHECKPOINT_TRAILER}" || continue

	for attempt in 1 2 3 4; do
		git push -q origin "$BRANCH" && break
		sleep $((attempt * 15))
	done
done
