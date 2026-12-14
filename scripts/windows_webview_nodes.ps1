# The caller already checked the installed PID and resolved this application's top-level window.
function Get-ResearchFlowExampleView($Root) {
    # Read one cached snapshot per poll. In particular, do not read form values, URLs or cookies.
    $cache = [System.Windows.Automation.CacheRequest]::new()
    foreach ($property in @(
        [System.Windows.Automation.AutomationElement]::NameProperty,
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.AutomationElement]::IsOffscreenProperty,
        [System.Windows.Automation.AutomationElement]::IsEnabledProperty
    )) { $cache.Add($property) }
    $cache.Push()
    try {
        $nodes = $Root.FindAll(
            [System.Windows.Automation.TreeScope]::Descendants,
            [System.Windows.Automation.Condition]::TrueCondition
        )
    } finally {
        $cache.Pop()
    }
    $text = [System.Text.StringBuilder]::new()
    $surface = [System.Text.StringBuilder]::new()
    $decimals = [System.Text.StringBuilder]::new()
    $actions = [System.Collections.Generic.List[object]]::new()
    $images = [System.Collections.Generic.List[object]]::new()
    foreach ($node in $nodes) {
        $current = $node.Cached
        $label = [string]$current.Name -replace '\s+', ''
        if (!$label) { continue }
        [void]$text.Append($label)
        if (!$current.IsOffscreen) { [void]$surface.Append($label) }
        if ($label.Contains('0.')) { [void]$decimals.AppendLine($current.Name) }
        if ($current.ControlType -eq [System.Windows.Automation.ControlType]::Image) {
            $images.Add(@{ Element = $node; Label = $label })
        } elseif ($current.IsEnabled) {
            if ($current.ControlType -eq [System.Windows.Automation.ControlType]::Hyperlink) {
                $actions.Add(@{ Element = $node; Label = $label; Kind = 'Link'; Visible = !$current.IsOffscreen })
            } elseif ($current.ControlType -eq [System.Windows.Automation.ControlType]::Button) {
                $actions.Add(@{ Element = $node; Label = $label; Kind = 'Button' })
            }
        }
    }
    return @{
        Text = $text.ToString(); Surface = $surface.ToString(); Decimals = $decimals.ToString()
        Actions = $actions; Images = $images; Count = $nodes.Count; Pending = 'editor state'
    }
}

function Show-ResearchFlowNode($Node) {
    $scroll = $null
    if ($Node.TryGetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern, [ref]$scroll)) {
        $scroll.ScrollIntoView()
    }
}

function Invoke-ResearchFlowNode($Node) {
    if ($Node.Current.IsOffscreen) { Show-ResearchFlowNode $Node }
    $invoke = $Node.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
    $invoke.Invoke()
}

function Test-ResearchFlowGraphic($View, [string]$Label, [switch]$Probe) {
    # A missing preview must not pass just because the editor still displays its caption.
    $View.Pending = "image '$Label' with visible bounds"
    $items = if ($Probe) { $View.Actions } else { $View.Images }
    foreach ($item in $items) {
        if ($item.Label -ne $Label -or ($Probe -and $item.Kind -ne 'Button')) { continue }
        $current = $item.Element.Current
        if ($current.IsOffscreen) {
            Show-ResearchFlowNode $item.Element
            return $false
        }
        $box = $current.BoundingRectangle
        return $box.Width -gt 120 -and $box.Height -gt 60
    }
    return $false
}
