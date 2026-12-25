<#
Builds the learning spike with a real Unreal Engine on Windows, runs its automation tests, and
plays a short match with no window. This is the check tools/compile-check cannot do: it links
the code with Microsoft's compiler and runs it.

  powershell -ExecutionPolicy Bypass -File tools\unreal\unreal.ps1 build
  powershell -ExecutionPolicy Bypass -File tools\unreal\unreal.ps1 test
  powershell -ExecutionPolicy Bypass -File tools\unreal\unreal.ps1 play -Seconds 40 -Options "?Opponent=Bot"

  build   compile and link the editor target (needs Visual Studio with the C++ game workload)
  test    run every automation test whose name starts with -Filter (default: ArenaSpike)
  play    start the game with no window for -Seconds, then close it and show the spike's own log lines

The engine is looked for in this order: -Engine, the variable UE_ROOT, the Epic launcher's record,
then a folder UE_5.x in "Program Files\Epic Games" or in "Epic Games" of the user's own folder.
Everything written goes to ignored folders of the project (Binaries, Intermediate, Saved).
Exit code 0 means the step passed.
#>
param(
	[Parameter(Position = 0)][ValidateSet('build', 'test', 'play')][string]$Action = 'build',
	[string]$Engine = $env:UE_ROOT,
	[string]$Project,
	[string]$Filter = 'ArenaSpike',
	[string]$Options = '',
	[int]$Seconds = 40,
	# Compiler processes at the same time. Each needs 1 to 2 GB of memory.
	[int]$Jobs = 3
)

$ErrorActionPreference = 'Stop'
if (-not $Project) { $Project = Join-Path $PSScriptRoot '..\..\Spike\ArenaSpike\ArenaSpike.uproject' }
$Project = (Resolve-Path $Project).Path
$ProjectDir = Split-Path $Project
$Name = [IO.Path]::GetFileNameWithoutExtension($Project)
$LogDir = Join-Path $ProjectDir 'Saved\ToolLogs'
New-Item -ItemType Directory -Force $LogDir | Out-Null

if (-not $Engine) {
	$record = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
	if (Test-Path $record) {
		$Engine = (Get-Content $record -Raw | ConvertFrom-Json).InstallationList |
			Where-Object { $_.AppName -match '^UE_5\.' } | Sort-Object { [version]($_.AppName -replace '^UE_', '') } -Descending |
			Select-Object -First 1 -ExpandProperty InstallLocation
	}
}
if (-not $Engine) {
	$Engine = Get-ChildItem "$env:ProgramFiles\Epic Games", "$env:USERPROFILE\Epic Games" -Directory -Filter 'UE_5.*' -ErrorAction SilentlyContinue |
		Sort-Object { [version]($_.Name -replace '^UE_', '') } -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $Engine -or -not (Test-Path (Join-Path $Engine 'Engine\Build\Build.version'))) {
	Write-Output 'No Unreal Engine found. Give its folder with -Engine, or set UE_ROOT.'
	exit 2
}
$v = Get-Content (Join-Path $Engine 'Engine\Build\Build.version') -Raw | ConvertFrom-Json
Write-Output "Engine $($v.MajorVersion).$($v.MinorVersion).$($v.PatchVersion) at $Engine"
$EditorCmd = Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'

# Starts a program, waits at most $Limit seconds, and stops that one program if it is still running.
function Invoke-Limited([string]$File, [string]$Arguments, [int]$Limit) {
	$p = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru -WindowStyle Hidden
	$null = $p.Handle # keeps the exit code readable after the program has ended
	if ($p.WaitForExit($Limit * 1000)) { return $p.ExitCode }
	Stop-Process -Id $p.Id -Force -Confirm:$false
	$p.WaitForExit()
	return 'time limit'
}

$started = Get-Date
switch ($Action) {
	'build' {
		# The build tool is called directly: Build.bat fails when the path of the engine has a space in it
		# and it is started from another shell.
		$dotnet = Get-ChildItem (Join-Path $Engine 'Engine\Binaries\ThirdParty\DotNet') -Recurse -Filter dotnet.exe |
			Where-Object FullName -match 'win-x64' | Select-Object -First 1 -ExpandProperty FullName
		if (-not $dotnet) { $dotnet = 'dotnet' }
		$log = Join-Path $LogDir 'build.log'
		$ErrorActionPreference = 'Continue'
		& $dotnet (Join-Path $Engine 'Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll') "${Name}Editor" Win64 Development "-Project=$Project" -WaitMutex -NoHotReload "-MaxParallelActions=$Jobs" "-Log=$(Join-Path $LogDir 'ubt.txt')" > $log
		$code = $LASTEXITCODE
		Get-Content $log | Where-Object { $_ -match '(error|warning) [A-Z]+\d+|: error|: warning|(^|\s)(Error|Warning):|^Result:|^Total execution' } | Select-Object -Unique
		Write-Output "build: exit code $code, $([int]((Get-Date) - $started).TotalSeconds) s, whole output in $log"
		exit $code
	}
	'test' {
		$log = Join-Path $LogDir 'test.log'
		$code = Invoke-Limited $EditorCmd "`"$Project`" -ExecCmds=`"Automation RunTests $Filter; Quit`" -unattended -nullrhi -nosound -nosplash -nopause -stdout -abslog=`"$log`"" 900
		$results = Get-Content $log | Where-Object { $_ -match 'Test Completed\. Result=' }
		$results | ForEach-Object { if ($_ -match 'Result=\{?(\w+)\}? Name=\{?([^}]*)\}? Path=\{?([^}]*)\}?') { "  $($Matches[1])  $($Matches[3])" } else { $_ } }
		$bad = @($results | Where-Object { $_ -notmatch 'Result=\{?Success' }).Count
		if ($bad -gt 0) { Get-Content $log | Where-Object { $_ -match 'LogAutomationController: Error' } | Select-Object -First 60 }
		Write-Output "test: $(@($results).Count) tests, $bad not passed, editor exit code $code, $([int]((Get-Date) - $started).TotalSeconds) s, whole log in $log"
		if (@($results).Count -eq 0 -or $bad -gt 0) { exit 1 }
		exit 0
	}
	'play' {
		$log = Join-Path $LogDir 'play.log'
		$code = Invoke-Limited $EditorCmd "`"$Project`" `"/Engine/Maps/Templates/Template_Default$Options`" -game -unattended -nullrhi -nosound -nosplash -nopause -stdout -abslog=`"$log`"" $Seconds
		$lines = Get-Content $log
		$lines | Where-Object { $_ -match 'LogArenaSpike|Fatal error|Ensure condition|Assertion failed|Unhandled Exception|LogAbilitySystem: (Error|Warning)|LogScript: (Error|Warning)' }
		$crashed = @($lines | Where-Object { $_ -match 'Fatal error|Assertion failed|Unhandled Exception|Ensure condition' }).Count
		Write-Output "play: ended with '$code' after $([int]((Get-Date) - $started).TotalSeconds) s, $crashed crash or ensure lines, whole log in $log"
		if ($crashed -gt 0 -or $code -ne 'time limit') { exit 1 }
		exit 0
	}
}
