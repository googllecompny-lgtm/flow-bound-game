# Environment for running the engine's build tool from the scratch area.
export UE_BUILD_SCRATCH=/tmp/claude-0/s/998268310437/scratchpad/ue-build
export XDG_CONFIG_HOME=/tmp/claude-0/s/998268310437/scratchpad/ue-build/home/.config
export XDG_DATA_HOME=/tmp/claude-0/s/998268310437/scratchpad/ue-build/home/.local/share
export DOTNET_CLI_HOME=/tmp/claude-0/s/998268310437/scratchpad/ue-build/dotnet-home
export NUGET_PACKAGES=/tmp/claude-0/s/998268310437/scratchpad/ue-build/nuget-packages
export DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1
export DOTNET_ROLL_FORWARD=Major
export UE_USE_SYSTEM_DOTNET=1
# The engine's own variable for a toolchain that is not the bundled one.
export LINUX_ROOT=/usr/lib/llvm-20
