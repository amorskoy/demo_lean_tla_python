#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TLA_DIR="$(cd "${SCRIPT_DIR}/../tla" && pwd)"
DEPS_JAR="$(cd "${SCRIPT_DIR}/.." && pwd)/deps/tla2tools.jar"

TLA_JAR="${TLA2TOOLS_JAR:-}"
if [[ -z "${TLA_JAR}" ]]; then
  for candidate in \
    "${DEPS_JAR}" \
    "${HOME}/tla2tools.jar" \
    "/opt/tla/tla2tools.jar" \
    "/usr/local/lib/tla2tools.jar" \
    "/usr/share/java/tla2tools.jar"
  do
    if [[ -f "${candidate}" ]]; then
      TLA_JAR="${candidate}"
      break
    fi
  done
fi

if [[ -z "${TLA_JAR}" || ! -f "${TLA_JAR}" ]]; then
  echo "Error: tla2tools.jar not found." >&2
  echo "Download it from https://github.com/tlaplus/tlaplus/releases and set TLA2TOOLS_JAR=/path/to/tla2tools.jar" >&2
  exit 1
fi

if ! command -v java >/dev/null 2>&1; then
  echo "Error: 'java' is required to run TLC." >&2
  exit 1
fi

echo "Running TLC model checker on ${TLA_DIR}/MCSystem.tla ..."
cd "${TLA_DIR}"
java -XX:+UseParallelGC -cp "${TLA_JAR}" tlc2.TLC -workers auto -config MCSystem.cfg MCSystem.tla
