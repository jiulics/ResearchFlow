# Only the hosted UI driver queries real processes. Validation also accepts synthetic snapshots.
function Find-ResearchFlowService([int]$OwnerProcessId, [string]$Directory, [object[]]$Children) {
    $serviceRows = @($Children | Where-Object { $_.Name -eq 'researchflow-service.exe' })
    if ($serviceRows.Count -ne 1) { throw 'Expected exactly one installed service child.' }
    $item = $serviceRows[0]
    $expected = Join-Path $Directory 'researchflow-service.exe'
    if ($item.ParentProcessId -ne $OwnerProcessId -or $item.ProcessId -le 0 -or
        $item.ProcessId -eq $OwnerProcessId -or $item.ExecutablePath -ne $expected) {
        throw 'The installed shell did not own its expected service executable.'
    }
    return $item
}

function Assert-ResearchFlowRuntime(
    [int]$ServiceId, [string]$Directory, [object[]]$Listeners,
    [string[]]$Modules, [object[]]$Children
) {
    if ($Listeners.Count -ne 1 -or $Listeners[0].OwningProcess -ne $ServiceId -or
        $Listeners[0].LocalAddress -ne '127.0.0.1' -or $Listeners[0].LocalPort -le 0) {
        throw 'The installed service must own one loopback listener.'
    }
    $runtime = @($Modules | Where-Object { [IO.Path]::GetFileName($_) -match '^python3\d*t?\.dll$' })
    $bundled = Join-Path $Directory '_internal'
    if (!($runtime -match 'python3\d+t?\.dll$')) { throw 'Missing the bundled Python runtime.' }
    foreach ($path in $runtime) {
        $image = if ($path.StartsWith('\\?\')) { $path.Substring(4) } else { $path }
        if ([IO.Path]::GetDirectoryName($image) -ne $bundled) {
            throw 'The installed service loaded Python outside the installation.'
        }
    }
    $devTool = '^(python(w|[0-9.]+)?|py|pip|git|git-cmd|node|npm|npx|uv|uvx|cargo|rustc)\.exe$'
    foreach ($child in $Children) {
        if ($child.Name -match $devTool) { throw 'Observed a development tool in the app process tree.' }
    }
}

function Get-ResearchFlowServiceProcess($Application, [string]$Directory, [string]$Cache) {
    $fields = 'Name', 'ProcessId', 'ParentProcessId', 'ExecutablePath'
    $children = @(Get-CimInstance -ClassName Win32_Process -Property $fields -Filter (
        'ParentProcessId = ' + $Application.Id
    ))
    $record = Find-ResearchFlowService $Application.Id $Directory $children
    $child = Get-Process -Id $record.ProcessId -ErrorAction Stop
    # Hold the process handle across CloseMainWindow. PID reuse cannot satisfy WaitForExit.
    [void]$child.Handle
    if ($child.Path -ne $record.ExecutablePath -or $child.StartTime -lt $Application.StartTime) {
        throw 'The service process identity changed during verification.'
    }
    $descendants = @(Get-CimInstance -ClassName Win32_Process -Property $fields -Filter (
        'ParentProcessId = ' + $child.Id
    ))
    $listeners = @(Get-NetTCPConnection -OwningProcess $child.Id -State Listen -ErrorAction Stop)
    $modules = @($child.Modules | ForEach-Object { $_.FileName })
    Assert-ResearchFlowRuntime $child.Id $Directory $listeners $modules ($children + $descendants)
    if (!(Get-ChildItem -LiteralPath $Cache -Force | Select-Object -First 1)) {
        throw 'The normal window did not use the isolated WebView2 profile.'
    }
    Write-Host "Verified installed shell PID $($Application.Id), service PID $($child.Id), 127.0.0.1:$($listeners[0].LocalPort) and packaged Python."
    return $child
}
