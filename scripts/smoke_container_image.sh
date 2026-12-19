#!/usr/bin/env bash
# Verify the actual runtime image, without exposing the server off localhost.
set -euo pipefail

image="${1:?Usage: bash scripts/smoke_container_image.sh IMAGE}"
container="$(docker run --detach --publish 127.0.0.1::8080 "$image")"
cleanup() {
  docker logs "$container" >&2 || true
  docker rm -f "$container" >/dev/null || true
}
trap cleanup EXIT

endpoint="$(docker port "$container" 8080/tcp)"
for attempt in $(seq 1 30); do
  if health="$(curl --fail --silent --show-error --max-time 2 "http://${endpoint}/health" 2>/dev/null)"; then
    python3 -c 'import json, sys; p=json.load(sys.stdin); assert p.get("status")=="healthy" and p.get("engine")=="solas", p' <<<"$health"
    test "$(docker exec "$container" id -un)" = solas
    echo "Verified Solas health and unprivileged runtime"
    exit 0
  fi
  test "$(docker inspect --format '{{.State.Running}}' "$container")" = true
  sleep 1
done
echo 'Solas container never became healthy' >&2
exit 1
