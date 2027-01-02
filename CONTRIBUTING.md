# Contributing

Open a pull request here for image packaging or dependency updates. Application changes belong in [upstream Osprey](https://github.com/roostorg/osprey).

## Checks

Run the local image build and smoke test in [README.md](README.md), plus:

```sh
shellcheck scripts/*.sh
actionlint .github/workflows/*.yml
python3 -B -m unittest scripts/test_image_ssh_keys.py scripts/test_image_scan_policy.py
bash scripts/test-publish.sh
bash scripts/test-auto-merge-dependabot.sh
bash scripts/test-upstream-recipe.sh
git diff --check
```

Pull requests run these checks, dependency review, a `linux/amd64` build, offline startup verification, SSH host-key layer scanning, and an OSV vulnerability scan (`worker-vulnerability-report-<commit>` retains the JSON report, scan log, scanner version, and archive checksum; scanner errors fail the build). Pushes to `source/**` run the same build checks without publishing.

### Image scan policy

The scan fails the build when a finding has a CVSS score of 9.0 or higher and OSV lists a fixed release for the installed version. Review all other findings in the retained report.

OSV Scanner can warn that it did not extract the `setuptools` wheel bundled with the base image's Python (`ensurepip`). The report does not cover the packages inside that wheel, so check them by hand when the base image changes.

`patches/dnspython-2.9.2.patch` fixes `GHSA-vvf4-9x63-8xvv`. Remove it when upstream Osprey locks `dnspython` 2.9.2 or later.

Dependabot proposes weekly updates for `upstream`, the Python base image, and GitHub Actions. Python stays on 3.11 to match upstream's entrypoint. Verified Dependabot PRs auto-merge once required checks pass, using the Conventional Commit PR title as the squash subject. All other PRs require maintainer approval.

## Releases

Reviewed commits on `main` publish when `ENABLE_OSPREY_GHCR_PUBLISHER=true` is set and the `release` environment restricts deployments to `main` (with GHCR linked, public, and Actions granted package write access).

CI exports the tested image archive, restores it in the publish job, reruns the smoke test, pushes `build-<commit>`, attests the digest with `GITHUB_TOKEN`, and uploads `worker-provenance-<commit>` (90-day retention) via `scripts/publish.sh` with upstream, patch, and effective lockfile hashes. Successful runs delete the temporary image archive; failed runs retain it for 1 day. Rerun all jobs to repeat a release. Clear `ENABLE_OSPREY_GHCR_PUBLISHER` to pause publishing, and pin an earlier digest to roll back.
