# Inspect browser chrome only. Never descend into page documents.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type 'using System; using System.Runtime.InteropServices; public class ActiveWindow { [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); }'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
function Read-Address($window) {
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($window)
    $name = (Get-Process -Id $root.Current.ProcessId).ProcessName
    if ($name -notin @('chrome','msedge','brave','firefox')) { return '' }
    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    $queue = New-Object System.Collections.Queue
    $queue.Enqueue($root)
    $budget = 320
    while ($queue.Count) {
        $node = $queue.Dequeue()
        $kind = $node.Current.ControlType.ProgrammaticName
        if ($kind -eq 'ControlType.Document') { continue }
        if ($kind -eq 'ControlType.Edit') {
            $id = $node.Current.AutomationId
            $label = $node.Current.Name
            if ($id -match '^(urlbar-input|addressEditBox|omnibox.*)$' -or $label -match '(address and search|address bar|barra de ende|barra de pesquisa e (de )?endere|endere.o e (de )?pesquisa|search or enter address)') {
                if ($node.Current.HasKeyboardFocus) { return '' }
                $pattern = $node.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
                return $pattern.Current.Value
            }
            continue
        }
        $child = $walker.GetFirstChild($node)
        while ($null -ne $child -and $budget -gt 0) {
            if ($child.Current.ControlType.ProgrammaticName -ne 'ControlType.Document') { $queue.Enqueue($child) }
            $child = $walker.GetNextSibling($child)
            $budget--
        }
    }
    return ''
}
while ($true) {
    $value = ''
    try {
        $window = [ActiveWindow]::GetForegroundWindow()
        if ($window -ne [IntPtr]::Zero) { $value = Read-Address $window }
        if ($window -ne [ActiveWindow]::GetForegroundWindow()) { $value = '' }
    } catch { $value = '' }
    [Console]::WriteLine((ConvertTo-Json -Compress -InputObject ([string]$value)))
    Start-Sleep -Milliseconds 650
}
