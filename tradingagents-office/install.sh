#!/usr/bin/env bash
# AI 리서치 사무실 설치 (macOS · Linux). 이 폴더 안에서:  bash install.sh
# 필요: git, Node 22 이상. 키는 묻지 않습니다.
set -euo pipefail
cd "$(dirname "$0")"
VERSION=v1.0.2   # 이 사무실로 확인한 TradingAgents 버전
for c in git node npm; do command -v $c >/dev/null || { echo "필요한 프로그램이 없어요: $c"; exit 1; }; done
[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 22 ] || { echo "Node 22 이상이 필요해요: https://nodejs.org"; exit 1; }

echo "1/2 TradingAgents 받기"
[ -d TradingAgents ] || git -c advice.detachedHead=false clone -q --depth 1 --branch $VERSION https://github.com/TauricResearch/TradingAgents TradingAgents
echo "2/2 실행에 필요한 패키지"
(cd TradingAgents && npm ci --ignore-scripts --no-audit --no-fund && node node_modules/bun/install.js)
[ -f .env ] || cp .env.example .env
v=$(TradingAgents/node_modules/bun/bin/bun.exe TradingAgents/src/cli/main.tsx --version)
echo
echo "설치가 끝났어요 (TradingAgents $v). 이제 실행해 보세요:  node server.mjs"
