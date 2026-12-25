#!/usr/bin/env bash
# One-time set-up for the compile-check harness. Safe to run again: every step
# first looks at what is already there and only does the missing part.
#
#   tools/compile-check/setup.sh            set up, or finish an interrupted set-up
#   tools/compile-check/setup.sh --rebuild  also rebuild the engine's build tool
#
# Needs: Ubuntu 24.04 (or another system with these apt packages), root or sudo
# for the package step, and network access to archive.ubuntu.com, github.com and
# api.nuget.org. It does not need, and never contacts, cdn.unrealengine.com.
#
# Scratch location: $UE_CHECK_SCRATCH (see lib/env.sh for the default).
# The engine source is under the Unreal Engine EULA. It stays in the scratch area.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/env.sh
. "$HERE/lib/env.sh"

REBUILD=0
for arg in "$@"; do
	case "$arg" in
		--rebuild) REBUILD=1 ;;
		-h|--help) sed -n '2,14p' "$0"; exit 0 ;;
		*) echo "unknown option: $arg" >&2; exit 2 ;;
	esac
done

say() { printf '[setup] %s\n' "$*"; }
die() { printf '[setup] ERROR: %s\n' "$*" >&2; exit 1; }

START=$(date +%s)
mkdir -p "$UE_CHECK_SCRATCH/logs" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$DOTNET_CLI_HOME"
say "scratch area: $UE_CHECK_SCRATCH"

# ---------------------------------------------------------------- 1. packages
have_sdk10() { command -v dotnet >/dev/null 2>&1 && dotnet --list-sdks 2>/dev/null | grep -q '^10\.'; }
need=()
[ -x "$UE_CHECK_LLVM/bin/clang++" ]              || need+=(clang-20)
[ -x "$UE_CHECK_LLVM/bin/llvm-ar" ]              || need+=(llvm-20)
[ -f "$UE_CHECK_LLVM/include/c++/v1/vector" ]    || need+=(libc++-20-dev libc++abi-20-dev)
have_sdk10                                       || need+=(dotnet-sdk-10.0)
command -v rsync   >/dev/null 2>&1               || need+=(rsync)
command -v git     >/dev/null 2>&1               || need+=(git)
command -v python3 >/dev/null 2>&1               || need+=(python3)

if [ "${#need[@]}" -gt 0 ]; then
	say "installing packages: ${need[*]}"
	SUDO=""
	if [ "$(id -u)" != 0 ]; then
		command -v sudo >/dev/null 2>&1 || die "need root or sudo to install: ${need[*]}"
		SUDO="sudo"
	fi
	$SUDO apt-get update >"$UE_CHECK_SCRATCH/logs/apt-update.log" 2>&1 \
		|| die "apt-get update failed, see $UE_CHECK_SCRATCH/logs/apt-update.log"
	DEBIAN_FRONTEND=noninteractive $SUDO nice -n 10 apt-get install -y --no-install-recommends "${need[@]}" \
		>"$UE_CHECK_SCRATCH/logs/apt-install.log" 2>&1 \
		|| die "apt-get install failed, see $UE_CHECK_SCRATCH/logs/apt-install.log"
else
	say "packages: already installed"
fi

CLANG_VERSION="$("$UE_CHECK_LLVM/bin/clang++" --version | head -1)"
case "$CLANG_VERSION" in
	*"version 20."*) ;;
	*) die "the engine's Linux toolchain accepts only clang 20.x; found: $CLANG_VERSION" ;;
esac
have_sdk10 || die "no .NET 10 SDK found after the package step"
say "compiler: $CLANG_VERSION"
say ".NET SDK: $(dotnet --version)"

# ------------------------------------------------------------ 2. engine source
if [ ! -d "$UE_CHECK_ENGINE/.git" ]; then
	say "cloning $UE_CHECK_ENGINE_TAG (commit history and file contents are fetched only as needed)"
	rm -rf "$UE_CHECK_ENGINE.partial"
	nice -n 10 git clone --quiet --filter=blob:none --depth 1 --branch "$UE_CHECK_ENGINE_TAG" \
		--no-checkout "$UE_CHECK_ENGINE_URL" "$UE_CHECK_ENGINE.partial" \
		|| die "git clone failed"
	mv "$UE_CHECK_ENGINE.partial" "$UE_CHECK_ENGINE"
else
	say "engine clone: already there"
fi

cd "$UE_CHECK_ENGINE"
[ -f .git/index.lock ] && die "$UE_CHECK_ENGINE/.git/index.lock exists. If no git command is running there, delete it and run setup again."
git config core.sparseCheckout true
git config core.sparseCheckoutCone false

# Sparse patterns: the list in lib/engine-sparse.txt, plus anything check.sh added earlier.
SPARSE=.git/info/sparse-checkout
mkdir -p .git/info
touch "$SPARSE"
cp "$SPARSE" "$SPARSE.old"
{
	grep -v -e '^[[:space:]]*#' -e '^[[:space:]]*$' "$HERE/lib/engine-sparse.txt"
	# keep earlier additions that are not in the base list
	grep -v -x -F -f <(grep -v -e '^[[:space:]]*#' -e '^[[:space:]]*$' "$HERE/lib/engine-sparse.txt") "$SPARSE.old" || true
} > "$SPARSE.new"
mv "$SPARSE.new" "$SPARSE"

WANT="$(git rev-parse "$UE_CHECK_ENGINE_TAG^{commit}" 2>/dev/null)" \
	|| die "tag $UE_CHECK_ENGINE_TAG is not in the clone at $UE_CHECK_ENGINE"
