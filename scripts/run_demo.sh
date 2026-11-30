#!/usr/bin/env bash
set -euo pipefail

SESSION_NAME="lean_tla_demo"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ "${1:-}" == "--stop" ]]; then
  if screen -list | grep -q "\.${SESSION_NAME}[[:space:]]"; then
    screen -S "${SESSION_NAME}" -X quit
    echo "Stopped screen session '${SESSION_NAME}'."
  else
    echo "No active screen session '${SESSION_NAME}'."
  fi
  rm -f "/tmp/${SESSION_NAME}.screenrc"
  exit 0
fi

if ! command -v screen >/dev/null 2>&1; then
  echo "Error: GNU 'screen' is not installed." >&2
  exit 1
fi

if [[ -x "${REPO_ROOT}/.venv/bin/python3" ]]; then
  PYTHON_BIN="${REPO_ROOT}/.venv/bin/python3"
else
  PYTHON_BIN="$(command -v python3)"
fi

if screen -list | grep -q "\.${SESSION_NAME}[[:space:]]"; then
  echo "Screen session '${SESSION_NAME}' is already running."
  echo "Attach with: screen -r ${SESSION_NAME}"
  echo "Or stop with: $0 --stop"
  exit 0
fi

SCREENRC_FILE="/tmp/${SESSION_NAME}.screenrc"

cat > "${SCREENRC_FILE}" <<EOF
startup_message off
defscrollback 5000
caption always "%{= kw}%-w%{= BW}%n %t%{-}%+w %-= %{= yk}Detach: Ctrl-a d | Stop: $0 --stop"

# Create all named service windows
chdir ${REPO_ROOT}
screen -t MS1 0 ${PYTHON_BIN} -m python.ms_server --server-id ms1 --port 8001 --error-rate 0.25 --delay 0.1
screen -t MS2 1 ${PYTHON_BIN} -m python.ms_server --server-id ms2 --port 8002 --error-rate 0.25 --delay 0.1
screen -t MS3 2 ${PYTHON_BIN} -m python.ms_server --server-id ms3 --port 8003 --error-rate 0.25 --delay 0.1
screen -t MC1 3 bash -c "sleep 0.5 && exec ${PYTHON_BIN} -m python.mc_coordinator --port 8000"
screen -t C1  4 bash -c "sleep 1.0 && exec ${PYTHON_BIN} -m python.client --client-id c1 --mc-url http://127.0.0.1:8000 --interval 1.5"
screen -t C2  5 bash -c "sleep 1.0 && exec ${PYTHON_BIN} -m python.client --client-id c2 --mc-url http://127.0.0.1:8000 --interval 1.5"

# Layout: 3 vertical regions (MS | MC | C)
select 0
split -v
focus right
split -v

# Middle column: MC1
select 3

# Right column: C1 (top), C2 (bottom)
focus right
select 4
split
focus down
select 5

# Left column: MS1 (top), MS2 (middle), MS3 (bottom)
focus left
focus left
select 0
split
focus down
select 1
split
focus down
select 2

# Focus MC1 by default
focus right
EOF

if [[ "${1:-}" == "--detached" ]]; then
  screen -dmS "${SESSION_NAME}" -c "${SCREENRC_FILE}"
  echo "Started detached screen session '${SESSION_NAME}'."
  echo "Attach with: screen -r ${SESSION_NAME}"
  echo "Stop with:   $0 --stop"
else
  exec screen -S "${SESSION_NAME}" -c "${SCREENRC_FILE}"
fi
