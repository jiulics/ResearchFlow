# This GitHub-only driver scopes all accessibility queries to one installed Tauri window.
param(
    [Parameter(Mandatory)][int]$ApplicationId,
    [Parameter(Mandatory)][string]$Executable,
    [Parameter(Mandatory)][string]$WebViewFolder,
    [Parameter(Mandatory)][ValidateSet('Seed', 'Reopen', 'Example')][string]$Phase
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RF_RUNNER_ENVIRONMENT -ne 'github-hosted' -or
    $env:RUNNER_OS -ne 'Windows' -or $env:RF_VERIFY_INSTALLED_WEBVIEW -ne '1' -or
    [string]::IsNullOrEmpty($env:RUNNER_TEMP)) {
    throw 'Only a GitHub-hosted Windows acceptance job can run this check.'
}

$application = Get-Process -Id $ApplicationId -ErrorAction Stop
$installed = Get-Item -LiteralPath $Executable
$workspace = $installed.Directory.Parent
$runner = (Get-Item -LiteralPath $env:RUNNER_TEMP).FullName
$cache = (Get-Item -LiteralPath $WebViewFolder).FullName
if ($application.Path -ne $installed.FullName -or $installed.Name -ne 'researchflow.exe' -or
    $installed.Directory.Name -ne 'ResearchFlow' -or $workspace.Name -notmatch '^rf-(install|upgrade)-' -or
    !$cache.StartsWith(($workspace.FullName + '\'), [StringComparison]::OrdinalIgnoreCase) -or
    $workspace.Parent.FullName -ne $runner) {
    throw 'Not the expected disposable installation process.'
}

. (Join-Path $PSScriptRoot 'windows_process_chain.ps1')
. (Join-Path $PSScriptRoot 'windows_webview_close.ps1')
if ($Phase -eq 'Example') {
    if ($workspace.Name -notlike 'rf-install-*') { throw 'Expected a new disposable installation.' }
    . (Join-Path $PSScriptRoot 'windows_webview_nodes.ps1')
    . (Join-Path $PSScriptRoot 'windows_webview_diagnostics.ps1')
    . (Join-Path $PSScriptRoot 'windows_webview_example.ps1')
}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$descendants = [System.Windows.Automation.TreeScope]::Descendants
$any = [System.Windows.Automation.Condition]::TrueCondition
$button = [System.Windows.Automation.ControlType]::Button

function Get-ResearchFlowView {
    $application.Refresh()
    if ($application.HasExited) { throw 'The installed desktop exited before verification.' }
    $handle = $application.MainWindowHandle
    if ($handle -eq [IntPtr]::Zero) { return }
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
    if ($null -eq $root) { return }
    if ($root.Current.ProcessId -ne $ApplicationId) { throw 'Unexpected window owner.' }
    if ($Phase -eq 'Example') { return Get-ResearchFlowExampleView $root }
    $nodes = $root.FindAll($descendants, $any)
    $text = [System.Text.StringBuilder]::new()
    $actions = @()
    foreach ($node in $nodes) {
        $current = $node.Current
        $label = [string]$current.Name -replace '\s+', ''
        [void]$text.Append($label)
        if ($current.ControlType -eq $button -and $current.IsEnabled) {
            $actions += @{ Element = $node; Label = $label; Id = $current.AutomationId }
        }
    }
    return @{ Text = $text.ToString(); Buttons = $actions; Count = $nodes.Count }
}

function Invoke-ResearchFlowButton($View, [string]$Label, [string]$AutomationId = '') {
    foreach ($action in $View.Buttons) {
        if ($action.Label -notlike $Label -and (!$AutomationId -or $AutomationId -ne $action.Id)) {
            continue
        }
        $node = $action.Element
        $scroll = $null
        if ($node.Current.IsOffscreen -and
            $node.TryGetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern, [ref]$scroll)) {
            $scroll.ScrollIntoView()
        }
        $invoke = $node.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
        $invoke.Invoke()
        return $true
    }
    return $false
}

function Test-ResearchFlowSource([string]$Text) {
    $expected = @(
        'Epoch74', 'results.csv', '第75行', '第2列',
        '74,0.7030,0.8659,0.8204',
        '343342fab0069f28e966612159da86a9383e77e46bd1ac82cbbc8dc756423caf'
    )
    foreach ($part in $expected) {
        if (!$Text.Contains($part)) { return $false }
    }
    return $true
}

function Step-ResearchFlowWindow($View, [string]$Stage) {
    $text = $View.Text
    switch ($Stage) {
        'Load' {
            if (Invoke-ResearchFlowButton $View '载入示例' 'load-samples') { return 'Pair' }
        }
        'Pair' {
            if ($text.Contains('0.7030') -and $text.Contains('0.5916') -and
                (Invoke-ResearchFlowButton $View '下一轮')) { return 'NextEpoch' }
        }
        'NextEpoch' {
            if ($text.Contains('0.6891') -and $text.Contains('0.6050') -and
                (Invoke-ResearchFlowButton $View '上一轮')) { return 'OpenSource' }
        }
        'OpenSource' {
            if ($text.Contains('0.5916') -and
                (Invoke-ResearchFlowButton $View '*Augment*0.7030*')) { return 'Source' }
        }
        'Source' {
            if (Test-ResearchFlowSource $text) { return 'Verified' }
        }
    }
    return $Stage
}

$stage = @{ Seed = 'Load'; Reopen = 'Pair'; Example = 'Workspace' }[$Phase]
$deadline = if ($Phase -eq 'Example') { 220 } else { 155 }
$clock = [System.Diagnostics.Stopwatch]::StartNew()
$summary = 'Waiting for the native window'
$failure = ''
$stageSince = 0
$diagnosed = $false
$view = $null
try {
    while ($clock.Elapsed.TotalSeconds -lt $deadline) {
        Start-Sleep -Milliseconds 250
        try {
            $view = Get-ResearchFlowView
            if ($null -eq $view) { continue }
            if ($Phase -eq 'Example') {
                $next = Step-ResearchFlowExample $view $stage
                $summary = "$($view.Count) elements, $($view.Images.Count) images, $($view.Actions.Count) actions"
                if ($next -eq $stage) {
                    $summary += ", waiting for $($view.Pending)"
                    if (!$diagnosed -and $clock.Elapsed.TotalSeconds - $stageSince -ge 10) {
                        Write-Host "WebView2 $stage stalled ($summary), $(Get-ResearchFlowExampleDiagnostic $view)"
                        $diagnosed = $true
                    }
                }
            } else {
                $summary = "$($view.Count) elements, $($view.Buttons.Count) enabled buttons"
                $next = Step-ResearchFlowWindow $view $stage
            }
            if ($next -ne $stage) {
                Write-Host "WebView2 $Phase $stage passed ($summary)"
                $stage = $next
                $stageSince = $clock.Elapsed.TotalSeconds
                $diagnosed = $false
            }
            if ($stage -eq 'Verified') { break }
        } catch [System.Windows.Automation.ElementNotAvailableException] {
            # Vue may replace the currently enumerated subtree between two samples.
            continue
        }
    }
    if ($stage -ne 'Verified') {
        $failure = "WebView2 $Phase timed out in $stage ($summary)"
        if ($Phase -eq 'Example' -and $null -ne $view) {
            Write-Host "WebView2 $stage final snapshot: $(Get-ResearchFlowExampleDiagnostic $view)"
        }
    }
} catch {
    if (!$failure) {
        $failure = "WebView2 $Phase failed in $stage ($summary, $($_.Exception.GetType().Name))"
    }
} finally {
    if ($failure) { [Console]::Error.WriteLine($failure) }
    $cleanup = Close-ResearchFlowWindowSession $application $installed.Directory.FullName $cache
}
if ($cleanup) { [Console]::Error.WriteLine("WebView2 shutdown: $cleanup") }
if ($failure -or $cleanup) { exit 1 }
