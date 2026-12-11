# Contributing

Open a pull request for changes to the build or its pinned dependencies.
Application changes belong in [upstream Osprey](https://github.com/roostorg/osprey).

## Checks

Run the build and smoke test in [README.md](README.md), plus:

```sh
shellcheck scripts/*.sh
actionlint .github/workflows/*.yml
bash scripts/test-publish.sh
bash scripts/test-auto-merge-dependabot.sh
python3 -B -m unittest scripts/test_image_ssh_keys.py scripts/test_image_scan_policy.py
git diff --check
```

The image scan tests need the Go version in `scripts/image-scan-policy/go.mod`.

Pull requests run these checks, dependency review and a native `linux/amd64`
image build with an offline startup test and an OSV scan of the exported image.
The `worker-vulnerability-report-<commit>` artifact contains the full report,
scan log, scanner version and image archive checksum. The scan blocks the
build if the scanner fails or if a finding scores at least 9.0 on CVSS and
OSV lists a fixed release for the installed version's affected range.
The gate uses advisory and package-level scores and matches fixes to the same
package and ecosystem, including the Debian release for Debian packages.
Review lower scores, unscored findings, extraction warnings, and critical
findings without a fixed release in the retained artifacts. That includes
findings with a Git commit as the only listed fix.

The [December 10 image scan](https://github.com/comail-atproto/osprey-worker/actions/runs/48479479483)
reported critical findings for Debian's curl, Cyrus SASL and glibc with no
fixed version listed for Debian 13. Check those against Debian's tracker
when updating the base image. The scan also found high-severity issues in
upstream Python dependencies including dnspython, ddtrace, Flask, Gunicorn,
Jinja2, and urllib3. Adopt fixes through the pinned upstream source. In
particular, the upstream lock still selects dnspython 2.9.0 and
[GHSA-vvf4-9x63-8xvv](https://github.com/advisories/GHSA-vvf4-9x63-8xvv)
is fixed in 2.9.2.

OSV could not extract the bundled `ensurepip` setuptools 79.0.1 wheel.
The separate review tracked in [#19](https://github.com/comail-atproto/osprey-worker/issues/19)
found all seven advisories from its 17 bundled distributions in the main
image report. Keep the warning visible and repeat the wheel inventory if
the Python base or the bundled wheel changes. Keep tracking the installed
setuptools copies and their vendored packages in the image report.

The startup test does not exercise rules, Kafka or PostgreSQL; deployments
need their own integration tests.
Pushes to `source/**` run the same build checks without publishing an image.

Worker images set `UV_NO_DEV=true` to exclude upstream's development dependency
group from installation and offline startup.

Dependabot opens weekly pull requests for the upstream submodule, Python base
and GitHub Actions. Python stays on 3.11 because upstream's entrypoint selects
that version; major or minor upgrades need a matching entrypoint change.
Dependabot pull requests merge automatically after the required checks pass.
Other pull requests still require maintainer approval.

Automated merges use the checked PR title as the squash commit subject. Keep
its Conventional Commit prefix so release notes can classify the update.

## Releases

Publication runs from reviewed commits on `main`. Maintainers must link the
GHCR package to this repository, grant its Actions workflows package write
access, make the package public, and configure the `release` environment to
accept only `main`. Set the repository variable
`ENABLE_OSPREY_GHCR_PUBLISHER=true` to enable publishing.

CI exports the tested image with a checksum. A fresh job restores it and
repeats the smoke test before pushing the `build-<commit>` tag and attesting
its digest. The workflow calls `scripts/publish.sh` to record the source and
build-input hashes in its `worker-provenance-<commit>` artifact.

After publication, attestation and provenance upload succeed, CI deletes only
that run's temporary image archive. Failed publications retain it for one day;
provenance remains available for 90 days and published images remain in GHCR.
Rerun all jobs to rebuild the handoff when repeating a successful publication.

Publishing uses the workflow's `GITHUB_TOKEN`. Disabling the repository variable
stops future publications. Existing images remain available; consumers can
select an earlier digest to undo an upgrade.
