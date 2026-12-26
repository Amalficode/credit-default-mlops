param([int]$Port=8080)
$ErrorActionPreference="Stop"
$base="http://127.0.0.1:$Port"
$cases=Invoke-RestMethod "$base/static/examples.json"
$health=Invoke-RestMethod "$base/api/health"
if ($health.status -ne 'ok' -or $health.features -ne 98) {throw 'Model health failed'}
$expected=@(0.15033355,0.17877841,0.74468)
$results = for ($i=0; $i -lt 3; $i++) {
    $payload = $cases[$i] | ConvertTo-Json -Compress
    $answer = Invoke-RestMethod -Uri "$base/api/predict" -Method Post -ContentType 'application/json' -Body $payload
    if ([Math]::Abs($answer.probability - $expected[$i]) -gt 0.00001) {throw "Mismatch in case $i"}
    $answer
}
$results | ConvertTo-Json | Set-Content -Path (Join-Path $PSScriptRoot '../reports/live_predictions.json') -Encoding UTF8
$results | Format-Table
Write-Output 'PASS: 3 examples matched'
