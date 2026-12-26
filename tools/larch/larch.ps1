<#
Everything for the game Larch on a Windows PC, one word per job.

  powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 all      first time: does the next five in order
  powershell -ExecutionPolicy Bypass -File tools\larch\larch.ps1 play     start the game

  art      make the models, textures, animations and sounds with Blender's Python module
           (needs Python 3.13; the first time it sets up its own folder %LOCALAPPDATA%\LarchTools,
           unless the project has a folder .venv\larch with that Python)
  build    compile the game (needs Visual Studio with the workload "Game development with C++")
  import   bring the art into the project and check every file
  test     run the game's automatic tests
  smoke    play a match for -Seconds with no window and report every error line. An autopilot presses
           the player's keys, so both fighters fight
  all      art, build, import, test, smoke
  play     start the game in a window; add -Width 3840 -Height 2160 for 4K, -Fullscreen for full screen
  shots    play a match without a person and save -Count pictures at -Width x -Height (default 3840 x 2160);
           with -Options "?Menu=1" pictures of the main menu
  net      a duel over the network on this one PC: a host and a second player, both played by autopilots, no windows,
           for -Seconds, with -Lag milliseconds of added delay each way on the second player's side
  package  make a version that runs without Unreal, in Game\Larch\Saved\Package

The engine is looked for in this order: -Engine, the variable UE_ROOT, the Epic launcher's record,
then a folder UE_5.x in "Program Files\Epic Games" or in "Epic Games" of the user's own folder.
The game was written against Unreal Engine 5.9. Exit code 0 means the job passed.
#>
param(
	[Parameter(Position = 0)][ValidateSet('all', 'art', 'build', 'import', 'test', 'smoke', 'play', 'shots', 'net', 'package')][string]$Action = 'play',
	[string]$Engine = $env:UE_ROOT,
	# Start straight into a match, for example -Options "?Play=1?Opponent=Bot?BotLevel=Hard". Without it: the main menu.
	[string]$Options = '',
	[int]$Seconds = 60,
	# For "net": added delay each way, in milliseconds.
	[int]$Lag = 0,
	# For "shots": how many pictures, and the seconds between two of them.
	[int]$Count = 8,
	[double]$Every = 1.5,
	# For "shots": more words for the game's command line, for example -Extra "-LarchProfile".
	[string]$Extra = '',
	[int]$Width = 0,
	[int]$Height = 0,
	[switch]$Fullscreen,
	# For "shots": show the window. Without it the pictures are made without one, so that the mouse stays free.
	[switch]$Window,
	# Import files again that have not changed.
	[switch]$Force,
	# Compiler processes at the same time. Each needs 1 to 2 GB of memory.
	[int]$Jobs = 3,
	# The Python that has Blender's module "bpy". Without it the script sets one up.
	[string]$Python
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Project = Join-Path $Root 'Game\Larch\Larch.uproject'
$LogDir = Join-Path $Root 'Game\Larch\Saved\ToolLogs'
New-Item -ItemType Directory -Force $LogDir | Out-Null
$Map = '/Engine/Maps/Entry'
$started = Get-Date

function Get-Seconds { [int]((Get-Date) - $started).TotalSeconds }

function Find-Engine {
	$found = $script:Engine
	if (-not $found) {
		$record = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
		if (Test-Path $record) {
			$found = (Get-Content $record -Raw | ConvertFrom-Json).InstallationList |
				Where-Object { $_.AppName -match '^UE_5\.\d+$' } | Sort-Object { [version]($_.AppName -replace '^UE_', '') } -Descending |
				Select-Object -First 1 -ExpandProperty InstallLocation
		}
	}
	if (-not $found) {
		$found = Get-ChildItem "$env:ProgramFiles\Epic Games", "$env:USERPROFILE\Epic Games" -Directory -Filter 'UE_5.*' -ErrorAction SilentlyContinue |
			Where-Object { $_.Name -match '^UE_5\.\d+$' } | Sort-Object { [version]($_.Name -replace '^UE_', '') } -Descending | Select-Object -First 1 -ExpandProperty FullName
	}
	if (-not $found -or -not (Test-Path (Join-Path $found 'Engine\Build\Build.version'))) {
		Write-Host 'No Unreal Engine found. Install 5.9 with the Epic Games Launcher, or give its folder with -Engine.'
		exit 2
	}
	$v = Get-Content (Join-Path $found 'Engine\Build\Build.version') -Raw | ConvertFrom-Json
	Write-Host "Engine $($v.MajorVersion).$($v.MinorVersion).$($v.PatchVersion) at $found"
	if ("$($v.MajorVersion).$($v.MinorVersion)" -ne '5.9') { Write-Host '  The game was written against 5.9. Another version may need small changes.' }
	$script:Engine = $found
}

# Starts a program, waits at most $Limit seconds, and stops that one program if it is still running.
function Invoke-Limited([string]$File, [string]$Arguments, [int]$Limit) {
	$p = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru -WindowStyle Hidden
	$null = $p.Handle # keeps the exit code readable after the program has ended
	if ($p.WaitForExit($Limit * 1000)) { return $p.ExitCode }
	Stop-Process -Id $p.Id -Force -Confirm:$false
	$p.WaitForExit()
	return 'time limit'
}

function Get-ArtPython {
	if ($script:Python) { return $script:Python }
	# A folder of the project wins: .venv\larch, which Git ignores.
	$exe = Join-Path $Root '.venv\larch\Scripts\python.exe'
	if (Test-Path $exe) { return $exe }
	$home2 = Join-Path $env:LOCALAPPDATA 'LarchTools'
	$exe = Join-Path $home2 'Scripts\python.exe'
	if (-not (Test-Path $exe)) {
		Write-Host "art: setting up Python for Blender in $home2 (once, about 400 MB)"
		& py -3.13 -m venv $home2
		if ($LASTEXITCODE -ne 0) { Write-Host 'art: Python 3.13 is needed. Install it from python.org and start this again.'; exit 2 }
		& $exe -m pip install --quiet bpy==5.2.6 numpy Pillow
		if ($LASTEXITCODE -ne 0) { Write-Host 'art: Blender''s Python module could not be installed.'; exit 2 }
	}
	return $exe
}

function Invoke-Art {
	$python = Get-ArtPython
	& $python (Join-Path $Root 'tools\larch\build_art.py') | Out-Host
	return ($LASTEXITCODE -eq 0)
}

function Invoke-Build {
	Find-Engine
	# The build tool is called directly: Build.bat fails when the path of the engine has a space in it
	# and it is started from another shell.
	$dotnet = Get-ChildItem (Join-Path $Engine 'Engine\Binaries\ThirdParty\DotNet') -Recurse -Filter dotnet.exe |
		Where-Object FullName -match 'win-x64' | Select-Object -First 1 -ExpandProperty FullName
	if (-not $dotnet) { $dotnet = 'dotnet' }
	$log = Join-Path $LogDir 'build.log'
	$ErrorActionPreference = 'Continue'
	& $dotnet (Join-Path $Engine 'Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll') LarchEditor Win64 Development "-Project=$Project" -WaitMutex -NoHotReload "-MaxParallelActions=$Jobs" "-Log=$(Join-Path $LogDir 'ubt.txt')" > $log
	$code = $LASTEXITCODE
	Get-Content $log | Where-Object { $_ -match '(error|warning) [A-Z]+\d+|: error|: warning|(^|\s)(Error|Warning):|^Result:|^Total execution' } | Select-Object -Unique | Out-Host
	Write-Host "build: exit code $code, $(Get-Seconds) s, whole output in $log"
	return ($code -eq 0)
}

function Invoke-Import {
	Find-Engine
	$python = if ($Python) { $Python } else {
		@((Join-Path $Root '.venv\larch\Scripts\python.exe'), "$env:LOCALAPPDATA\LarchTools\Scripts\python.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
	}
	if (-not $python) { $python = 'python' }
	$arguments = @((Join-Path $Root 'tools\larch\import_larch.py'), '--engine', $Engine)
	if ($Force) { $arguments += '--force' }
	& $python @arguments | Out-Host
	return ($LASTEXITCODE -eq 0)
}

function Invoke-Test {
	Find-Engine
	$log = Join-Path $LogDir 'test.log'
	$code = Invoke-Limited (Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') "`"$Project`" -ExecCmds=`"Automation RunTests Larch; Quit`" -unattended -nullrhi -nosound -nosplash -nopause -stdout -abslog=`"$log`"" 900
	$lines = @(Get-Content $log | Where-Object { $_ -match 'Test Completed\. Result=' })
	$lines | ForEach-Object { if ($_ -match 'Result=\{?(\w+)\}? Name=\{?([^}]*)\}? Path=\{?([^}]*)\}?') { "  $($Matches[1])  $($Matches[3])" } else { $_ } } | Out-Host
	$bad = @($lines | Where-Object { $_ -notmatch 'Result=\{?Success' }).Count
	if ($bad -gt 0) { Get-Content $log | Where-Object { $_ -match 'LogAutomationController: Error' } | Select-Object -First 60 | Out-Host }
	Write-Host "test: $($lines.Count) tests, $bad not passed, editor exit code $code, $(Get-Seconds) s, whole log in $log"
	return ($lines.Count -gt 0 -and $bad -eq 0)
}

function Show-Trouble([string]$Log) {
	$lines = @(Get-Content $Log)
	$lines | Where-Object { $_ -match 'LogLarch|Fatal error|Ensure condition|Assertion failed|Unhandled Exception|LogAbilitySystem: (Error|Warning)|LogScript: (Error|Warning)' } | Select-Object -Last 60 | Out-Host
	return @($lines | Where-Object { $_ -match 'Fatal error|Assertion failed|Unhandled Exception|Ensure condition' }).Count
}

function Invoke-Smoke {
	Find-Engine
	$log = Join-Path $LogDir 'smoke.log'
	$match = if ($Options) { $Options } else { '?Play=1?Opponent=Bot?BotLevel=Hard' }
	$code = Invoke-Limited (Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') "`"$Project`" `"$Map$match`" -game -unattended -nullrhi -nosound -nosplash -nopause -stdout -LarchPilot -abslog=`"$log`"" $Seconds
	$bad = Show-Trouble $log
	Write-Host "smoke: ended with '$code' after $(Get-Seconds) s, $bad crash or ensure lines, whole log in $log"
	return ($bad -eq 0 -and $code -eq 'time limit')
}

function Invoke-Net {
	Find-Engine
	$exe = Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
	$common = '-game -unattended -nullrhi -nosound -nosplash -nopause -LarchPilot'
	$hostLog = Join-Path $LogDir 'net-host.log'
	$guestLog = Join-Path $LogDir 'net-guest.log'
	Remove-Item $hostLog, $guestLog -ErrorAction SilentlyContinue
	$first = Start-Process $exe -ArgumentList "`"$Project`" `"$Map`?Play=1?listen?Opponent=None`" $common -port=7787 -abslog=`"$hostLog`"" -PassThru -WindowStyle Hidden
	for ($wait = 0; $wait -lt 180 -and -not (Select-String -Path $hostLog -Pattern 'listening on port' -Quiet -ErrorAction SilentlyContinue); $wait += 2) { Start-Sleep 2 }
	$delay = if ($Lag -gt 0) { "-PktLag=$Lag" } else { '' }
	$second = Start-Process $exe -ArgumentList "`"$Project`" 127.0.0.1:7787 $common $delay -ExecCmds=`"p.NetShowCorrections 1`" -abslog=`"$guestLog`"" -PassThru -WindowStyle Hidden
	for ($wait = 0; $wait -lt 180 -and -not (Select-String -Path $hostLog -Pattern 'LogLarch: Round 1' -Quiet); $wait += 2) { Start-Sleep 2 }
	$met = Select-String -Path $hostLog -Pattern 'LogLarch: Round 1' -Quiet
	if ($met) { Start-Sleep $Seconds }
	foreach ($one in $second, $first) { if (-not $one.HasExited) { Stop-Process -Id $one.Id -Force -Confirm:$false; $one.WaitForExit() } else { Write-Host "net: one program had ended by itself with code $($one.ExitCode)"; $met = $false } }
	$bad = (Show-Trouble $hostLog) + (Show-Trouble $guestLog)
	$corrections = @(Select-String -Path $guestLog -Pattern 'LogNetPlayerMovement.*(Error|Correct)').Count
	Write-Host "net: $(if ($met) { 'both fought' } else { 'NO DUEL' }), delay $Lag ms each way, $corrections position corrections on the second player's side, $bad crash or ensure lines, $(Get-Seconds) s. Logs: $hostLog, $guestLog"
	return ($met -and $bad -eq 0)
}

function Get-Window([int]$DefaultWidth, [int]$DefaultHeight) {
	$w = if ($Width -gt 0) { $Width } else { $DefaultWidth }
	$h = if ($Height -gt 0) { $Height } else { $DefaultHeight }
	if ($w -le 0 -or $h -le 0) { return '' } # as the player set it in the menu
	$mode = if ($Fullscreen) { '-fullscreen' } else { '-windowed' }
	return "-ResX=$w -ResY=$h $mode -ForceRes"
}

switch ($Action) {
	'art' { $ok = Invoke-Art }
	'build' { $ok = Invoke-Build }
	'import' { $ok = Invoke-Import }
	'test' { $ok = Invoke-Test }
	'smoke' { $ok = Invoke-Smoke }
	'net' { $ok = Invoke-Net }
	'all' {
		$ok = $true
		foreach ($job in 'Art', 'Build', 'Import', 'Test', 'Smoke') {
			Write-Host "`n=== $job ==="
			$started = Get-Date
			if (-not (& "Invoke-$job")) {
				$ok = $false
				# The game also runs without its art, and tests may fail one by one; without a build nothing works.
				if ($job -in 'Art', 'Build') { Write-Host "all: stopped at $job"; break }
			}
		}
	}
	'play' {
		Find-Engine
		$log = Join-Path $LogDir 'play.log'
		Start-Process -FilePath (Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor.exe') -ArgumentList "`"$Project`" `"$Map$Options`" -game $(Get-Window 0 0) -abslog=`"$log`""
		Write-Host "play: starting. The first start prepares shaders and can take many minutes. Log: $log"
		$ok = $true
	}
	'shots' {
		Find-Engine
		$log = Join-Path $LogDir 'shots.log'
		$folder = Join-Path $Root 'Game\Larch\Saved\LarchShots'
		New-Item -ItemType Directory -Force $folder | Out-Null
		$before = @(Get-ChildItem $folder -Filter *.png).Count
		$match = if ($Options) { $Options } else { '?Play=1?Opponent=Bot?BotLevel=Normal' }
		$code = Invoke-Limited (Join-Path $Engine 'Engine\Binaries\Win64\UnrealEditor.exe') "`"$Project`" `"$Map$match`" -game -LarchShots -LarchShotCount=$Count -LarchShotEvery=$Every $(if ($Options -notmatch 'Menu') { '-LarchPilot' }) $(if (-not $Window) { '-RenderOffscreen' }) $(Get-Window 3840 2160) $Extra -abslog=`"$log`"" 1800
		$made = @(Get-ChildItem $folder -Filter *.png).Count - $before
		Write-Host "shots: $made pictures in $folder, exit code $code, $(Get-Seconds) s"
		$ok = $made -gt 0
	}
	'package' {
		Find-Engine
		$out = Join-Path $Root 'Game\Larch\Saved\Package'
		& (Join-Path $Engine 'Engine\Build\BatchFiles\RunUAT.bat') BuildCookRun "-project=$Project" -noP4 -utf8output -platform=Win64 -clientconfig=Shipping -build -cook "-map=$Map" -stage -pak -iostore -compressed -archive "-archivedirectory=$out" | Tee-Object (Join-Path $LogDir 'package.log') | Select-Object -Last 25
		$ok = $LASTEXITCODE -eq 0
		Write-Host "package: $(if ($ok) { "done, in $out" } else { 'failed' })"
	}
}
if ($ok) { exit 0 } else { exit 1 }
