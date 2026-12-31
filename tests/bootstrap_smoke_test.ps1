# Runs the Windows bootstrap script (the only .ps1 in scripts/bootstrap) with -DryRun -Yes against stub tools on a restricted PATH, in a child process, like a member would.
# A stub winget records every call to winget.log, so a dry run that reached winget fails the test.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$Bootstrap = (Resolve-Path (Join-Path $PSScriptRoot '..\scripts\bootstrap\*.ps1')).Path
$PsExe = (Get-Process -Id $PID).Path
$TestRoot = Join-Path ([IO.Path]::GetTempPath()) ('gin-bootstrap-' + [guid]::NewGuid().ToString('N'))
$OriginalPath = $env:Path
$script:Failures = 0

function New-Stub([string]$Dir, [string]$Name, [string]$Body) {
    Set-Content -LiteralPath (Join-Path $Dir ($Name + '.cmd')) -Value ("@echo off`r`n" + $Body) -Encoding ASCII
}

# A stub folder with winget and, for each name in $Present, a tool that answers like the real one.
function New-StubDir([string]$Label, [string[]]$Present, [bool]$Winget = $true) {
    $dir = Join-Path $TestRoot $Label
    New-Item -ItemType Directory -Path $dir | Out-Null
    if ($Winget) { New-Stub $dir 'winget' 'echo %*>> "%~dp0winget.log"' }
    foreach ($name in $Present) {
        if ($name -eq 'py') { New-Stub $dir 'py' 'echo 3.12' }
        elseif ($name -eq 'python') { New-Stub $dir 'python' 'echo 3.12' }
        elseif ($name -eq 'bd') { New-Stub $dir 'bd' 'echo bd version 1.3.4' }
        elseif ($name -eq 'git') { New-Stub $dir 'git' 'echo git version 2.45.0' }
        elseif ($name -eq 'claude') { New-Stub $dir 'claude' 'echo gin-workflow-marketplace gin@gin-workflow-marketplace' }
        else { New-Stub $dir $name 'echo stub' }
    }
    return $dir
}

function New-Repo([string]$Label, [string]$TeamHost) {
    $dir = Join-Path $TestRoot $Label
    New-Item -ItemType Directory -Path (Join-Path $dir '.agent-workflow') | Out-Null
    $yaml = "project:`r`n  shape: backend`r`nteam:`r`n  enabled: true`r`n  host: $TeamHost  # the host`r`nrigor: standard`r`n"
    Set-Content -LiteralPath (Join-Path $dir '.agent-workflow\config.yaml') -Value $yaml -Encoding ASCII
    return $dir
}

function Invoke-Bootstrap([string]$StubDir, [string]$WorkDir, [string[]]$ScriptArgs) {
    $env:Path = $StubDir + ';' + (Join-Path $env:SystemRoot 'System32')
    Push-Location -LiteralPath $WorkDir
    try {
        $out = & $PsExe -NoProfile -ExecutionPolicy Bypass -File $Bootstrap @ScriptArgs 2>&1 | Out-String
        $code = $LASTEXITCODE
    } finally {
        Pop-Location
        $env:Path = $OriginalPath
    }
    return [pscustomobject]@{ Out = $out; Code = $code }
}

function Assert-That([bool]$Condition, [string]$Name, [string]$Out) {
    if ($Condition) {
        Write-Host "ok: $Name"
    } else {
        Write-Host "FAIL: $Name"
        Write-Host $Out
        $script:Failures++
    }
}

function Test-Lines([string]$Out, [string]$Pattern) {
    return ($Out -match ('(?m)^' + $Pattern))
}

