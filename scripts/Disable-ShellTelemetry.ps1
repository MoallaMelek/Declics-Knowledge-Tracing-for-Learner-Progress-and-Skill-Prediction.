# Verification helper: disable the current PowerShell Application Insights client
# and opt out in children. Fails closed if an existing client cannot be disabled.
$env:POWERSHELL_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:OTEL_SDK_DISABLED = 'true'
$env:DO_NOT_TRACK = '1'
$taskTelemetry = [System.Management.Automation.PSObject].Assembly.GetType('Microsoft.PowerShell.Telemetry.ApplicationInsightsTelemetry')
if ($taskTelemetry) {
    $taskProperty = $taskTelemetry.GetProperty('s_telemetryClient', [Reflection.BindingFlags]'Static,NonPublic')
    if (-not $taskProperty) { throw 'Cannot verify shell telemetry opt-out; no verification command started.' }
    $taskTelemetryClient = $taskProperty.GetValue($null)
    if ($taskTelemetryClient) {
        $taskTelemetryClient.TelemetryConfiguration.DisableTelemetry = $true
        if (-not $taskTelemetryClient.TelemetryConfiguration.DisableTelemetry) { throw 'Shell telemetry remains enabled.' }
    }
}
