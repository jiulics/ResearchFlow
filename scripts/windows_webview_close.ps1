# Capture the service handle before requesting a normal shutdown, even after an assertion failed.
function Close-ResearchFlowWindowSession($Application, [string]$Directory, [string]$Cache) {
    $service = $null
    $issues = [System.Collections.Generic.List[string]]::new()
    try {
        $service = Get-ResearchFlowServiceProcess $Application $Directory $Cache
    } catch {
        $issues.Add("installed process check failed ($($_.Exception.GetType().Name))")
    }
    try {
        if (!$Application.HasExited -and !$Application.CloseMainWindow()) {
            $issues.Add('the installed window did not accept a normal close')
        }
    } catch {
        $issues.Add('the installed window could not be closed normally')
    }
    try {
        if (!$Application.WaitForExit(30000)) { $issues.Add('desktop close timed out') }
    } catch {
        $issues.Add('could not confirm desktop exit')
    }
    try {
        if ($null -ne $service -and !$service.WaitForExit(25000)) {
            $issues.Add('the installed service remained alive after the window closed')
        }
    } catch {
        $issues.Add('could not confirm service exit')
    }
    if ($issues.Count) { return $issues -join ', ' }
    Write-Host 'Verified normal desktop and service exit.'
}
