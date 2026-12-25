# Shared settings for setup.sh, check.sh and calibrate.sh. Source this file; do not run it.
#
# Everything the harness downloads, installs or builds goes under UE_CHECK_SCRATCH.
# Nothing from the engine is ever written into the project.

: "${UE_CHECK_SCRATCH:=/tmp/claude-0/s/998268310437/scratchpad/ue-build}"
: "${UE_CHECK_ENGINE_URL:=https://github.com/UnrealEngine/UnrealEngine}"
: "${UE_CHECK_ENGINE_TAG:=5.9.0-release}"
# A real LLVM 20 install prefix (bin/clang++, bin/llvm-ar, include/c++/v1).
# On Ubuntu 24.04 the packages clang-20, llvm-20 and libc++-20-dev put it here.
: "${UE_CHECK_LLVM:=/usr/lib/llvm-20}"
# Parallel compile jobs. The machine is shared, so never more than 3.
: "${UE_CHECK_JOBS:=3}"
if [ "$UE_CHECK_JOBS" -gt 3 ] 2>/dev/null; then UE_CHECK_JOBS=3; fi

export UE_CHECK_SCRATCH UE_CHECK_ENGINE_URL UE_CHECK_ENGINE_TAG UE_CHECK_LLVM UE_CHECK_JOBS
export UE_CHECK_ENGINE="$UE_CHECK_SCRATCH/engine"
export UE_CHECK_UBT="$UE_CHECK_ENGINE/Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll"

# Keep the .NET tools' caches and the build tool's settings inside the scratch area.
export DOTNET_CLI_HOME="$UE_CHECK_SCRATCH/dotnet-home"
export NUGET_PACKAGES="$UE_CHECK_SCRATCH/nuget-packages"
export XDG_CONFIG_HOME="$UE_CHECK_SCRATCH/home/.config"
export XDG_DATA_HOME="$UE_CHECK_SCRATCH/home/.local/share"
# The .NET command-line tool reports usage to its vendor unless told not to.
export DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1
# Limits the worker threads of the .NET programs (the build tool and the header tool).
export DOTNET_PROCESSOR_COUNT="$UE_CHECK_JOBS"
# The engine's own switches: use the installed .NET SDK, and take the compiler
# from this prefix instead of the bundled toolchain.
export UE_USE_SYSTEM_DOTNET=1
export LINUX_ROOT="$UE_CHECK_LLVM"
unset LINUX_MULTIARCH_ROOT UE_SDKS_ROOT
