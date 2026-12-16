$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

. (Join-Path $PSScriptRoot '../Tools/Maester/Resolve-Python.ps1')

$testRoot = Join-Path ([System.IO.Path]::GetTempPath()) "maester-python-test-$([guid]::NewGuid())"
$first = Join-Path $testRoot 'first'
$second = Join-Path $testRoot 'second'
$originalPath = $env:PATH

function Write-FakePython {
    param([string]$Directory, [string]$Name, [string]$Version, [int]$ExitCode = 0)

    if ($IsWindows) {
        $path = Join-Path $Directory "$Name.cmd"
        @('@echo off', "echo $Version", "exit /b $ExitCode") | Set-Content -LiteralPath $path -Encoding ascii
    }
    else {
        $path = Join-Path $Directory $Name
        @('#!/bin/sh', "echo '$Version'", "exit $ExitCode") | Set-Content -LiteralPath $path -Encoding ascii
        [System.IO.File]::SetUnixFileMode($path, [System.IO.UnixFileMode]493)
    }
    return $path
}

try {
    New-Item -ItemType Directory -Path $first, $second | Out-Null
    $env:PATH = $first + [System.IO.Path]::PathSeparator + $second

    $broken = Write-FakePython $first 'python3' 'Store alias unavailable' 1
    $working = Write-FakePython $second 'python' 'Python 3.14.7'
    if ((Resolve-BaselinePython).Source -ne $working) {
        throw 'A failing python3 must not prevent selection of a working python.'
    }

    $old = Write-FakePython $first 'python3' 'Python 3.8.20'
    $preferred = Write-FakePython $second 'python3' 'Python 3.9.0'
    if ((Resolve-BaselinePython).Source -ne $preferred) {
        throw 'An older python3 must not hide a compatible python3 later on PATH.'
    }

    $null = Write-FakePython $first 'python3' 'not Python'
    Remove-Item -LiteralPath $preferred
    if ((Resolve-BaselinePython).Source -ne $working) {
        throw 'An unrecognized version must not prevent selection of a working python.'
    }

    Remove-Item -LiteralPath $working
    try {
        $null = Resolve-BaselinePython
        throw 'Expected Python resolution to fail.'
    }
    catch {
        if ($_.Exception.Message -notmatch 'Python 3\.9 or newer' -or
            $_.Exception.Message -notmatch [regex]::Escape($broken) -or
            $_.Exception.Message -notmatch 'not Python') {
            throw
        }
    }

    Remove-Item -LiteralPath $old
    try {
        $null = Resolve-BaselinePython
        throw 'Expected Python resolution to fail when no candidates exist.'
    }
    catch {
        if ($_.Exception.Message -notmatch 'Python 3\.9 or newer') {
            throw
        }
    }

    Write-Output 'Python resolution tests passed.'
}
finally {
    $env:PATH = $originalPath
    if (Test-Path -LiteralPath $testRoot) {
        Remove-Item -LiteralPath $testRoot -Recurse -Force
    }
}
