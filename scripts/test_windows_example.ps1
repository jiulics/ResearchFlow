# Static UIA snapshots only. No calls into a real desktop, installed app or browser.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'windows_webview_nodes.ps1')
. (Join-Path $PSScriptRoot 'windows_webview_example.ps1')

$events = [System.Collections.Generic.List[string]]::new()
function Show-ResearchFlowNode($Node) {
    $events.Add("reveal $($Node.Id)")
    $Node.Current.IsOffscreen = $false
}
function Invoke-ResearchFlowNode($Node) { $events.Add("invoke $($Node.Id)") }
function New-SampleControl($Kind, $Label, $Id) {
    $bounds = @{ Width = 420; Height = 225 }
    $current = @{ IsOffscreen = $false; BoundingRectangle = $bounds }
    return @{ Label = $Label; Kind = $Kind; Element = @{ Id = $Id; Current = $current } }
}
function New-SampleView($Text, $Label = '', $Kind = 'Link', $Step = 0, $Image = '') {
    $actions = @()
    $images = @()
    if ($Step) {
        $actions += New-SampleControl Link '科研绘图' 'rail'
        $actions += New-SampleControl Link "临时示例$Step/6" 'guide'
    }
    if ($Label) { $actions += New-SampleControl $Kind $Label $Label }
    if ($Step) { $actions += New-SampleControl Button '退出示例' 'exit' }
    if ($Image) { $images += New-SampleControl Image $Image 'illustration' }
    return @{ Text = $Text; Decimals = $Text; Actions = $actions; Images = $images; Pending = '' }
}
function Assert-SampleStep($Stage, $View, $Expected, $Event = '') {
    $events.Clear()
    $next = Step-ResearchFlowExample $View $Stage
    if ($next -ne $Expected -or ($events -join ',') -ne $Event) {
        throw "After $Stage, expected $Expected with '$Event'. Got $next with '$events', waiting for $($View.Pending)."
    }
}

# Exercise the real cache request and label normalization against a fake root, never the desktop root.
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
function New-SampleElement($Label, $Role, $Enabled) {
    return @{ Cached = @{ Name = $Label; IsEnabled = $Enabled; IsOffscreen = $false; ControlType = $Role } }
}
$role = [System.Windows.Automation.ControlType]
$fakeRoot = [pscustomobject]@{ Elements = @(
    (New-SampleElement 'PDF 第 1 页' $role::Image $true),
    (New-SampleElement '阅读笔记' $role::Hyperlink $true),
    (New-SampleElement '禁用' $role::Button $false),
    (New-SampleElement '临时示例 1 / 6' $role::Text $true),
    (New-SampleElement '退出示例' $role::Button $true)
) }
$fakeRoot | Add-Member -MemberType ScriptMethod -Name FindAll -Value { $this.Elements }
$snapshot = Get-ResearchFlowExampleView $fakeRoot
if ($snapshot.Actions.Count -ne 2 -or $snapshot.Actions[0].Kind -ne 'Link' -or
    $snapshot.Images[0].Label -ne 'PDF第1页' -or !$snapshot.Text.Contains('临时示例1/6')) {
    throw 'The fake accessibility tree was not classified correctly.'
}

$workspace = New-SampleView '0.7030 0.5916' '工作台'
Assert-SampleStep Workspace $workspace Overview 'invoke 工作台'
Assert-SampleStep Overview (New-SampleView '' '体验完整项目') StartExample 'invoke 体验完整项目'
$start = New-SampleView '果园目标检测·合成案例' '打开临时工作区' Button
Assert-SampleStep StartExample $start Guide 'invoke 打开临时工作区'
$guide = New-SampleView '临时示例 退出示例 选择要体验的环节' '从论文开始'
Assert-SampleStep Guide $guide Reader 'invoke 从论文开始'
$condition = 'Bothrunsusethesamevalidationsplitandtrainingseed.'
$reader = New-SampleView "对照翻译 PDF#1·第1页 $condition 校订第6段" '阅读笔记' Link 1
Assert-SampleStep Reader $reader Reader
$reader.Images += New-SampleControl Image 'PDF第1页' 'sheet'
$reader.Images[0].Element.Current.IsOffscreen = $true
Assert-SampleStep Reader $reader Reader 'reveal sheet'
Assert-SampleStep Reader $reader Note 'invoke 阅读笔记'

