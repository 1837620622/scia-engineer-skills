<#
.SYNOPSIS
  Install the skills of this repository for coding agents on Windows.
.EXAMPLE
  .\install.ps1                      # user level: ~\.claude\skills and ~\.agents\skills
  .\install.ps1 -Targets claude      # Claude Code only
  .\install.ps1 -Targets agents,gemini,cursor
  .\install.ps1 -Project C:\work\myproj
  .\install.ps1 -Uninstall
#>
[CmdletBinding()]
param(
  [string[]]$Targets = @('all'),
  [string]$Project = '',
  [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'skills'
$base = if ($Project) { (Resolve-Path $Project).Path } else { $HOME }
$isUser = -not $Project
$known = @('all', 'claude', 'agents', 'codex', 'cursor', 'gemini', 'copilot', 'opencode')
$Targets = @($Targets | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })
foreach ($t in $Targets) { if ($known -notcontains $t) { throw "unknown target '$t' (use: $($known -join ', '))" } }

$dirs = New-Object System.Collections.Generic.List[string]
foreach ($t in $Targets) {
  switch ($t) {
    'all'      { $dirs.Add((Join-Path $base '.claude\skills')); $dirs.Add((Join-Path $base '.agents\skills')) }
    'claude'   { $dirs.Add((Join-Path $base '.claude\skills')) }
    'agents'   { $dirs.Add((Join-Path $base '.agents\skills')) }
    'codex'    { $dirs.Add((Join-Path $base '.agents\skills')) }
    'cursor'   { $dirs.Add((Join-Path $base '.cursor\skills')) }
    'gemini'   { $dirs.Add((Join-Path $base '.gemini\skills')) }
    'copilot'  { if ($isUser) { $dirs.Add((Join-Path $HOME '.copilot\skills')) } else { $dirs.Add((Join-Path $base '.github\skills')) } }
    'opencode' { if ($isUser) { $dirs.Add((Join-Path $HOME '.config\opencode\skills')) } else { $dirs.Add((Join-Path $base '.opencode\skills')) } }
  }
}

foreach ($d in ($dirs | Select-Object -Unique)) {
  foreach ($skill in Get-ChildItem -Path $src -Directory) {
    if (-not (Test-Path (Join-Path $skill.FullName 'SKILL.md'))) { continue }
    $dest = Join-Path $d $skill.Name
    if (Test-Path $dest) {
      Remove-Item -Recurse -Force $dest
      if ($Uninstall) { Write-Host "removed $dest" }
    }
    if ($Uninstall) { continue }
    New-Item -ItemType Directory -Force -Path $d | Out-Null
    Copy-Item -Recurse -Path $skill.FullName -Destination $dest
    Write-Host "installed $($skill.Name) -> $dest"
  }
}

if (-not $Uninstall) {
  $py = Get-Command python -ErrorAction SilentlyContinue
  if ($py) {
    # Windows PowerShell 5.1 turns native stderr into an error under 'Stop'; check quietly instead.
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $null = & python -c "import openpyxl, yaml" 2>&1
    $ok = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $prev
    if (-not $ok) { Write-Host "Python packages missing. Run: python -m pip install -r `"$(Join-Path $PSScriptRoot 'requirements.txt')`"" }
  } else {
    Write-Host 'Python not found. Install Python 3.9+ from python.org, then: python -m pip install -r requirements.txt'
  }
  Write-Host 'Done. Restart your agent so it picks up the new skills.'
}
$global:LASTEXITCODE = 0
exit 0
