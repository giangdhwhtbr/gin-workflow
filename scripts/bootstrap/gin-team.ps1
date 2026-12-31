<#
.SYNOPSIS
Installs what a gin team member needs on Windows: Python, Git, bd, the host CLI, Claude Code, and the gin plugin.

.DESCRIPTION
Lists what it will install and asks first (-Yes skips the question, -DryRun installs nothing).
A tool already present at an accepted version is reported as present and left alone.
It ends with the steps only a person can do.
Run it as:  & ([scriptblock]::Create((irm https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.ps1))) -Yes
Works in Windows PowerShell 5.1 and PowerShell 7.
#>
[CmdletBinding()]
param(
    [string]$Repository,
    # PowerShell's automatic Host variable is read-only, so the parameter is GitHost; members still type -Host.
    [Alias('Host')][ValidateSet('github', 'gitlab', 'gitea', 'codecommit')][string]$GitHost,
    [switch]$Yes,
    [switch]$DryRun
)

Set-StrictMode -Version 2.0
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$MinBd = '1.3.4'
$Marketplace = 'gin-workflow-marketplace'
$MarketplaceRepo = 'giangdhwhtbr/gin-workflow'
$PluginRef = "gin@$Marketplace"
$ConfigRelative = '.agent-workflow\config.yaml'

function Test-Resolves([string]$Name) {
    return (@(Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue).Count -gt 0)
}

function Get-UserPath {
    return [string][Environment]::GetEnvironmentVariable('Path', 'User')
}

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = (@($machine, $user) | Where-Object { $_ }) -join ';'
}

# Python 3.11 or later, through py -3 then python; the Microsoft Store alias fails the version check and counts as missing.
function Test-PythonAccepted {
    $code = "import sys; print('%d.%d' % sys.version_info[:2])"
    foreach ($candidate in @(@('py', '-3'), @('python'))) {
        $exe = $candidate[0]
        if (-not (Test-Resolves $exe)) { continue }
        $callArgs = @($candidate | Select-Object -Skip 1) + @('-c', $code)
        $out = ''
        try { $out = (& $exe @callArgs 2>$null | Out-String).Trim() } catch { continue }
        if ($out -match '^(\d+)\.(\d+)$') {
            $major = [int]$Matches[1]
            $minor = [int]$Matches[2]
            if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 11)) { return $true }
        }
    }
    return $false
}

function Test-BdAccepted {
    if (-not (Test-Resolves 'bd')) { return $false }
    $out = ''
    try { $out = (& bd --version 2>$null | Out-String) } catch { return $false }
    if ($out -match '(\d+\.\d+\.\d+)') {
        return ([version]$Matches[1] -ge [version]$MinBd)
    }
    return $false
}

# Reads team.host line by line: Windows PowerShell 5.1 has no YAML module.
function Read-TeamHost([string]$ConfigPath) {
    $inTeam = $false
    foreach ($line in @(Get-Content -LiteralPath $ConfigPath -Encoding UTF8)) {
        if ($line -match '^team:\s*(#.*)?$') { $inTeam = $true; continue }
        if (-not $inTeam) { continue }
        if ($line -match '^\S' -and $line -notmatch '^#') { $inTeam = $false; continue }
        if ($line -match '^\s+host:\s*["'']?([A-Za-z0-9_-]+)["'']?\s*(#.*)?$') { return $Matches[1].ToLowerInvariant() }
    }
    return $null
}

function Test-PluginListed([string]$RepoPath, [string[]]$ClaudeArgs, [string]$Needle) {
    Push-Location -LiteralPath $RepoPath
    try {
        $out = ''
        try { $out = (& claude @ClaudeArgs 2>$null | Out-String) } catch { return $false }
        return ($out -match [regex]::Escape($Needle))
    } finally {
        Pop-Location
    }
}

function Install-WithWinget([string]$Name, [string]$Id) {
    Write-Host "installing $Name ..."
    & winget install --id $Id -e --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) {
        throw "winget could not install $Name (exit $LASTEXITCODE; it may need administrator rights). Install it by hand: winget install --id $Id -e"
    }
    Update-SessionPath
}