if [ ! -f Engine/Build/Build.version ] || ! cmp -s "$SPARSE" "$SPARSE.old" \
	|| [ "$(git rev-parse HEAD)" != "$WANT" ] || [ ! -f "$UE_CHECK_SCRATCH/engine-checkout.done" ]; then
	say "checking out the needed folders (about 1.9 GB; a few minutes on a first run)"
	rm -f "$UE_CHECK_SCRATCH/engine-checkout.done"
	nice -n 10 git -c advice.detachedHead=false checkout --quiet "$UE_CHECK_ENGINE_TAG" \
		>"$UE_CHECK_SCRATCH/logs/git-checkout.log" 2>&1 \
		|| die "git checkout failed, see $UE_CHECK_SCRATCH/logs/git-checkout.log"
	nice -n 10 git sparse-checkout reapply >>"$UE_CHECK_SCRATCH/logs/git-checkout.log" 2>&1 \
		|| die "git sparse-checkout failed, see $UE_CHECK_SCRATCH/logs/git-checkout.log"
	date -u +%Y-%m-%dT%H:%M:%SZ > "$UE_CHECK_SCRATCH/engine-checkout.done"
else
	say "engine checkout: up to date"
fi
rm -f "$SPARSE.old"
[ "$(git rev-parse HEAD)" = "$WANT" ] || die "engine checkout is not at $UE_CHECK_ENGINE_TAG"
[ -f Engine/Source/Programs/UnrealBuildTool/UnrealBuildTool.csproj ] || die "the build tool's source is missing from the checkout"
ENGINE_COMMIT="$(git rev-parse --short=12 HEAD)"
say "engine: $UE_CHECK_ENGINE_TAG ($ENGINE_COMMIT), $(grep -o '"MajorVersion": *[0-9]*\|"MinorVersion": *[0-9]*\|"PatchVersion": *[0-9]*' Engine/Build/Build.version | grep -o '[0-9]*$' | paste -sd.)"

# ------------------------------------------------- 3. stand-in files (overlay)
# Seven MSBuild files and two .proto files that the build tool's C# projects
# need are not in git. The harness supplies its own; each says so in its header.
copied=0
while IFS= read -r -d '' src; do
	rel="${src#"$HERE/engine-overlay/"}"
	dst="$UE_CHECK_ENGINE/$rel"
	if [ -f "$dst" ] && ! grep -q "STAND-IN FILE" "$dst"; then
		say "keeping existing $rel (it is not one of the harness's stand-ins)"
		continue
	fi
	if ! cmp -s "$src" "$dst" 2>/dev/null; then
		mkdir -p "$(dirname "$dst")"
		cp "$src" "$dst"
		copied=$((copied + 1))
	fi
done < <(find "$HERE/engine-overlay" -type f -print0)
say "stand-in files: $copied written or updated"

# ------------------------------------------------------------ 4. build tool
STAMP="$UE_CHECK_SCRATCH/ubt.stamp"
WANT_STAMP="$ENGINE_COMMIT $(dotnet --version) $(cd "$HERE/engine-overlay" && find . -type f -print0 | sort -z | xargs -0 sha1sum | sha1sum | cut -c1-16)"
if [ "$REBUILD" = 1 ] || [ ! -f "$UE_CHECK_UBT" ] || [ "$(cat "$STAMP" 2>/dev/null)" != "$WANT_STAMP" ]; then
	say "building UnrealBuildTool with the system .NET SDK (NuGet packages come from api.nuget.org)"
	rm -f "$STAMP"
	cd "$UE_CHECK_ENGINE/Engine/Source"
	nice -n 10 dotnet build Programs/UnrealBuildTool/UnrealBuildTool.csproj -c Development -v quiet "-m:$UE_CHECK_JOBS" \
		>"$UE_CHECK_SCRATCH/logs/ubt-build.log" 2>&1 \
		|| die "building UnrealBuildTool failed, see $UE_CHECK_SCRATCH/logs/ubt-build.log"
	rm -rf ../Binaries/DotNET/UnrealBuildTool
	mkdir -p ../Binaries/DotNET/UnrealBuildTool
	nice -n 10 dotnet publish Programs/UnrealBuildTool/UnrealBuildTool.csproj -c Development --no-build \
		--output ../Binaries/DotNET/UnrealBuildTool -v quiet >"$UE_CHECK_SCRATCH/logs/ubt-publish.log" 2>&1 \
		|| die "publishing UnrealBuildTool failed, see $UE_CHECK_SCRATCH/logs/ubt-publish.log"
	echo "$WANT_STAMP" > "$STAMP"
else
	say "build tool: already built"
fi

# ------------------------------------------------------------ 5. smoke test
cd "$UE_CHECK_ENGINE"
if ! dotnet "$UE_CHECK_UBT" -Mode=ValidatePlatforms -Platforms=Linux -NoLog 2>&1 | grep -q 'PlatformValidate: Linux VALID'; then
	die "the build tool does not accept the Linux platform with LINUX_ROOT=$LINUX_ROOT"
fi
say "smoke test: the build tool starts and accepts Linux with the compiler at $UE_CHECK_LLVM"

END=$(date +%s)
say "disk used: $(du -sh "$UE_CHECK_SCRATCH" 2>/dev/null | cut -f1) in $UE_CHECK_SCRATCH"
say "done in $((END - START)) s. Next: tools/compile-check/check.sh"