$note = '对照实验前先核对哪些条件？'
Assert-SampleStep Note (New-SampleView "$note Markdown正文 版本历史·v1" '预览' Button) NotePreview 'invoke 预览'
$body = "$note $condition 复现笔记 相同的验证集划分和训练种子 先核对验证集和种子，再比较曲线"
$preview = New-SampleView "$body Markdown正文" '实验对比' Link 2
Assert-SampleStep NotePreview $preview NotePreview
$preview.Text = $body
Assert-SampleStep NotePreview $preview Compare 'invoke 实验对比'

$comparison = '训练曲线 Augment 0.7030 Baseline 0.5916 查看来源'
$compare = New-SampleView $comparison '科研绘图' Link 4
$compare.Actions += New-SampleControl Button 'Augment0.7030查看来源' 'augment'
$compare.Actions += New-SampleControl Button 'Baseline0.5916查看来源' 'baseline'
Assert-SampleStep Compare $compare Compare
$compare.Actions[1].Label = '临时示例3/6'
Assert-SampleStep Compare $compare SavedPlot 'invoke 科研绘图'

$label = '验证集指标随训练轮次的变化'
$versions = New-SampleView ('保存与版本 ' + $label + '·v1 原图PNG') '打开此版本' Button
Assert-SampleStep SavedPlot $versions SavedPlot
$versions.Images += New-SampleControl Image ($label + '第1版') 'version'
Assert-SampleStep SavedPlot $versions Plot 'invoke 打开此版本'
$plot = New-SampleView '各系列最后有效轮次 6.4×3in 150DPI 960×450px 0.7264 0.6098' '核对差值' Link 4
Assert-SampleStep Plot $plot Plot
$plot.Actions += New-SampleControl Button '查看图表来源' 'plot'
Assert-SampleStep Plot $plot Analysis 'invoke 核对差值'
$analysis = New-SampleView '最终轮差值 0.1165 第100轮 记录101 位置2 Augment 0.7264 Baseline 0.6098' '导出报告' Link 5
$analysis.Actions += New-SampleControl Button 'Augment0.6098' 'augment'
$analysis.Actions += New-SampleControl Button 'Baseline0.7264' 'baseline'
$analysis.Text = $analysis.Text.Replace('0.1165', '0.1166')
$analysis.Decimals = $analysis.Text
Assert-SampleStep Analysis $analysis Analysis
$analysis.Actions[-2].Label = 'Augment0.7264'
$analysis.Actions[-1].Label = 'Baseline0.6098'
$analysis.Decimals = $analysis.Text.Replace('0.1166', '0.11667')
Assert-SampleStep Analysis $analysis Analysis
$analysis.Decimals = $analysis.Text
Assert-SampleStep Analysis $analysis Report 'invoke 导出报告'

$report = '果园目标检测·实验简报'
Assert-SampleStep Report (New-SampleView "$report Markdown正文 版本历史·v1" '预览' Button) ReportPreview 'invoke 预览'
$result = "$report 第100轮的验证结果 0.1166 CSV行 CSV列 0.7264 0.6098 评估条件与训练曲线 保存并导出 临时示例6/6 返回目录"
$final = New-SampleView $result '保存并导出' Button
Assert-SampleStep ReportPreview $final ReportPreview
$final.Images += New-SampleControl Image ('图1' + $label + '·v1') 'figure'
$final.Images[0].Element.Current.BoundingRectangle.Height = 0
Assert-SampleStep ReportPreview $final ReportPreview
$final.Images[0].Element.Current.BoundingRectangle.Height = 180
Assert-SampleStep ReportPreview $final Verified
Write-Host 'Synthetic sample navigation, document previews, plot size and numeric checks passed.'

& (Join-Path $PSScriptRoot 'test_windows_webview_failure.ps1')
