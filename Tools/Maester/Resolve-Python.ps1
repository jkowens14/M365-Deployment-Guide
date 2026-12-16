function Resolve-BaselinePython {
    $PSNativeCommandUseErrorActionPreference = $false
    $diagnostics = @()

    foreach ($name in @('python3', 'python')) {
        $candidates = @(Get-Command -Name $name -CommandType Application -All -ErrorAction SilentlyContinue)
        foreach ($candidate in $candidates) {
            try {
                $output = @(& $candidate.Source --version 2>&1) -join [Environment]::NewLine
                $exitCode = $LASTEXITCODE
            }
            catch [System.Management.Automation.ApplicationFailedException] {
                $diagnostics += "$($candidate.Source): $($_.Exception.Message)"
                continue
            }
            catch [System.ComponentModel.Win32Exception] {
                $diagnostics += "$($candidate.Source): $($_.Exception.Message)"
                continue
            }

            if ($exitCode -ne 0) {
                $diagnostics += "$($candidate.Source): exited with code $exitCode. $output"
                continue
            }
            $match = [regex]::Match($output, '^Python (?<major>\d+)\.(?<minor>\d+)')
            if (
                $match.Success -and
                (
                    [int]$match.Groups['major'].Value -gt 3 -or
                    ([int]$match.Groups['major'].Value -eq 3 -and [int]$match.Groups['minor'].Value -ge 9)
                )
            ) {
                return $candidate
            }
            $diagnostics += "$($candidate.Source): incompatible or unrecognized version '$output'."
        }
    }

    $message = 'Python 3.9 or newer was not found as a working python3 or python application on PATH. See Tools/Maester/Install-Maester.md.'
    if ($diagnostics.Count -gt 0) {
        $message += [Environment]::NewLine + ($diagnostics -join [Environment]::NewLine)
    }
    throw $message
}
