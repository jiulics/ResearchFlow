# Synthetic records only. No process, socket or registry queries.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'windows_process_chain.ps1')

function Assert-ResearchFlowRejection([scriptblock]$Action, [string]$Reason) {
    try { & $Action }
    catch {
        if ($_.Exception.Message -notlike "*$Reason*") { throw }
        return
    }
    throw "Expected rejection for $Reason."
}

$directory = 'C:\fixture\Research Flow'
$service = [pscustomobject]@{
    Name = 'researchflow-service.exe'
    ParentProcessId = 41
    ProcessId = 54
    ExecutablePath = Join-Path $directory 'researchflow-service.exe'
}
$engine = [pscustomobject]@{ Name = 'msedgewebview2.exe' }
$listener = [pscustomobject]@{ OwningProcess = 54; LocalAddress = '127.0.0.1'; LocalPort = 21624 }
$modules = @('C:\fixture\Research Flow\_internal\python313.dll', 'C:\fixture\Research Flow\_internal\python3.dll')
$actual = Find-ResearchFlowService 41 $directory @($engine, $service)
if ($actual.ProcessId -ne 54) { throw 'Did not recognize the synthetic service.' }
Assert-ResearchFlowRuntime 54 $directory @($listener) $modules @($engine, $service)
Assert-ResearchFlowRuntime 54 $directory @($listener) @('\\?\C:\fixture\Research Flow\_internal\python313.dll') @()
Assert-ResearchFlowRejection { Find-ResearchFlowService 41 $directory @($engine) } 'exactly one'
Assert-ResearchFlowRejection { Find-ResearchFlowService 41 $directory @($service,$service) } 'exactly one'
Assert-ResearchFlowRejection { Find-ResearchFlowService 42 $directory @($service) } 'own'
Assert-ResearchFlowRejection { Find-ResearchFlowService 41 'C:\elsewhere' @($service) } 'own'
Assert-ResearchFlowRejection { Assert-ResearchFlowRuntime 70 $directory @($listener) $modules @() } 'loopback'
Assert-ResearchFlowRejection { Assert-ResearchFlowRuntime 54 $directory @($listener) @() @() } 'Missing'
Assert-ResearchFlowRejection {
    Assert-ResearchFlowRuntime 54 $directory @($listener) ($modules + 'C:\tools\python3.dll') @()
} 'outside'
foreach ($name in @('python3.exe', 'uv.exe', 'git.exe', 'node.exe')) {
    Assert-ResearchFlowRejection {
        Assert-ResearchFlowRuntime 54 $directory @($listener) $modules @([pscustomobject]@{ Name = $name })
    } 'development tool'
}
$listener.LocalAddress = '0.0.0.0'
Assert-ResearchFlowRejection { Assert-ResearchFlowRuntime 54 $directory @($listener) $modules @() } 'loopback'
Write-Host 'Synthetic Windows process and listener checks passed.'
& (Join-Path $PSScriptRoot 'test_windows_example.ps1')
