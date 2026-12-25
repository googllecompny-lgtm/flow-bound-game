#!/usr/bin/env bash
#
# tools/build_art.sh
# One command that rebuilds every generated art file and preview picture from the scripts.
#
# WHAT IT REBUILDS
#   Art/Export/                          the files that go into Unreal Engine: the arena kit, the
#                                        effects kit (meshes and textures), the placeholder character
#   Art/Source/                          the generated Blender files
#   docs/art/previews/                   the preview pictures
#   docs/legal/asset-licence-ledger.md   the licence ledger (generated from docs/legal/ledger/*.csv)
# Art/Export/ and Art/Source/ are not stored in Git; this script is how they come back.
# The preview pictures are stored in Git and are overwritten in place.
#
# WHAT YOU NEED
#   Blender 5.2 LTS or 5.3, in one of two forms:
#
#   1. Blender as a Python module (the form every script here was written and run with).
#      Set it up once; it takes under a minute:
#          python3 -m venv --system-site-packages ~/bl
#          ~/bl/bin/pip install bpy==5.2.6 Pillow
#      Then tell this script where that Python is, through the variable BL_PY:
#          BL_PY=~/bl/bin/python tools/build_art.sh
#      BL_PY is whatever Python can "import bpy". Nothing else on the machine has to be
#      called "blender".
#
#   2. A normal Blender program. When BL_PY is not set and a program called "blender" is on
#      the PATH (or the variable BLENDER holds its full path), every Blender script is run as
#          blender --background --factory-startup --python-exit-code 1 --python script.py -- arguments
#      Tried from clean on 25 December 2026 on Windows 11 in Git Bash with Blender 5.3.1:
#          BLENDER="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" tools/build_art.sh
#      In this form the plain-Python steps need a python3 with numpy and Pillow, and the
#      arena previews are only re-rendered if Blender's own Python has Pillow (without it
#      they would lose their labels, so they are left as they are).
#
#   PY (optional) is the Python for the steps that need no Blender. It needs numpy and
#   Pillow. Default: BL_PY when that is set, otherwise python3.
#
#   On Windows, run this from Git Bash, or run the commands that --dry-run prints by hand.
#
#   Preview pictures from another machine or Blender version differ a little even when nothing
#   changed: other fonts on the labelled sheets, other rounding in the renders. Look before
#   storing a new one in Git.
#
# USE (from anywhere; the script finds the repository root itself)
#   tools/build_art.sh                   build everything: about 15 minutes on two processor threads
#   tools/build_art.sh --no-previews     only Art/Export and Art/Source, no rendering: under a minute
#   tools/build_art.sh --only arena,vfx  only these tracks: arena, vfx, characters, animlib, assets
#   tools/build_art.sh --tests           also run each track's automated tests after building it
#   tools/build_art.sh --fetch           also download the third-party files the manifests list
#   tools/build_art.sh --check           build nothing; run the consistency checks (no Blender needed)
#   tools/build_art.sh --dry-run         build nothing; print the commands that would run
#   tools/build_art.sh --verbose         show the full output of every step, not only its result
#   tools/build_art.sh --keep-logs       keep the folder with every step's output
#
# HOW IT BEHAVES
#   - It stops at the first step that fails, shows the end of that step's output and says
#     where the whole output is.
#   - It ends with a short summary: what is on disk now, how long each step took.
#   - It never downloads anything unless --fetch is given. With --fetch it asks
#     tools/assets/fetch_assets.py for the files listed in Art/ThirdParty/manifests/ and
#     nothing else, and says so plainly when the manifests list nothing.
#   - Rendering is Cycles on the processor with two threads (each script sets that itself).
#     Run one build at a time on a small machine.
#   - PYTHONHASHSEED=0 is set, which makes the effects kit's FBX files identical from run
#     to run (see Art/VFX/README.md). It has no effect under a normal Blender program.
#
# WHAT IT DOES NOT DO
#   - It does not render preview sheets of third-party files or take inventory of the
#     animation library. None exists yet, because no third-party file has been pinned.
#     When the first files are pinned, follow "Previews" in tools/assets/README.md and
#     section 3 of Art/AnimLibrary/README.md by hand, look at the results, and then add
#     those commands here.
#   - It does not run Art/AnimLibrary/read_published_clip_list.py, which reads a list from
#     the web. Its result, published_clips.csv, is stored in Git.
#   - It does not touch Unreal Engine. tools/unreal/import_art.py is meant to import the files
#     and measure what arrived (not run yet); each track's document has the checklist of what is left to look at.
#
# The commands are the ones in each track's README: Art/Arena, Art/VFX, Art/Characters,
# Art/AnimLibrary and tools/assets. If a README and this script ever disagree, the README
# of the track is right about its own scripts; correct this file.

