# Each transition requires fresh evidence from the current page before invoking a named UIA control.
function Test-ResearchFlowEvidence($View, [string[]]$Parts) {
    foreach ($part in $Parts) {
        $found = $View.Text.Contains($part)
        if ($part -match '^0\.\d+$') {
            $found = $View.Decimals -match ('(?<!\d)' + [regex]::Escape($part) + '(?!\d)')
        }
        if (!$found) {
            $View.Pending = "text '$part'"
            return $false
        }
    }
    return $true
}

function Test-ResearchFlowNumbers($View, [string]$Augment, [string]$Baseline) {
    $expected = @{ Augment = $Augment; Baseline = $Baseline }
    foreach ($item in $View.Actions) {
        if ($item.Kind -ne 'Button') { continue }
        foreach ($name in @($expected.Keys)) {
            $pattern = [regex]::Escape($expected[$name]) + '(?!\d)'
            if ($item.Label.Contains($name) -and $item.Label -match $pattern) {
                $expected.Remove($name)
                break
            }
        }
    }
    if (!$expected.Count) { return $true }
    $View.Pending = 'matching value cards for ' + ($expected.Keys -join ', ')
    return $false
}

function Invoke-ResearchFlowExampleAction($View, [string]$Kind, [string]$Label, [int]$Step = 0) {
    $View.Pending = "$Kind '$Label' at guide step $Step"
    $actions = $View.Actions
    for ($index = 0; $index -lt $actions.Count; $index++) {
        $item = $actions[$index]
        if ($item.Label -ne $Label -or $item.Kind -ne $Kind) { continue }
        if ($Step) {
            # The navigation rail also contains 科研绘图, but it omits the saved figure ID.
            if ($index -eq 0 -or $index + 1 -ge $actions.Count) { continue }
            $before = $actions[$index - 1]
            $after = $actions[$index + 1]
            if ($before.Kind -ne 'Link' -or $before.Label -ne "临时示例$Step/6" -or
                $after.Kind -ne 'Button' -or $after.Label -ne '退出示例') { continue }
        }
        Invoke-ResearchFlowNode $item.Element
        return $true
    }
    return $false
}

function Step-ResearchFlowExample($View, [string]$Stage) {
    $plot = '验证集指标随训练轮次的变化'
    $condition = 'Bothrunsusethesamevalidationsplitandtrainingseed.'
    $note = '对照实验前先核对哪些条件？'
    $report = '果园目标检测·实验简报'
    $values = @('0.7264', '0.6098')
    $editing = $View.Text.Contains('Markdown正文')
    switch ($Stage) {
        'Workspace' {
            if ((Test-ResearchFlowEvidence $View @('0.7030', '0.5916')) -and
                (Invoke-ResearchFlowExampleAction $View Link '工作台')) { return 'Overview' }
        }
        'Overview' {
            if (Invoke-ResearchFlowExampleAction $View Link '体验完整项目') { return 'StartExample' }
        }
        'StartExample' {
            if ($View.Text.Contains('果园目标检测·合成案例') -and
                (Invoke-ResearchFlowExampleAction $View Button '打开临时工作区')) { return 'Guide' }
        }
        'Guide' {
            if ((Test-ResearchFlowEvidence $View @('临时示例', '退出示例', '选择要体验的环节')) -and
                (Invoke-ResearchFlowExampleAction $View Link '从论文开始')) { return 'Reader' }
        }
        'Reader' {
            $parts = @('对照翻译', 'PDF#1·第1页', $condition, '校订第')
            if ((Test-ResearchFlowEvidence $View $parts) -and
                (Test-ResearchFlowGraphic $View 'PDF第1页') -and
                (Invoke-ResearchFlowExampleAction $View Link '阅读笔记' 1)) { return 'Note' }
        }
        'Note' {
            if ($editing -and (Test-ResearchFlowEvidence $View @($note, '版本历史·v1')) -and
                (Invoke-ResearchFlowExampleAction $View Button '预览')) { return 'NotePreview' }
        }
        'NotePreview' {
            $parts = @($note, $condition, '复现笔记', '相同的验证集划分和训练种子', '先核对验证集和种子，再比较曲线')
            if (!$editing -and (Test-ResearchFlowEvidence $View $parts) -and
                (Invoke-ResearchFlowExampleAction $View Link '实验对比' 2)) { return 'Compare' }
        }
        'Compare' {
            $parts = @('训练曲线', 'Augment', 'Baseline', '0.7030', '0.5916', '查看来源')
            if ((Test-ResearchFlowEvidence $View $parts) -and
                (Test-ResearchFlowNumbers $View '0.7030' '0.5916') -and
                (Invoke-ResearchFlowExampleAction $View Link '科研绘图' 3)) { return 'SavedPlot' }
        }
        'SavedPlot' {
            if ((Test-ResearchFlowEvidence $View @('保存与版本', ($plot + '·v1'), '原图PNG')) -and
                (Test-ResearchFlowGraphic $View ($plot + '第1版')) -and
                (Invoke-ResearchFlowExampleAction $View Button '打开此版本')) { return 'Plot' }
        }
        'Plot' {
            $parts = $values + @('各系列最后有效轮次', '6.4×3in', '150DPI', '960×450px')
            if ((Test-ResearchFlowEvidence $View $parts) -and
                (Test-ResearchFlowGraphic $View '查看图表来源' -Probe) -and
                (Invoke-ResearchFlowExampleAction $View Link '核对差值' 4)) { return 'Analysis' }
        }
        'Analysis' {
            $parts = $values + @('最终轮差值', '0.1166', '第100轮', '记录101', '位置2', 'Augment', 'Baseline')
            if ((Test-ResearchFlowEvidence $View $parts) -and
                (Test-ResearchFlowNumbers $View '0.7264' '0.6098') -and
                (Invoke-ResearchFlowExampleAction $View Link '导出报告' 5)) { return 'Report' }
        }
        'Report' {
            if ($editing -and (Test-ResearchFlowEvidence $View @($report, '版本历史·v1')) -and
                (Invoke-ResearchFlowExampleAction $View Button '预览')) { return 'ReportPreview' }
        }
        'ReportPreview' {
            $parts = $values + @($report, '第100轮的验证结果', '0.1166', 'CSV行', 'CSV列',
                '评估条件与训练曲线', '保存并导出', '临时示例6/6', '返回目录')
            if (!$editing -and (Test-ResearchFlowEvidence $View $parts) -and
                (Test-ResearchFlowGraphic $View ('图1' + $plot + '·v1'))) { return 'Verified' }
        }
        default { throw "Unexpected example stage $Stage." }
    }
    return $Stage
}
