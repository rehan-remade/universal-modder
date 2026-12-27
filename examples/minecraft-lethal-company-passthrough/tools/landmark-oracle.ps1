<#
  Landmark oracle for Lethal Craft (see docs/CONTRACT.md, "Units and axes").

  Reads the live Lethal Company camera pose from the host plugin's dev log, computes the point 5 m ahead
  through the LC -> Minecraft conversion, places a gold block there in the guest world and takes a host
  screenshot. If the conversion is right the block shows up in the middle of the Minecraft frame that the
  host composites.

  Needs: the host plugin deployed with dev.enabled and running (dev bridge), the Minecraft guest running.
  Usage:
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\landmark-oracle.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\landmark-oracle.ps1 -RelX 420 -RelY -160 -Capture
#>
param(
  [string]$GameDir = 'D:\Steam\steamapps\common\Lethal Company',
  [string]$Proc = 'Lethal Company',
  [double]$Distance = 5.0,
  [int]$RelX = 0,
  [int]$RelY = 0,
  [switch]$Capture
)
$ErrorActionPreference = 'Stop'
$plug = Join-Path $GameDir 'BepInEx\plugins\LethalCraft'
$cmd = Join-Path $plug 'dev_commands.txt'
$log = Join-Path $plug 'dev_log.txt'
$um = Join-Path $env:USERPROFILE '.local\bin\um.exe'

if (-not (Test-Path $cmd)) { throw "dev command file not found: $cmd (is the host plugin deployed with dev.enabled?)" }

function Wait-Log([string]$pattern, [int]$timeoutMs = 5000) {
  $sw = [Diagnostics.Stopwatch]::StartNew()
  while ($sw.ElapsedMilliseconds -lt $timeoutMs) {
    Start-Sleep -Milliseconds 150
    $hit = Get-Content $log -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match $pattern } | Select-Object -Last 1
    if ($hit) { return $hit }
  }
  return $null
}

if ($RelX -ne 0 -or $RelY -ne 0) {
  if (-not (Test-Path $um)) { throw "um not found at $um" }
  & $um win drive --proc $Proc 'focus' 'sleep 250' "rel $RelX 0" 'sleep 400' "rel 0 $RelY" 'sleep 600' | Out-Null
  Start-Sleep -Milliseconds 300
}

# Ask the host for a fresh dump, then read the newest pose line.
Add-Content -Path $cmd -Value 'dump' -Encoding ASCII
Start-Sleep -Milliseconds 900
$dl = Get-Content $log -Encoding UTF8
$idx = -1
for ($i = $dl.Count - 1; $i -ge 0; $i--) {
  if ($dl[$i] -match '\] host: cam') { $idx = $i; break }
}
if ($idx -lt 0) { throw "no 'host: cam' line in $log" }
$hostLine = $dl[$idx]
if ($hostLine -notmatch 'raw pos \(([-\d.]+),([-\d.]+),([-\d.]+)\) euler \(([-\d.]+),([-\d.]+),([-\d.]+)\).*fwd \(([-\d.]+),([-\d.]+),([-\d.]+)\)') {
  throw "could not parse host pose: $hostLine"
}
$px = [double]$Matches[1]; $py = [double]$Matches[2]; $pz = [double]$Matches[3]
$fx = [double]$Matches[7]; $fy = [double]$Matches[8]; $fz = [double]$Matches[9]

# Contract: MC = (LC.x, LC.y, -LC.z); 1 m = 1 block, so the point 5 m ahead in LC maps the same way.
$tx = $px + $fx * $Distance; $ty = $py + $fy * $Distance; $tz = $pz + $fz * $Distance
$bx = [int][Math]::Floor($tx); $by = [int][Math]::Floor($ty); $bz = [int][Math]::Floor(-$tz)

$name = 'oracle-' + (Get-Date -Format 'HHmmss')
Write-Output ("LC pose  pos ({0:0.000}, {1:0.000}, {2:0.000}) fwd ({3:0.000}, {4:0.000}, {5:0.000})" -f $px, $py, $pz, $fx, $fy, $fz)
Write-Output ("target   LC ({0:0.00}, {1:0.00}, {2:0.00}) -> MC block ({3}, {4}, {5})" -f $tx, $ty, $tz, $bx, $by, $bz)
Add-Content -Path $cmd -Value @("cmd setblock $bx $by $bz minecraft:gold_block", 'wait 1', "shot $name") -Encoding ASCII
$null = Wait-Log ("> shot $name") 6000
Start-Sleep -Milliseconds 400
$shot = Join-Path $plug "shots\$name.png"
Write-Output ("host shot: {0}" -f $shot)
if ($Capture) {
  $out = Join-Path (Get-Location) "$name-screen.png"
  & $um win shot --exe 'Lethal Company.exe' $out | Out-Null
  Write-Output ("screen shot: {0}" -f $out)
}
