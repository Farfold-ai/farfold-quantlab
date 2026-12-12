# AI 리서치 사무실 설치 (Windows). 이 폴더 안에서:  powershell -ExecutionPolicy Bypass -File install.ps1
# 필요: git, Node 22 이상. 키는 묻지 않습니다.
Set-Location $PSScriptRoot
$Version = 'v1.0.2'   # 이 사무실로 확인한 TradingAgents 버전
function Stop-Install($msg) { Write-Host $msg -ForegroundColor Yellow; exit 1 }
foreach ($c in 'git', 'node', 'npm') { if (-not (Get-Command $c -ErrorAction SilentlyContinue)) { Stop-Install "필요한 프로그램이 없어요: $c" } }
if ([int](node -p "process.versions.node.split('.')[0]") -lt 22) { Stop-Install 'Node 22 이상이 필요해요: https://nodejs.org' }

Write-Host '1/2 TradingAgents 받기'
if (-not (Test-Path TradingAgents)) {
  git -c advice.detachedHead=false clone -q --depth 1 --branch $Version https://github.com/TauricResearch/TradingAgents TradingAgents
  if ($LASTEXITCODE -ne 0) { Stop-Install 'TradingAgents를 받지 못했어요. 인터넷 연결을 확인하고 다시 실행해 주세요.' }
}
Write-Host '2/2 실행에 필요한 패키지'
Set-Location TradingAgents
cmd /c "npm ci --ignore-scripts --no-audit --no-fund"
if ($LASTEXITCODE -ne 0) { Stop-Install '패키지를 설치하지 못했어요. 다시 실행해 주세요.' }
node node_modules/bun/install.js
Set-Location ..
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$v = & TradingAgents\node_modules\bun\bin\bun.exe TradingAgents\src\cli\main.tsx --version
if ($LASTEXITCODE -ne 0) { Stop-Install 'TradingAgents가 실행되지 않아요. 위의 오류를 확인해 주세요.' }
Write-Host ''
Write-Host "설치가 끝났어요 (TradingAgents $v). 이제 실행해 보세요:  node server.mjs" -ForegroundColor Green
