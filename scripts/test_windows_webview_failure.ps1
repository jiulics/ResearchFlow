# Failure path simulation. No process enumeration, desktop query or network request.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'windows_webview_close.ps1')
. (Join-Path $PSScriptRoot 'windows_webview_diagnostics.ps1')

$trace = [System.Collections.Generic.List[string]]::new()
function Get-ResearchFlowServiceProcess($Application, $Directory, $Cache) {
    $trace.Add('capture')
    if ($Directory -ne 'isolated') { throw 'synthetic-customer' }
    return $fakeService
}
$fakeApp = [pscustomobject]@{ HasExited = $false; Close = $true }
$fakeApp | Add-Member -MemberType ScriptMethod -Name CloseMainWindow -Value {
    $trace.Add('close')
    return $this.Close
}
$fakeApp | Add-Member -MemberType ScriptMethod -Name WaitForExit -Value {
    $trace.Add("desktop-$($args[0])")
    return $true
}
$fakeService = [pscustomobject]@{ Done = $true }
$fakeService | Add-Member -MemberType ScriptMethod -Name WaitForExit -Value {
    $trace.Add("service-$($args[0])")
    return $this.Done
}

$expected = 'capture close desktop-30000 service-25000'
$errorNote = Close-ResearchFlowWindowSession $fakeApp isolated fixture
if ($errorNote -or ($trace -join ' ') -ne $expected) { throw 'Did not wait for both process handles.' }
$trace.Clear()
$fakeApp.Close = $false
$fakeService.Done = $false
$errorNote = Close-ResearchFlowWindowSession $fakeApp isolated fixture
if ($errorNote -notmatch 'normal close' -or $errorNote -notmatch 'service remained' -or
    ($trace -join ' ') -ne $expected) { throw 'Shutdown errors lost the exit checks.' }
$trace.Clear()
$errorNote = Close-ResearchFlowWindowSession $fakeApp other fixture
if (($trace -join ' ') -ne 'capture close desktop-30000' -or $errorNote -match 'synthetic-customer') {
    throw 'A failed service inspection bypassed normal close or leaked exception content.'
}

$surface = '临时示例1/6论文阅读PDF#1正在打开PDFSettingupfakeworkerfailed:' +
    'Failedtofetchdynamicallyimportedmodule:https://example.invalid/worker?token=test-secret' +
    'UnexpectedtokenC:\sample\not-for-output渲染失败接口请求失败'
$view = @{
    Surface = $surface
    Actions = @(
        @{ Kind = 'Link'; Label = '阅读笔记'; Visible = $true },
        @{ Kind = 'Link'; Label = '返回目录'; Visible = $false },
        @{ Kind = 'Link'; Label = 'not-for-output'; Visible = $true }
    )
}
$note = Get-ResearchFlowExampleDiagnostic $view
foreach ($expected in @('step=1', 'version', 'loading-PDF', 'worker', 'module-import',
                       'unexpected-token', 'API-error', 'render', '阅读笔记=1')) {
    if (!$note.Contains($expected)) { throw "Missing diagnosis $expected." }
}
if ($note -match 'test-secret|not-for-output|example.invalid|token=|返回目录|\\sample') {
    throw 'The log included untrusted text, a hidden control, a URL or a local path.'
}
Write-Host 'Synthetic diagnostics and failure shutdown checks passed.'