set -euo pipefail

START_DIR="$PWD"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

ONLY=""
PREVIEWS=1
TESTS=0
FETCH=0
CHECK=0
DRY_RUN=0
VERBOSE=0
KEEP_LOGS=0
ALL_TRACKS="arena vfx characters animlib assets"

usage() {
    # Print the header comment of this file, without the leading "# ".
    sed -n '3,/^set -euo pipefail/p' "${BASH_SOURCE[0]}" | sed -e '$d' -e 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
    case "$1" in
        --only)        [ $# -ge 2 ] || { echo "build_art: --only needs a list, for example --only arena,vfx" >&2; exit 2; }
                       ONLY="$(printf '%s' "$2" | tr ',' ' ')"; shift ;;
        --only=*)      ONLY="$(printf '%s' "${1#--only=}" | tr ',' ' ')" ;;
        --no-previews) PREVIEWS=0 ;;
        --tests)       TESTS=1 ;;
        --fetch)       FETCH=1 ;;
        --check)       CHECK=1 ;;
        --dry-run)     DRY_RUN=1 ;;
        --verbose)     VERBOSE=1 ;;
        --keep-logs)   KEEP_LOGS=1 ;;
        -h|--help)     usage; exit 0 ;;
        *)             echo "build_art: unknown option '$1' (try --help)" >&2; exit 2 ;;
    esac
    shift
done

for track in $ONLY; do
    case " $ALL_TRACKS " in
        *" $track "*) ;;
        *) echo "build_art: unknown track '$track' (the tracks are: $ALL_TRACKS)" >&2; exit 2 ;;
    esac
done

want() {  # want TRACK: is this track selected?
    [ -z "$ONLY" ] && return 0
    case " $ONLY " in *" $1 "*) return 0 ;; esac
    return 1
}

fmt_time() {
    if [ "$1" -ge 60 ]; then printf '%d min %02d s' $(($1 / 60)) $(($1 % 60)); else printf '%d s' "$1"; fi
}

# A path given relative to where the script was started must still work after the cd below.
# (Do not resolve links here: the python of a virtual environment is a link, and following
# it would lose the environment.)
absolute() {
    case "$1" in
        /*|[A-Za-z]:*) printf '%s' "$1" ;;
        */*)           printf '%s/%s' "$START_DIR" "$1" ;;
        *)             printf '%s' "$1" ;;
    esac
}

cd "$ROOT"

# ---------------------------------------------------------------------------------------------
# Which Blender, which Python
# ---------------------------------------------------------------------------------------------
MODE=none
BL_DESC="none"
BLENDER_BIN=""
BLENDER_HAS_PILLOW=1

if [ -n "${BL_PY:-}" ]; then
    BL_PY="$(absolute "$BL_PY")"
    MODE=module
elif command -v "${BLENDER:-blender}" >/dev/null 2>&1; then
    BLENDER_BIN="$(absolute "${BLENDER:-blender}")"
    MODE=blender
fi

if [ -n "${PY:-}" ]; then
    PY="$(absolute "$PY")"
elif [ "$MODE" = module ]; then
    PY="$BL_PY"
elif command -v python3 >/dev/null 2>&1; then
    PY=python3
else
    PY=python
fi

if [ "$CHECK" = 0 ] && [ "$MODE" = none ]; then
    cat >&2 <<'EOF'
build_art: no Blender found.

Set BL_PY to a Python that has Blender's bpy module. To make one (under a minute):
    python3 -m venv --system-site-packages ~/bl
    ~/bl/bin/pip install bpy==5.2.6 Pillow
    BL_PY=~/bl/bin/python tools/build_art.sh
Or put a Blender 5.2 or 5.3 program called "blender" on the PATH, or set BLENDER to its full path.
EOF
    exit 2
fi

