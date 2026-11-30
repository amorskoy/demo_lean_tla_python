#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LEAN_DIR="$(cd "${SCRIPT_DIR}/../lean" && pwd)"

if ! command -v lake >/dev/null 2>&1; then
  echo "Error: 'lake' (Lean 4 build tool) is not installed or not on PATH." >&2
  echo "Install Lean 4 via elan: https://leanprover-community.github.io/get_started.html" >&2
  exit 1
fi

echo "Building Lean 4 proofs in ${LEAN_DIR} ..."
cd "${LEAN_DIR}"
lake -v build
echo ""
lake exe lean-tla-demo
echo "All Lean 4 proofs verified successfully."
