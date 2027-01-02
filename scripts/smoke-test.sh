#!/usr/bin/env bash
set -euo pipefail

image=${1:?usage: smoke-test.sh IMAGE}
[[ "$(docker image inspect "$image" --format '{{.Architecture}} {{index .Config.Labels "org.opencontainers.image.revision"}} {{index .Config.Labels "upstream.revision"}}')" == "amd64 $(git rev-parse HEAD) $(git -C upstream rev-parse HEAD)" ]]

file_sha() { sha256sum "$1" | awk '{print $1}'; }
image_sha() { docker run --rm --network none --entrypoint sha256sum "$image" "$1" | awk '{print $1}'; }

temp_dir=$(mktemp -d)
trap 'rm -rf "$temp_dir"' EXIT
cp upstream/pyproject.toml upstream/uv.lock "$temp_dir/"
git -C "$temp_dir" apply "$PWD/patches/kafka-python-2.3.3.patch" "$PWD/patches/dnspython-2.9.2.patch"
[[ "$(image_sha /osprey/uv.lock)" == "$(file_sha "$temp_dir/uv.lock")" ]]
[[ "$(image_sha /usr/local/share/osprey-kafka.patch)" == "$(file_sha patches/kafka-python-2.3.3.patch)" ]]
[[ "$(docker run --rm --network none --entrypoint /osprey/.venv/bin/python "$image" -c 'import kafka; print(kafka.__version__)')" == 2.3.3 ]]
[[ "$(docker run --rm --network none --entrypoint /osprey/.venv/bin/python "$image" -c 'import dns; print(dns.__version__)')" == 2.9.2 ]]

docker run --rm --network none --cpus 1 --memory 512m --pids-limit 128 \
  --cap-drop ALL --security-opt no-new-privileges \
  --entrypoint uv "$image" \
  run python3.11 osprey_worker/src/osprey/worker/cli/sinks.py --help
