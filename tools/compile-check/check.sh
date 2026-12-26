#!/usr/bin/env bash
# Check the spike's C++ against the real Unreal Engine source. Run setup.sh once first.
#
#   tools/compile-check/check.sh                 check Spike/ArenaSpike as it is now
#   tools/compile-check/check.sh --only Dash     only translation units whose path contains "Dash"
#   tools/compile-check/check.sh --no-sync       check the scratch copy as it is (used to plant test errors)
#   tools/compile-check/check.sh --game          check the game, Game/Larch, instead of the spike
#   tools/compile-check/check.sh --project DIR   check another copy of the project folder
#
# What it does: copies the project into the scratch area, runs the engine's build tool so
# that the Unreal Header Tool generates the reflection code, then runs the compiler front
# end (syntax and type checking, no code generation, no linking) on every source file of
# the game module. Exit code 0 means no errors. README.md says what this does not prove.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/env.sh
. "$HERE/lib/env.sh"

NAME=ArenaSpike
PROJECT="$(cd "$HERE/../.." && pwd)/Spike/$NAME"
LABEL="Spike/$NAME"
ONLY=""
SYNC=1
while [ $# -gt 0 ]; do
	case "$1" in
		--only) ONLY="$2"; shift 2 ;;
		--no-sync) SYNC=0; shift ;;
		--game) NAME=Larch; PROJECT="$(cd "$HERE/../.." && pwd)/Game/$NAME"; LABEL="Game/$NAME"; shift ;;
		--project) PROJECT="$(cd "$2" && pwd)"; LABEL="$2"; shift 2 ;;
		-h|--help) sed -n '2,14p' "$0"; exit 0 ;;
		*) echo "unknown option: $1" >&2; exit 2 ;;
	esac
done

say() { printf '[check] %s\n' "$*"; }
die() { printf '[check] ERROR: %s\n' "$*" >&2; exit 2; }

[ -f "$UE_CHECK_UBT" ] || die "the engine's build tool is not built yet: run tools/compile-check/setup.sh"
WORK="$UE_CHECK_SCRATCH/work/$NAME"
OUT="$UE_CHECK_SCRATCH/out/$NAME"
DIAG="$UE_CHECK_SCRATCH/diag/$NAME"
LOGS="$UE_CHECK_SCRATCH/logs"
mkdir -p "$WORK" "$OUT" "$LOGS"
rm -rf "$DIAG"; mkdir -p "$DIAG"

# ------------------------------------------------------------ 1. scratch copy
if [ "$SYNC" = 1 ]; then
	[ -f "$PROJECT/$NAME.uproject" ] || die "no $NAME.uproject in $PROJECT"
	if command -v rsync >/dev/null 2>&1; then
		rsync -a --delete --exclude Intermediate --exclude Saved --exclude Binaries --exclude DerivedDataCache "$PROJECT"/ "$WORK"/
	else
		find "$WORK" -mindepth 1 -maxdepth 1 ! -name Intermediate ! -name Saved -exec rm -rf {} +
		cp -a "$PROJECT"/. "$WORK"/
	fi
	# The copy, never the project itself, switches off the engine plugins the module does not
	# use. That keeps the header tool's work small. README.md lists what this can hide.
	python3 - "$WORK/$NAME.uproject" <<'PY'
import json, sys
path = sys.argv[1]
with open(path) as handle:
    project = json.load(handle)
project["DisableEnginePluginsByDefault"] = True
wanted = ["GameplayAbilities", "EnhancedInput"]
plugins = project.setdefault("Plugins", [])
for name in wanted:
    if not any(p.get("Name") == name for p in plugins):
        plugins.append({"Name": name, "Enabled": True})
with open(path, "w") as handle:
    json.dump(project, handle, indent="\t")
PY
	say "copied $LABEL to the scratch area"
else
	say "using the scratch copy as it is (--no-sync)"
fi

# ------------------------------------- 2. header tool and compile commands
say "running the engine's build tool (Unreal Header Tool, then compile commands)"
cd "$UE_CHECK_ENGINE"
set +e
nice -n 10 dotnet "$UE_CHECK_UBT" -Mode=GenerateClangDatabase "$NAME" Linux Development \
	-Project="$WORK/$NAME.uproject" -OutputDir="$OUT" -NoExecCodeGenActions -Log="$LOGS/ubt-gcd.txt" >"$LOGS/check-gcd.log" 2>&1
UBT_RC=$?
set -e
HEADER_TOOL_PROBLEMS="$(grep -E '\([0-9]+\): (Error|Warning): ' "$LOGS/check-gcd.log" | sed "s#$WORK/#$LABEL/#g" || true)"
if [ -n "$HEADER_TOOL_PROBLEMS" ]; then
	printf '%s\n' "$HEADER_TOOL_PROBLEMS"
fi
if [ "$UBT_RC" -ne 0 ]; then
	echo
	tail -n 15 "$LOGS/check-gcd.log" | sed "s#$WORK/#$LABEL/#g"
	say "the build tool failed (header tool errors above, full log: $LOGS/check-gcd.log)"
	exit 1
fi
say "header tool: no errors"

# ------------------------------------------------------- 3. compiler front end
say "compiling for syntax and types only, $UE_CHECK_JOBS at a time (about 20 to 40 s per file)"
set +e
python3 "$HERE/lib/syntax_check.py" "$OUT/compile_commands.json" "$NAME" "$DIAG" "$UE_CHECK_LLVM" "$UE_CHECK_JOBS" "$WORK" "$LABEL" "$ONLY"
RC=$?
set -e
if [ "$RC" -eq 0 ]; then
	say "PASSED: header tool and compiler front end found no errors"
else
	say "FAILED: see the messages above (per-file logs: $DIAG)"
fi
exit "$RC"
