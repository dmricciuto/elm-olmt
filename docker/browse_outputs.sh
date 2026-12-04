#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_dir="$(cd "${script_dir}/.." && pwd)"
output_mount="${OLMT_OUTPUT:-elmoutput}"
image="${OLMT_DOCKER_IMAGE:-elmv3}"
port="${OLMT_BROWSER_PORT:-8765}"
container="${OLMT_BROWSER_CONTAINER:-olmt-output-browser}"

if [[ "${1:-}" == "--help" ]]; then
  echo "Browse plots and NetCDF files in the read-only Docker /output mount."
  echo "Usage: docker/browse_outputs.sh"
  echo "Overrides: OLMT_OUTPUT, OLMT_DOCKER_IMAGE, OLMT_BROWSER_PORT, OLMT_BROWSER_CONTAINER"
  echo "Stop with: docker stop ${container}"
  exit 0
fi

if docker ps --filter "name=^/${container}$" --format '{{.Names}}' | grep -Fxq "${container}"; then
  echo "Output browser is already running: http://localhost:${port}/"
  exit 0
fi

docker_args=(run --rm -d --name "${container}"
  -p "127.0.0.1:${port}:8765"
  -v "${output_mount}:/output:ro"
  -v "${repo_dir}:/app:ro")
if [[ -n "${OLMT_DOCKER_PLATFORM:-}" ]]; then
  docker_args+=(--platform "${OLMT_DOCKER_PLATFORM}")
fi

docker "${docker_args[@]}" "${image}" \
  python3 /app/tools/browse_outputs.py --root /output --host 0.0.0.0 --port 8765 >/dev/null
echo "Output browser: http://localhost:${port}/"
echo "Stop with: docker stop ${container}"