if ! "$PY" -c "import numpy, PIL" >/dev/null 2>&1; then
    echo "build_art: the Python '$PY' cannot import numpy and Pillow, which the texture and" >&2
    echo "preview steps need. Install them:   $PY -m pip install numpy Pillow" >&2
    echo "or set PY to a Python that has them." >&2
    exit 2
fi

if [ "$CHECK" = 0 ]; then
    if [ "$MODE" = module ]; then
        if ! BL_DESC="$("$BL_PY" -c "import bpy; print(bpy.app.version_string)" 2>/dev/null | tail -n 1)" || [ -z "$BL_DESC" ]; then
            echo "build_art: BL_PY is '$BL_PY', but that Python cannot import bpy." >&2
            echo "Install it:   $BL_PY -m pip install bpy==5.2.6" >&2
            exit 2
        fi
        BL_DESC="Blender $BL_DESC as a Python module ($BL_PY)"
    else
        BL_DESC="$("$BLENDER_BIN" --version 2>/dev/null | head -n 1) ($BLENDER_BIN)"
        if ! "$BLENDER_BIN" --background --factory-startup --python-exit-code 1 --python-expr "import PIL" >/dev/null 2>&1; then
            BLENDER_HAS_PILLOW=0
        fi
    fi
    case "$BL_DESC" in
        *"5.2."*|*"5.3."*) ;;
        *) echo "build_art: note: the scripts were run with Blender 5.2.6 and 5.3.1; this is $BL_DESC." ;;
    esac
fi

export PYTHONHASHSEED=0

# ---------------------------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------------------------
WORK="${TMPDIR:-/tmp}/build_art.DRYRUN"   # in a dry run this name is only printed, never created
WORK_MADE=0
STEP=0
FAILED=0
TIMES=()
NOTES=()
T_START=$SECONDS

cleanup() {
    local status=$?
    if [ "$WORK_MADE" = 1 ] && [ -d "$WORK" ]; then
        if [ "$status" -eq 0 ] && [ "$KEEP_LOGS" = 0 ]; then
            rm -rf "$WORK"
        else
            echo "The output of every step is in: $WORK/logs"
        fi
    fi
    if [ "$status" -ne 0 ] && [ "$FAILED" = 0 ] && [ "$STEP" -gt 0 ]; then
        echo "build_art: stopped with exit code $status after step $STEP." >&2
    fi
}
trap cleanup EXIT

if [ "$DRY_RUN" = 0 ] && [ "$CHECK" = 0 ]; then
    WORK="$(mktemp -d "${TMPDIR:-/tmp}/build_art.XXXXXX")"
    WORK_MADE=1
    mkdir -p "$WORK/logs"
fi

note() {
    NOTES+=("$1")
    echo "     note: $1"
}

run_step() {  # run_step "what it does" command [arguments...]
    local label="$1"; shift
    STEP=$((STEP + 1))
    if [ "$DRY_RUN" = 1 ]; then
        printf '[%02d] %s\n' "$STEP" "$label"
        printf '    '; printf ' %q' "$@"; printf '\n'
        return 0
    fi
    local log t0 rc=0
    log="$WORK/logs/$(printf '%02d' "$STEP").log"
    printf '[%02d] %s ... ' "$STEP" "$label"
    t0=$SECONDS
    if [ "$VERBOSE" = 1 ]; then
        printf '\n'
        "$@" 2>&1 | tee "$log" || rc=$?
    else
        "$@" >"$log" 2>&1 || rc=$?
    fi
    local took; took="$(fmt_time $((SECONDS - t0)))"
    if [ "$rc" -ne 0 ]; then
        FAILED=1
        printf 'FAILED (exit code %d after %s)\n' "$rc" "$took"
        echo "----- the end of this step's output -----"
        tail -n 40 "$log"
        echo "-----------------------------------------"
        echo "build_art: stopped at step $STEP: $label"
        exit "$rc"
    fi
    printf 'ok (%s)\n' "$took"
    TIMES+=("$(printf '%-66s %s' "$label" "$took")")
}

py() {  # py "what it does" script-or-option [arguments...]      a step that needs no Blender
    local label="$1"; shift
    run_step "$label" "$PY" "$@"
}

bl() {  # bl "what it does" script.py [arguments...]             a step that runs inside Blender
    local label="$1" script="$2"; shift 2
    if [ "$MODE" = module ]; then
        run_step "$label" "$BL_PY" "$script" -- "$@"
    else
        # --factory-startup: ignore this person's own settings, start-up file and add-ons, so that
        # every machine builds the same thing.
        run_step "$label" "$BLENDER_BIN" --background --factory-startup --python-exit-code 1 --python "$script" -- "$@"
    fi
}