try {
    New-Item -ItemType Directory -Path $TestRoot | Out-Null
    $empty = Join-Path $TestRoot 'empty'
    New-Item -ItemType Directory -Path $empty | Out-Null

    # Nothing present: every tool is planned, winget is never called, and the person steps follow.
    $stubs = New-StubDir 'none' @()
    $repo = New-Repo 'repo-github' 'github'
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', $repo)
    Assert-That ($r.Code -eq 0) 'nothing present: exit 0' $r.Out
    foreach ($tool in @('python', 'git', 'bd', 'gh', 'claude', 'plugin marketplace', 'plugin gin@')) {
        Assert-That (Test-Lines $r.Out ('install: ' + [regex]::Escape($tool))) "nothing present: installs $tool" $r.Out
    }
    Assert-That (-not (Test-Lines $r.Out 'present:')) 'nothing present: no present line' $r.Out
    Assert-That (-not (Test-Path -LiteralPath (Join-Path $stubs 'winget.log'))) 'dry run never calls winget' $r.Out
    Assert-That (Test-Lines $r.Out 'Steps left for you:') 'nothing present: steps header' $r.Out
    Assert-That (Test-Lines $r.Out '\s+1\. open a new terminal') 'nothing present: new terminal first' $r.Out
    Assert-That (Test-Lines $r.Out '\s+\d\. log in to github: gh auth login') 'nothing present: host login' $r.Out
    Assert-That (-not (Test-Lines $r.Out '\s+\d\. clone')) 'nothing present: no clone step in a repository' $r.Out
    Assert-That (Test-Lines $r.Out '\s+\d\. in Claude Code, run /gin:team-setup') 'nothing present: team-setup step' $r.Out

    # Everything present: nothing to install, no new terminal, only the person steps.
    $stubs = New-StubDir 'all' @('py', 'python', 'git', 'bd', 'gh', 'claude')
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', $repo)
    Assert-That ($r.Code -eq 0) 'all present: exit 0' $r.Out
    Assert-That (-not (Test-Lines $r.Out 'install:')) 'all present: nothing to install' $r.Out
    foreach ($tool in @('python', 'git', 'bd', 'gh', 'claude', 'plugin marketplace', 'plugin gin@')) {
        Assert-That (Test-Lines $r.Out ('present: ' + [regex]::Escape($tool))) "all present: $tool is present" $r.Out
    }
    Assert-That (-not (Test-Lines $r.Out '\s+\d\. open a new terminal')) 'all present: no new terminal step' $r.Out
    Assert-That (Test-Lines $r.Out '\s+\d\. log in to github') 'all present: host login step' $r.Out
    Assert-That (Test-Lines $r.Out '\s+\d\. in Claude Code, run /gin:team-setup') 'all present: team-setup step' $r.Out

    # A second run prints the same output.
    $again = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', $repo)
    Assert-That ($again.Out -ceq $r.Out) 'second run prints the same output' ($r.Out + "`n---`n" + $again.Out)
    $stubs = New-StubDir 'none2' @()
    $first = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', $repo)
    $second = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', $repo)
    Assert-That ($first.Out -ceq $second.Out) 'second dry run with installs prints the same output' ($first.Out + "`n---`n" + $second.Out)

    # The host comes from team.host in the fixture config.
    $stubs = New-StubDir 'gitlab' @()
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', (New-Repo 'repo-gitlab' 'gitlab'))
    Assert-That (Test-Lines $r.Out 'install: glab \(GLab\.GLab\)') 'host gitlab: installs glab with GLab.GLab' $r.Out
    Assert-That (-not (Test-Lines $r.Out 'install: gh')) 'host gitlab: no gh' $r.Out

    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', (New-Repo 'repo-codecommit' 'codecommit'))
    Assert-That (Test-Lines $r.Out 'install: aws \(Amazon\.AWSCLI\)') 'host codecommit: installs aws' $r.Out

    # Gitea has no installable gt: the install is a person step.
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', (New-Repo 'repo-gitea' 'gitea'))
    Assert-That (-not (Test-Lines $r.Out 'install: gt')) 'host gitea: no gt install line' $r.Out
    Assert-That ($r.Out.Contains("install gt, Gitea's CLI (Gitea 28 or later)")) 'host gitea: person step to install gt' $r.Out

    # -Host overrides the config.
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Repository', $repo, '-Host', 'gitlab')
    Assert-That (Test-Lines $r.Out 'install: glab') '-Host overrides team.host' $r.Out

    # Outside a repository without -Host: no host CLI, no plugin step, a clone step.
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes')
    Assert-That ($r.Code -eq 0) 'outside a repository: exit 0' $r.Out
    Assert-That ($r.Out.Contains('no host CLI')) 'outside a repository: says no host CLI' $r.Out
    Assert-That (-not (Test-Lines $r.Out 'install: (gh|glab|aws|gt)')) 'outside a repository: no host CLI install' $r.Out
    Assert-That (-not (Test-Lines $r.Out '(install|present): plugin')) 'outside a repository: no plugin step' $r.Out
    Assert-That (Test-Lines $r.Out '\s+\d\. clone your team repository') 'outside a repository: clone step' $r.Out

    # Outside a repository with -Host: the host CLI is installed.
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes', '-Host', 'github')
    Assert-That (Test-Lines $r.Out 'install: gh') 'outside a repository with -Host: installs gh' $r.Out
    Assert-That (-not $r.Out.Contains('no host CLI')) 'outside a repository with -Host: host CLI is named' $r.Out

    # The current directory counts as the repository when it holds the config file.
    $r = Invoke-Bootstrap $stubs $repo @('-DryRun', '-Yes')
    Assert-That (Test-Lines $r.Out 'install: gh') 'current directory repository: installs gh' $r.Out

    # An old bd and a Python that does not answer count as missing.
    $stubs = New-StubDir 'stale' @('git')
    New-Stub $stubs 'bd' 'echo bd version 1.2.0'
    New-Stub $stubs 'python' 'exit /b 1'
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes')
    Assert-That (Test-Lines $r.Out 'install: bd') 'old bd is installed again' $r.Out
    Assert-That (Test-Lines $r.Out 'install: python') 'a python that fails the version check is missing' $r.Out
    Assert-That (Test-Lines $r.Out 'present: git') 'git is present' $r.Out

    # Without winget the script stops and names App Installer.
    $stubs = New-StubDir 'nowinget' @() $false
    $r = Invoke-Bootstrap $stubs $empty @('-DryRun', '-Yes')
    Assert-That ($r.Code -eq 1) 'without winget: exit 1' $r.Out
    Assert-That ($r.Out.Contains('App Installer')) 'without winget: names App Installer' $r.Out

    # A repository with no known host stops with the value named.
    $bad = New-Repo 'repo-bad' 'bitbucket'
    $r = Invoke-Bootstrap (New-StubDir 'bad' @()) $empty @('-DryRun', '-Yes', '-Repository', $bad)
    Assert-That ($r.Code -eq 1) 'unknown team.host: exit 1' $r.Out
    Assert-That ($r.Out.Contains('bitbucket')) 'unknown team.host: names the value' $r.Out
} finally {
    $env:Path = $OriginalPath
    Remove-Item -LiteralPath $TestRoot -Recurse -Force -ErrorAction SilentlyContinue
}

if ($script:Failures -gt 0) {
    Write-Host "$($script:Failures) check(s) failed"
    exit 1
}
Write-Host 'bootstrap smoke test passed'
