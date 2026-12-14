#!/usr/bin/env bash
# Chạy AI Delivery Squad một lệnh: cài thư viện nếu thiếu, bật server + web, mở trình duyệt.
#   ./run.sh          tự chọn: .env có GITHUB_CLIENT_ID thì chạy thật, không thì chạy demo (giống bản demo trên Claude)
#   ./run.sh demo     chỉ web, dữ liệu giả trong trình duyệt (không cần server)
#   ./run.sh local    server + web, agent giả, không cần GitHub
#   ./run.sh real     server + web, đăng nhập GitHub, theo .env (ADS_RUNNER=claude thì gọi Claude thật)
# Ctrl+C để tắt hết.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"
PORT_API="${PORT_API:-8080}"
PORT_WEB="${PORT_WEB:-5173}"
URL="http://localhost:${PORT_WEB}"

say() { printf '\n\033[1;34m▶ %s\033[0m\n' "$*"; }
die() { printf '\n\033[1;31m✗ %s\033[0m\n' "$*"; exit 1; }

env_has() { [ -f .env ] && grep -Eq "^${1}=\"?[^\"[:space:]]+" .env; }

MODE="${1:-auto}"
if [ "$MODE" = "auto" ]; then
  if env_has GITHUB_CLIENT_ID; then MODE=real; else MODE=demo; fi
fi
case "$MODE" in demo|local|real) ;; *) die "Không hiểu chế độ '$MODE'. Dùng: demo | local | real";; esac

# ---------- kiểm công cụ
command -v node >/dev/null || die "Chưa có Node.js. Cài: brew install node (hoặc https://nodejs.org)"
command -v npm  >/dev/null || die "Chưa có npm (đi kèm Node.js)"
if [ "$MODE" != "demo" ]; then
  PY="$(command -v python3.12 || command -v python3.11 || command -v python3 || true)"
  [ -n "$PY" ] || die "Chưa có Python 3.11+. Cài: brew install python@3.12"
  "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
    || die "Cần Python 3.11+, đang có $("$PY" --version). Cài: brew install python@3.12"
  command -v git >/dev/null || die "Chưa có git. Cài: xcode-select --install"
fi

# ---------- cài thư viện nếu thiếu hoặc requirements đổi
if [ "$MODE" != "demo" ]; then
  if [ ! -x .venv/bin/python ]; then
    say "Tạo môi trường Python (.venv)"
    "$PY" -m venv .venv
  fi
  STAMP=.venv/.req-stamp
  if [ ! -f "$STAMP" ] || [ requirements.txt -nt "$STAMP" ]; then
    say "Cài thư viện Python"
    .venv/bin/pip install -q --upgrade pip
    .venv/bin/pip install -q -r requirements.txt
    touch "$STAMP"
  fi
fi
if [ ! -d web/node_modules ] || [ web/package.json -nt web/node_modules ]; then
  say "Cài thư viện web (npm install)"
  (cd web && npm install --no-audit --no-fund)
  touch web/node_modules
fi

# ---------- cổng đã bị chiếm?
port_busy() { lsof -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }
if port_busy "$PORT_WEB"; then die "Cổng $PORT_WEB đang bận (web cũ còn chạy?). Tắt nó hoặc đặt PORT_WEB=5174 ./run.sh"; fi
if [ "$MODE" != "demo" ] && port_busy "$PORT_API"; then
  die "Cổng $PORT_API đang bận (server cũ còn chạy?). Tắt nó hoặc đặt PORT_API=8081 ./run.sh"
fi

# ---------- chạy thật: kiểm trước
if [ "$MODE" = "real" ]; then
  [ -f .env ] || die "Chưa có .env. Chép .env.example thành .env rồi điền (xem README, mục B. Chạy thật)"
  say "Kiểm tra trước khi chạy (preflight)"
  set +e
  set -a; . ./.env; set +a
  .venv/bin/python -m src.engine preflight
  ok=$?
  set -e
  if [ $ok -ne 0 ]; then
    printf '\nCòn mục ✗ ở trên. Vẫn chạy tiếp? [y/N] '
    read -r ans
    [ "$ans" = "y" ] || [ "$ans" = "Y" ] || exit 1
  fi
fi

# ---------- bật
PIDS=()
cleanup() {
  printf '\nĐang tắt...\n'
  for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM HUP

if [ "$MODE" != "demo" ]; then
  say "Bật server ở http://localhost:$PORT_API (chế độ $MODE)"
  if [ "$MODE" = "local" ]; then
    # agent giả, không đăng nhập GitHub, không đụng repo thật
    ADS_AUTH=demo ADS_REAL_GITHUB=0 ADS_RUNNER="${ADS_RUNNER_LOCAL:-fake-happy}" \
      .venv/bin/python -m uvicorn server.app:app --port "$PORT_API" &
  else
    .venv/bin/python -m uvicorn server.app:app --port "$PORT_API" &
  fi
  PIDS+=($!)
  for _ in $(seq 1 60); do
    curl -s "http://localhost:$PORT_API/api/auth/config" >/dev/null 2>&1 && break
    kill -0 "${PIDS[0]}" 2>/dev/null || die "Server không khởi động được, xem lỗi ở trên"
    sleep 0.5
  done
fi

say "Bật web ở $URL"
if [ "$MODE" = "demo" ]; then
  (cd web && npm run dev:demo -- --port "$PORT_WEB" --strictPort) &
else
  (cd web && API_TARGET="http://localhost:$PORT_API" npm run dev -- --port "$PORT_WEB" --strictPort) &
fi
PIDS+=($!)
for _ in $(seq 1 60); do curl -s "$URL" >/dev/null 2>&1 && break; sleep 0.5; done

if command -v open >/dev/null; then open "$URL"; elif command -v xdg-open >/dev/null; then xdg-open "$URL" >/dev/null 2>&1 || true; fi
say "Đã chạy ($MODE). Mở $URL. Bấm Ctrl+C (hoặc đóng cửa sổ) để tắt."
wait