function Install-Bd {
    Write-Host 'installing bd ...'
    $base = "https://github.com/gastownhall/beads/releases/download/v$MinBd"
    $archive = "beads_${MinBd}_windows_amd64.zip"
    $work = Join-Path ([IO.Path]::GetTempPath()) ('gin-bd-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $work | Out-Null
    $ProgressPreference = 'SilentlyContinue'
    try {
        $zip = Join-Path $work $archive
        $sums = Join-Path $work 'checksums.txt'
        Invoke-WebRequest -UseBasicParsing -Uri "$base/$archive" -OutFile $zip -ErrorAction Stop
        Invoke-WebRequest -UseBasicParsing -Uri "$base/checksums.txt" -OutFile $sums -ErrorAction Stop
        $line = Get-Content -LiteralPath $sums | Where-Object { $_ -match ('\s' + [regex]::Escape($archive) + '$') } | Select-Object -First 1
        if (-not $line) { throw "checksums.txt of bd $MinBd has no entry for $archive" }
        $expected = ($line -split '\s+')[0]
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash
        if ($actual -ne $expected) { throw "checksum of $archive does not match checksums.txt; nothing was installed" }
        $unpacked = Join-Path $work 'unpacked'
        Expand-Archive -LiteralPath $zip -DestinationPath $unpacked -Force
        $exe = Get-ChildItem -LiteralPath $unpacked -Recurse -Filter 'bd.exe' | Select-Object -First 1
        if (-not $exe) { throw "$archive has no bd.exe" }
        $bin = Join-Path $env:LOCALAPPDATA 'gin\bin'
        New-Item -ItemType Directory -Force -Path $bin | Out-Null
        Copy-Item -LiteralPath $exe.FullName -Destination (Join-Path $bin 'bd.exe') -Force
        $parts = @((Get-UserPath) -split ';' | Where-Object { $_ })
        if ($parts -notcontains $bin) {
            [Environment]::SetEnvironmentVariable('Path', (($parts + $bin) -join ';'), 'User')
        }
        Update-SessionPath
    } finally {
        Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-Claude {
    Write-Host 'installing claude ...'
    Invoke-RestMethod -Uri 'https://claude.ai/install.ps1' -ErrorAction Stop | Invoke-Expression
    Update-SessionPath
    if (-not (Test-Resolves 'claude')) {
        throw 'claude was installed but is not on PATH yet. Open a new terminal and run this script again.'
    }
}

function Invoke-Claude([string[]]$ClaudeArgs, [string]$Manual) {
    & claude @ClaudeArgs
    if ($LASTEXITCODE -ne 0) {
        throw "claude $($ClaudeArgs -join ' ') failed (exit $LASTEXITCODE). Run it by hand: claude $Manual"
    }
}

function Invoke-Bootstrap {
    # The repository: -Repository, else the current directory when it holds the config file.
    $repo = $null
    if ($Repository) {
        if (-not (Test-Path -LiteralPath (Join-Path $Repository $ConfigRelative))) {
            throw "$Repository has no $ConfigRelative; pass the path of a team repository"
        }
        $repo = (Resolve-Path -LiteralPath $Repository).ProviderPath
    } else {
        $here = (Get-Location).ProviderPath
        if (Test-Path -LiteralPath (Join-Path $here $ConfigRelative)) { $repo = $here }
    }

    $hostName = $null
    if ($GitHost) {
        $hostName = $GitHost
    } elseif ($repo) {
        $hostName = Read-TeamHost (Join-Path $repo $ConfigRelative)
        if ($hostName -and @('github', 'gitlab', 'gitea', 'codecommit') -notcontains $hostName) {
            throw "team.host '$hostName' in $ConfigRelative is not github, gitlab, gitea, or codecommit"
        }
    }

    # Each item: Name, Kind (winget, bd, claude, plugin, manual), Source, Present.
    $items = New-Object System.Collections.Generic.List[object]
    $items.Add(@{ Name = 'python'; Kind = 'winget'; Source = 'Python.Python.3.12'; Present = (Test-PythonAccepted) })
    $items.Add(@{ Name = 'git'; Kind = 'winget'; Source = 'Git.Git'; Present = (Test-Resolves 'git') })
    $items.Add(@{ Name = 'bd'; Kind = 'bd'; Source = "bd $MinBd from the beads release, checked against checksums.txt"; Present = (Test-BdAccepted) })

    $login = $null
    if ($hostName -eq 'github') { $login = 'gh auth login'; $items.Add(@{ Name = 'gh'; Kind = 'winget'; Source = 'GitHub.cli'; Present = (Test-Resolves 'gh') }) }
    if ($hostName -eq 'gitlab') { $login = 'glab auth login'; $items.Add(@{ Name = 'glab'; Kind = 'winget'; Source = 'GLab.GLab'; Present = (Test-Resolves 'glab') }) }
    if ($hostName -eq 'codecommit') { $login = 'aws configure'; $items.Add(@{ Name = 'aws'; Kind = 'winget'; Source = 'Amazon.AWSCLI'; Present = (Test-Resolves 'aws') }) }
    if ($hostName -eq 'gitea') { $login = 'gt auth login --host <instance URL>'; $items.Add(@{ Name = 'gt'; Kind = 'manual'; Source = ''; Present = (Test-Resolves 'gt') }) }

    $items.Add(@{ Name = 'claude'; Kind = 'claude'; Source = 'irm https://claude.ai/install.ps1 | iex'; Present = (Test-Resolves 'claude') })

    $claudeThere = Test-Resolves 'claude'
    if ($repo) {
        $mktThere = $claudeThere -and (Test-PluginListed $repo @('plugin', 'marketplace', 'list') $Marketplace)
        $plgThere = $claudeThere -and (Test-PluginListed $repo @('plugin', 'list') $PluginRef)
        $items.Add(@{ Name = "plugin marketplace $Marketplace"; Kind = 'plugin'; Source = "claude plugin marketplace add $MarketplaceRepo"; Present = $mktThere })
        $items.Add(@{ Name = "plugin $PluginRef"; Kind = 'plugin'; Source = "claude plugin install $PluginRef --scope project"; Present = $plgThere })
    }

    if (-not $hostName) {
        if ($repo) {
            Write-Host "no host CLI: team.host is not set in $ConfigRelative and -Host was not given"
        } else {
            Write-Host 'no host CLI: not in a team repository and -Host was not given'
        }
    }

    $todo = New-Object System.Collections.Generic.List[object]
    foreach ($item in $items) {
        if ($item.Present) {
            Write-Host "present: $($item.Name)"
        } elseif ($item.Kind -ne 'manual') {
            Write-Host "install: $($item.Name) ($($item.Source))"
            $todo.Add($item)
        }
    }

    $needsWinget = @($todo | Where-Object { $_.Kind -eq 'winget' }).Count -gt 0
    if ($needsWinget -and -not (Test-Resolves 'winget')) {
        throw 'winget is not available. Install "App Installer" from the Microsoft Store, then run this script again.'
    }

    $toolInstalls = @($todo | Where-Object { $_.Kind -ne 'plugin' }).Count
    $userPathBefore = Get-UserPath

    if ($DryRun) {
        if ($todo.Count -gt 0) { Write-Host 'dry run: nothing was installed' }
    } elseif ($todo.Count -gt 0) {
        if (-not $Yes) {
            $answer = Read-Host 'Install the tools above? [y/N]'
            if ($answer -notmatch '^(y|yes)$') {
                throw 'nothing was installed because you did not agree. Run it again and answer y, or pass -Yes.'
            }
        }
        foreach ($item in $todo) {
            if ($item.Kind -eq 'winget') { Install-WithWinget $item.Name $item.Source }
            if ($item.Kind -eq 'bd') { Install-Bd }
            if ($item.Kind -eq 'claude') { Install-Claude }
        }
        Push-Location -LiteralPath $(if ($repo) { $repo } else { (Get-Location).ProviderPath })
        try {
            foreach ($item in $todo) {
                if ($item.Kind -ne 'plugin') { continue }
                if ($item.Name -like 'plugin marketplace*') {
                    Invoke-Claude @('plugin', 'marketplace', 'add', $MarketplaceRepo) "plugin marketplace add $MarketplaceRepo"
                } else {
                    Invoke-Claude @('plugin', 'install', $PluginRef, '--scope', 'project') "plugin install $PluginRef --scope project"
                }
            }
        } finally {
            Pop-Location
        }
    }

    if ($DryRun) {
        $pathChanged = ($toolInstalls -gt 0)
    } else {
        $pathChanged = ((Get-UserPath) -ne $userPathBefore)
    }

    $steps = New-Object System.Collections.Generic.List[string]
    if ($pathChanged) { $steps.Add('open a new terminal, so the new PATH applies') }
    if ($hostName -eq 'gitea' -and -not (Test-Resolves 'gt')) { $steps.Add("install gt, Gitea's CLI (Gitea 28 or later)") }
    if ($login) { $steps.Add("log in to $hostName`: $login") }
    if (-not $repo) { $steps.Add('clone your team repository, then run this script again inside it') }
    $steps.Add('in Claude Code, run /gin:team-setup')

    Write-Host ''
    Write-Host 'Steps left for you:'
    $number = 1
    foreach ($step in $steps) {
        Write-Host ("  {0}. {1}" -f $number, $step)
        $number++
    }
}

$exitCode = 0
try {
    Invoke-Bootstrap
} catch {
    Write-Host ('error: ' + $_.Exception.Message)
    $exitCode = 1
}
# Pasted through a script block, exit would close the member's terminal; only a file run may exit.
$pathVar = Get-Variable -Name PSCommandPath -ErrorAction SilentlyContinue
if ($pathVar -and $pathVar.Value) {
    exit $exitCode
} elseif ($exitCode -ne 0) {
    $global:LASTEXITCODE = $exitCode
}
