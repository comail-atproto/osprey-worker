# Osprey worker image

Container images for the [Osprey rule-evaluation worker](https://github.com/roostorg/osprey),
with dependencies installed at build time so startup works without package downloads.
The supported platform is `linux/amd64`.

## Use the image

Images are published to `ghcr.io/comail-atproto/osprey-worker` with a
`build-<commit>` tag. Choose a version from the
[package page](https://github.com/orgs/comail-atproto/packages/container/package/osprey-worker)
and pin its `sha256` digest in your deployment configuration.

Use the [upstream documentation](https://github.com/roostorg/osprey#readme)
to configure your rules and the services the worker connects to. The image
smoke test checks startup without a network. Test your own rules and service
connections before upgrading.

See [Configure Kafka authentication](kafka-auth.md) for the worker's Kafka settings.

## Build locally

Install Docker Engine with Buildx, then run:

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

The smoke test checks the architecture, source revisions, applied patch,
effective lockfile and installed Kafka library. It also starts the worker CLI
with networking disabled to catch missing dependencies.

## How it is built

- `upstream/` pins the original application source as a Git submodule.
- `Dockerfile.python` pins the Python base image by digest.
- `docker-bake.hcl` builds the pinned upstream recipe with the SSH client in place of the server package. It rejects unexpected changes to that install line.
- `Dockerfile` prepares the workspace packages, installs the Kafka adapter, and enables offline package resolution.

Dependabot proposes weekly updates to the source, base image and GitHub
Actions. Eligible Dependabot PRs can merge automatically after required checks
pass. The publish job restores the tested image and repeats the offline
startup check. Each release records its source revisions,
build inputs and a GitHub build attestation. Provenance records the original
upstream lock hash separately from the patch hash and effective image lock hash,
along with the installed kafka-python version.

See [CONTRIBUTING.md](CONTRIBUTING.md) for checks and release setup.

## License

This packaging is under [Apache-2.0](LICENSE). The pinned
[upstream source](upstream) includes Osprey's copyright and Apache-2.0 license.
