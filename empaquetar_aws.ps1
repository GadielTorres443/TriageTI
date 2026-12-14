# Compila el frontend React + TypeScript + MUI v7 (Vite) y genera los dos paquetes ZIP
# listos para subir a AWS Lambda y AWS Amplify.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$DistDir = Join-Path $Root "dist"
$FrontendDir = Join-Path $Root "frontend"
$FrontendBuildDir = Join-Path $FrontendDir "dist"

Write-Host "Compilando frontend (TanStack Router + TypeScript + Vite)..." -ForegroundColor Cyan
Push-Location $FrontendDir
try {
    npm run build
    if ($LASTEXITCODE -ne 0) {
        throw "Error al compilar el frontend."
    }
} finally {
    Pop-Location
}

if (Test-Path $DistDir) {
    Remove-Item -Recurse -Force $DistDir
}
New-Item -ItemType Directory -Path $DistDir | Out-Null

$LambdaZip = Join-Path $DistDir "lambda_backend.zip"
$AmplifyZip = Join-Path $DistDir "amplify_frontend.zip"

Compress-Archive -Path @(
    (Join-Path $Root "backend\lambda_function.py"),
    (Join-Path $Root "backend\rules_engine.py"),
    (Join-Path $Root "backend\bedrock_client.py"),
    (Join-Path $Root "backend\guardrails.py"),
    (Join-Path $Root "backend\incidentes.py"),
    (Join-Path $Root "backend\nivel_pro.py")
) -DestinationPath $LambdaZip -Force

Compress-Archive -Path (Join-Path $FrontendBuildDir "*") -DestinationPath $AmplifyZip -Force

Write-Host ""
Write-Host "Paquetes generados correctamente en /dist:" -ForegroundColor Green
Write-Host "  1. Backend Lambda : $LambdaZip"
Write-Host "  2. Web Amplify    : $AmplifyZip"
Write-Host ""