count() {  # count FOLDER PATTERN: how many files match, at any depth
    if [ -d "$1" ]; then find "$1" -type f -name "$2" | wc -l | tr -d ' '; else echo 0; fi
}

manifest_items() {
    "$PY" - <<'EOF'
import glob, json
total = 0
for path in sorted(glob.glob("Art/ThirdParty/manifests/*.json")):
    with open(path, encoding="utf-8") as handle:
        total += len(json.load(handle).get("items", []))
print(total)
EOF
}

# ---------------------------------------------------------------------------------------------
# --check: the consistency checks. Reads only; needs no Blender.
# ---------------------------------------------------------------------------------------------
if [ "$CHECK" = 1 ]; then
    exec "$PY" - "$PY" <<'EOF'
import glob, hashlib, json, os, re, subprocess, sys
from PIL import Image

python = sys.argv[1]
failures = 0


def report(ok, what, detail):
    global failures
    failures += 0 if ok else 1
    print("%s  %s\n      %s" % ("PASS" if ok else "FAIL", what, detail))


def git(*args):
    try:
        done = subprocess.run(("git",) + args, capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout.splitlines() if done.returncode == 0 else None


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def files_under(folder):
    found = []
    for base, _dirs, names in os.walk(folder):
        found += [os.path.join(base, name).replace(os.sep, "/") for name in names]
    return sorted(found)


# 1. Names of the files that go into Unreal.
word = r"[A-Z0-9][A-Za-z0-9]*"
mesh_name = re.compile(r"^(SM|SK|A)_[A-Z][A-Za-z0-9]*(_%s)*\.fbx$" % word)
texture_name = re.compile(r"^T_[A-Z][A-Za-z0-9]*(_%s)*_(D|N|M|ORM|H)\.png$" % word)
reports = {"export_report.json", "export_manifest.json"}
exported = files_under("Art/Export")
bad = [path for path in exported
       if not (mesh_name.match(os.path.basename(path)) or texture_name.match(os.path.basename(path))
               or os.path.basename(path) in reports)]
kinds = {}
for path in exported:
    key = os.path.basename(path).split("_")[0] if os.path.basename(path) not in reports else "report"
    kinds[key] = kinds.get(key, 0) + 1
if not exported:
    report(False, "Names in Art/Export", "Art/Export is empty or missing. Run tools/build_art.sh first.")
else:
    report(not bad, "Names in Art/Export follow the prefix convention",
           "%d files: %s. %s" % (len(exported), ", ".join("%d %s" % (kinds[k], k) for k in sorted(kinds)),
                                 "All fit." if not bad else "These do not fit: " + ", ".join(bad)))

# 2. Third-party files: never in Git, never outside the download cache.
tracked = git("ls-files")
if tracked is None:
    report(False, "Third-party files stay out of Git", "Could not ask Git (is this a Git checkout, and is git installed?).")
else:
    in_folder = [p for p in tracked if p.startswith("Art/ThirdParty/")]
    stray = [p for p in in_folder if not (p == "Art/ThirdParty/README.md" or re.match(r"^Art/ThirdParty/manifests/[^/]+\.json$", p))]
    cached_in_git = [p for p in tracked if "/_cache/" in p]
    ignored = git("check-ignore", "Art/ThirdParty/_cache/anything") is not None
    items = []
    for path in sorted(glob.glob("Art/ThirdParty/manifests/*.json")):
        with open(path, encoding="utf-8") as handle:
            items += json.load(handle).get("items", [])
    cache_files = files_under("Art/ThirdParty/_cache")
    third_party_hashes = {item.get("sha256") for item in items if item.get("sha256")}
    third_party_hashes |= {sha256(path) for path in cache_files}
    copies = []
    if third_party_hashes:
        candidates = set(tracked) | set(files_under("Art/Export")) | set(files_under("Art/Source"))
        copies = [p for p in sorted(candidates) if os.path.isfile(p) and not p.startswith("Art/ThirdParty/_cache/")
                  and sha256(p) in third_party_hashes]
    ok = not stray and not cached_in_git and ignored and not copies
    detail = ("Git holds %d files under Art/ThirdParty (the README and the manifests). The cache folder is %s by Git. "
              "The manifests list %d files; the cache holds %d files."
              % (len(in_folder), "ignored" if ignored else "NOT ignored", len(items), len(cache_files)))
    if third_party_hashes:
        detail += " No tracked or generated file has the same content as a third-party file." if not copies else ""
    else:
        detail += " So there is no third-party file to find anywhere: this check passes because nothing has been downloaded."
    if stray:
        detail += " Unexpected files in Git: " + ", ".join(stray) + "."
    if cached_in_git:
        detail += " Cache files in Git: " + ", ".join(cached_in_git) + "."
    if copies:
        detail += " Copies of third-party files outside the cache: " + ", ".join(copies) + "."
    report(ok, "No third-party file is in Git or outside the download cache", detail)

# 3. Preview pictures: at most 10 per track, each at most 1600 px wide and under 400 KB.
problems, total, per_track, widest, largest = [], 0, {}, 0, 0
for path in files_under("docs/art/previews"):
    track = path.split("/")[3] if path.count("/") >= 4 else "(top)"
    per_track[track] = per_track.get(track, 0) + 1
    size = os.path.getsize(path)
    total += size
    largest = max(largest, size)
    if not path.lower().endswith((".png", ".jpg", ".jpeg")):
        problems.append("%s is not a PNG or JPEG" % path)
        continue
    with Image.open(path) as image:
        width = image.size[0]
    widest = max(widest, width)
    if width > 1600:
        problems.append("%s is %d px wide" % (path, width))
    if size >= 400000:
        problems.append("%s is %d KB" % (path, size // 1000))
problems += ["%s has %d pictures" % (track, n) for track, n in sorted(per_track.items()) if n > 10]
report(not problems and bool(per_track), "Preview pictures obey the limits (10 per track, 1600 px wide, under 400 KB)",
       "%d pictures: %s. Widest %d px, largest %d KB, all together %.1f MB.%s"
       % (sum(per_track.values()), ", ".join("%s %d" % (t, n) for t, n in sorted(per_track.items())), widest,
          largest // 1000, total / 1e6, "" if not problems else " Problems: " + "; ".join(problems) + "."))

# 4. The manifests are valid and the ledger is current.
for what, command in (("The third-party manifests are valid", ["tools/assets/validate_manifests.py"]),
                      ("The licence ledger is up to date with its data and the manifests", ["tools/assets/make_ledger.py", "--check"])):
    done = subprocess.run([python] + command, capture_output=True, text=True)
    lines = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    report(done.returncode == 0, what, lines[-1] if lines else "(no output)")

# 5. Links and pictures in the art documents point at files that exist.
documents = (glob.glob("docs/art/*.md") + glob.glob("docs/legal/*.md") + glob.glob("Art/*/README.md")
             + ["docs/design/arena-greybox-01.md", "tools/README.md", "tools/assets/README.md"])
broken, checked = [], 0
for document in sorted(set(d for d in documents if os.path.isfile(d))):
    with open(document, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
            continue
        checked += 1
        local = os.path.normpath(os.path.join(os.path.dirname(document), target.split("#")[0]))
        if not os.path.exists(local):
            broken.append("%s -> %s" % (document, target))
report(not broken, "Links and pictures in the art documents point at files that exist",
       "%d local links checked.%s" % (checked, "" if not broken else " Broken: " + "; ".join(broken) + "."))

print()
print("Consistency checks: %s." % ("all passed" if not failures else "%d FAILED" % failures))
sys.exit(1 if failures else 0)
EOF
fi

# ---------------------------------------------------------------------------------------------
# The build
# ---------------------------------------------------------------------------------------------
echo "build_art: repository $ROOT"
echo "build_art: Blender scripts run with $BL_DESC"
echo "build_art: other Python steps run with $PY"
[ "$DRY_RUN" = 1 ] && echo "build_art: dry run. Nothing is built; these are the commands, in order:"

ITEMS="$(manifest_items)"
THIRD_PARTY="Third-party files: the manifests list $ITEMS. Nothing was downloaded (that only happens with --fetch)."
if [ "$FETCH" = 1 ]; then
    if [ "$ITEMS" = 0 ]; then
        THIRD_PARTY="Third-party files: NOTHING TO FETCH. The manifests in Art/ThirdParty/manifests/ list no files, because no third-party file has been pinned yet. docs/art/cc0-asset-shortlist.md says what a person has to do first."
        echo "     $THIRD_PARTY"
    else
        THIRD_PARTY="Third-party files: the $ITEMS files the manifests list were fetched or found in place, and verified."
    fi
    # With nothing listed this asks for nothing and makes no connection; it is run all the same,
    # so that the command is the same on the day the manifests have something in them.
    py "Third-party files: fetch what the manifests list, verify, unpack" tools/assets/fetch_assets.py
fi

if want arena; then
    py "Arena: full layout file from its hand-written half" Art/Arena/generate_layout.py
    py "Arena: layout checker" Art/Arena/check_layout.py
    if [ "$DRY_RUN" = 0 ] && ! "$PY" Art/Arena/sync_metrics.py --check >"$WORK/logs/sync_metrics.log" 2>&1; then
        note "the arena's movement numbers differ from the learning spike's source. The arena was built from Art/Arena/movement_metrics.json as it is. Run: $PY Art/Arena/sync_metrics.py"
    fi
    if [ "$PREVIEWS" = 0 ]; then
        bl "Arena: kit meshes, collision hulls, FBX files, .blend, re-import check" Art/Arena/build_arena.py --export --blend --verify
    elif [ "$BLENDER_HAS_PILLOW" = 0 ]; then
        note "the arena previews were NOT re-rendered: this Blender's Python has no Pillow, so they would lose their titles and labels. Use BL_PY, or install Pillow into Blender (Art/Arena/README.md says how)."
        bl "Arena: kit meshes, collision hulls, FBX files, .blend, re-import check" Art/Arena/build_arena.py --export --blend --verify
    else
        bl "Arena: kit meshes, collision hulls, FBX files, .blend, re-import check, previews" Art/Arena/build_arena.py --all
    fi
    if [ "$TESTS" = 1 ]; then
        py "Arena: automated tests" -m unittest discover -s Art/Arena/tests
    fi
fi

if want vfx; then
    py "Effects kit: textures" Art/VFX/make_textures.py
    bl "Effects kit: meshes, FBX files, .blend, read-back check" Art/VFX/make_meshes.py
    if [ "$PREVIEWS" = 1 ]; then
        py "Effects kit: texture sheets (previews 01 to 05)" Art/VFX/make_texture_previews.py
        if [ "$MODE" = module ]; then
            bl "Effects kit: mesh sheets (previews 06 to 08)" Art/VFX/make_mesh_previews.py
        else
            # A stock Blender has no Pillow, so the script's two stages run separately.
            bl "Effects kit: mesh pictures, rendered" Art/VFX/make_mesh_previews.py --render-only --cells "$WORK/vfx_cells"
            py "Effects kit: mesh sheets (previews 06 to 08), laid out" Art/VFX/make_mesh_previews.py --compose-only --cells "$WORK/vfx_cells"
        fi
    fi
    if [ "$TESTS" = 1 ]; then
        py "Effects kit: automated tests" -m unittest discover -s Art/VFX/tests
    fi
fi

if want characters; then
    bl "Placeholder character: mannequin, test skeleton and clips (.blend)" Art/Characters/build_test_mannequin.py
    bl "Placeholder character: rig check" Art/Characters/validate_rig.py
    bl "Placeholder character: FBX export" Art/Characters/export_character.py
    bl "Placeholder character: round-trip check of the exported files" Art/Characters/roundtrip_check.py
    py "Placeholder character: second check of the files, without Blender" Art/Characters/inspect_fbx.py Art/Export/Characters/TestMannequin
    if [ "$PREVIEWS" = 1 ]; then
        bl "Placeholder character: previews" Art/Characters/render_previews.py
    fi
    if [ "$TESTS" = 1 ]; then
        bl "Placeholder character: automated tests" Art/Characters/tests/run_tests.py
    fi
fi

if want animlib; then
    if [ "$PREVIEWS" = 1 ]; then
        py "Animation survey: coverage totals and chart" Art/AnimLibrary/make_coverage_chart.py
        # The one picture of this track that is rendered shows a generated block figure, not
        # library art: it proves the contact-sheet tool. These options reproduce it exactly.
        bl "Animation survey: generated test figure (outside the repository)" Art/AnimLibrary/make_selftest_fixture.py --out-dir "$WORK/animlib_fixture"
        bl "Animation survey: contact sheet of the test figure" Art/AnimLibrary/render_contact_sheet.py \
            --input "$WORK/animlib_fixture/SelfTest_Pack/Unreal-Godot/SelfTest_Anims.glb" --all-clips --max-clips 6 \
            --out-dir docs/art/previews/animlib --name animlib_tool_selftest_sheet \
            --list-csv "$WORK/animlib_selftest_result.csv" \
            --title "TOOL TEST ONLY: a generated block figure, NOT the library's art or motion"
    fi
    if [ "$TESTS" = 1 ]; then
        bl "Animation survey: self-test of the inventory tool" Art/AnimLibrary/selftest.py
    fi
fi

if want assets; then
    py "Third-party manifests: validate" tools/assets/validate_manifests.py
    py "Licence ledger: regenerate docs/legal/asset-licence-ledger.md" tools/assets/make_ledger.py
    if [ "$PREVIEWS" = 1 ]; then
        bl "Asset preview tools: self-test pictures (made-up textures)" tools/assets/render_surface_previews.py --selftest
        py "Asset preview tools: self-test sheet" tools/assets/make_contact_sheets.py --selftest
    fi
    if [ "$TESTS" = 1 ]; then
        py "Asset tools: automated tests" -m unittest discover -s tools/assets/tests
    fi
fi

if [ "$DRY_RUN" = 1 ]; then
    echo "build_art: dry run finished. $STEP commands listed, nothing run."
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------------------------
echo
echo "================ build_art: finished without errors ================"
echo "$STEP steps in $(fmt_time $((SECONDS - T_START))), with $BL_DESC."
echo
echo "On disk now:"
printf '  %-28s %s FBX (%s SM_ static meshes), %s report\n' "Art/Export/Arena" \
    "$(count Art/Export/Arena '*.fbx')" "$(count Art/Export/Arena 'SM_*.fbx')" "$(count Art/Export/Arena '*.json')"
printf '  %-28s %s FBX (%s SM_ static meshes), %s PNG (%s T_ textures)\n' "Art/Export/VFX" \
    "$(count Art/Export/VFX '*.fbx')" "$(count Art/Export/VFX 'SM_*.fbx')" "$(count Art/Export/VFX '*.png')" "$(count Art/Export/VFX 'T_*.png')"
printf '  %-28s %s FBX (%s SK_ skeletal mesh, %s A_ animations), %s report\n' "Art/Export/Characters" \
    "$(count Art/Export/Characters '*.fbx')" "$(count Art/Export/Characters 'SK_*.fbx')" "$(count Art/Export/Characters 'A_*.fbx')" "$(count Art/Export/Characters '*.json')"
printf '  %-28s %s .blend files\n' "Art/Source" "$(count Art/Source '*.blend')"
for track in arena vfx characters animlib assets; do
    printf '  %-28s %s pictures\n' "docs/art/previews/$track" "$(count "docs/art/previews/$track" '*.*')"
done
echo
echo "$THIRD_PARTY"
if [ "$PREVIEWS" = 0 ]; then
    echo "Previews were not rendered (--no-previews); the pictures in docs/art/previews/ are as they were."
fi
if [ "${#NOTES[@]}" -gt 0 ]; then
    echo
    echo "Notes:"
    for line in "${NOTES[@]}"; do echo "  - $line"; done
fi
echo
if [ "${#TIMES[@]}" -gt 0 ]; then
    echo "Time per step:"
    for line in "${TIMES[@]}"; do echo "  $line"; done
fi
if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    # Compared by content: on Windows, git status also lists files whose line endings alone differ.
    CHANGED="$( { git diff --name-only -- Art docs/art docs/legal; git ls-files --others --exclude-standard -- Art docs/art docs/legal; } 2>/dev/null || true)"
    echo
    if [ -n "$CHANGED" ]; then
        echo "Files stored in Git that differ from the last commit (under Art/, docs/art/, docs/legal/):"
        echo "$CHANGED" | sed 's/^/  /'
    else
        echo "No file stored in Git changed under Art/, docs/art/ or docs/legal/: the rebuild gave what was committed."
    fi
fi
echo
echo "Next: tools/build_art.sh --check runs the consistency checks. Importing into Unreal Engine is"
echo "a separate step: tools/unreal/import_art.py is written for it but has not been run yet."
