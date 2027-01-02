# Osprey worker image

`linux/amd64` container images for the [Osprey rule-evaluation worker](https://github.com/roostorg/osprey), built with dependencies preinstalled for offline startup.

## Use the image

Images publish to `ghcr.io/comail-atproto/osprey-worker` with `build-<commit>` tags. Pick a version from the [package page](https://github.com/orgs/comail-atproto/packages/container/package/osprey-worker) and pin its `sha256` digest in deployment configs.

Configure rules and upstream connections using the [Osprey docs](https://github.com/roostorg/osprey#readme), and see [kafka-auth.md](kafka-auth.md) for SASL settings. The image smoke test verifies offline CLI startup; run your own rule and service integration checks before upgrading.

## Build locally

Requires Docker Engine with Buildx:

```sh
git clone --recurse-submodules https://github.com/comail-atproto/osprey-worker.git
cd osprey-worker
export BUILD_REVISION="$(git rev-parse HEAD)"
export UPSTREAM_REVISION="$(git -C upstream rev-parse HEAD)"
export IMAGE=osprey-worker:local
export UPSTREAM_DOCKERFILE="$(cat upstream/osprey_worker/Dockerfile)"
docker buildx bake --load worker
bash scripts/smoke-test.sh "$IMAGE"
```

`scripts/smoke-test.sh` checks image architecture, source revisions, applied patches, lockfile hash, installed `kafka-python` and `dnspython` versions, and offline worker CLI startup.

## Build layout

- `upstream/`: pinned Osprey Git submodule.
- `Dockerfile.python`: digest-pinned Python 3.11 base image (`UV_NO_DEV=true`).
- `docker-bake.hcl`: replaces upstream's `ssh` server install with `openssh-client` and fails if that install line changes.
- `Dockerfile`: applies the Kafka and `dnspython` patches, installs the Kafka auth adapter, runs its unit tests, purges build compilers, and sets `UV_OFFLINE=true`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for CI checks, Dependabot rules, and release provenance.

## License

Packaging is licensed under [Apache-2.0](LICENSE). The `upstream/` submodule carries Osprey's copyright and Apache-2.0 license.
