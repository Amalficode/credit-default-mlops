param(
    [ValidateSet('staging','production')][string]$Environment = 'staging',
    [switch]$WithGpu
)
$ErrorActionPreference = 'Stop'
foreach ($name in 'TF_VAR_cloud_id','TF_VAR_folder_id','TF_VAR_project','TF_VAR_admin_cidr','STATE_BUCKET','AWS_ACCESS_KEY_ID','AWS_SECRET_ACCESS_KEY') {
    if (-not [Environment]::GetEnvironmentVariable($name)) { throw "Missing $name" }
}
if (-not ($env:YC_TOKEN -or $env:YC_SERVICE_ACCOUNT_KEY_FILE)) { throw 'Set YC_TOKEN or YC_SERVICE_ACCOUNT_KEY_FILE' }
$old = $env:TF_DATA_DIR
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $env:TF_DATA_DIR = Join-Path (Get-Location) ".terraform/$Environment"
    terraform init -input=false -reconfigure -lockfile=readonly "-backend-config=environments/$Environment/state.hcl" "-backend-config=bucket=$env:STATE_BUCKET"
    if ($LASTEXITCODE -ne 0) { throw 'init failed' }
    $gpu = $WithGpu.IsPresent.ToString().ToLowerInvariant()
    terraform plan -input=false "-var-file=environments/$Environment/profile.tfvars" "-var=enable_gpu=$gpu" "-out=$Environment.tfplan"
    if ($LASTEXITCODE -ne 0) { throw 'plan failed' }
} finally {
    $env:TF_DATA_DIR = $old
    Pop-Location
}
