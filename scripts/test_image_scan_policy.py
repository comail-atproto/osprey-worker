import json
import subprocess
import tempfile
import unittest
from pathlib import Path


POLICY = Path(__file__).with_name("image-scan-policy")


def advisory(score, fix_ecosystem=None):
    package = {"name": "example", "version": "1.0", "ecosystem": "Debian:13"}
    affected = []
    if fix_ecosystem:
        affected.append({
            "package": {"name": "example", "ecosystem": fix_ecosystem},
            "ranges": [{
                "type": "ECOSYSTEM",
                "events": [{"introduced": "0"}, {"fixed": "1.1"}],
            }],
        })
    return {
        "package": package,
        "groups": [{"ids": ["TEST-ALIAS", "TEST-1"], "max_severity": score}],
        "vulnerabilities": [
            {"id": "TEST-ALIAS"},
            {"id": "TEST-1", "affected": affected},
        ],
    }


class ImageScanPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_dir = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.policy = Path(build_dir) / "image-scan-policy"
        subprocess.run(
            ["go", "build", "-mod=readonly", "-o", str(cls.policy), "."],
            cwd=POLICY,
            check=True,
        )

    def evaluate(self, report):
        return subprocess.run(
            [str(self.policy)],
            input=json.dumps(report),
            text=True,
            capture_output=True,
            check=False,
        )

    def test_blocks_a_fixable_critical_advisory_at_the_threshold(self):
        result = self.evaluate({"results": [{"packages": [advisory("9.0", "Debian:13")]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        findings = json.loads(result.stdout)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["ids"], ["TEST-ALIAS", "TEST-1"])

    def test_retains_other_findings_for_review_without_blocking(self):
        packages = [
            advisory("8.9", "Debian:13"),
            advisory("9.8", "Debian:14"),
            advisory("9.8"),
            advisory(None, "Debian:13"),
        ]
        result = self.evaluate({"results": [{"packages": packages}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_matches_normalized_python_package_names(self):
        package = advisory("9.1", "PyPI")
        package["package"].update(name="some_package", ecosystem="PyPI")
        package["vulnerabilities"][1]["affected"][0]["package"]["name"] = "Some.Package"
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 1)

    def test_ignores_a_fix_before_the_installed_affected_range(self):
        package = advisory("9.8", "Debian:13")
        package["package"]["version"] = "2.0"
        events = package["vulnerabilities"][1]["affected"][0]["ranges"][0]["events"]
        events.append({"introduced": "2.0"})
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_repeated_introduced_events_do_not_hide_the_fix(self):
        package = advisory("9.8", "Debian:13")
        affected = package["vulnerabilities"][1]["affected"][0]
        affected["ranges"][0]["events"] = [
            {"introduced": "0"},
            {"introduced": "2.0"},
            {"fixed": "3.0"},
        ]
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 1)

    def test_uses_debian_version_order_and_matches_unsorted_events(self):
        package = advisory("9.8", "Debian:13")
        package["package"]["version"] = "1:1.0-1+deb13u9"
        affected = package["vulnerabilities"][1]["affected"][0]
        affected["ranges"][0]["events"] = [
            {"fixed": "1:1.0-1+deb13u10"},
            {"introduced": "1:1.0-1+deb13u8"},
        ]
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 1)

    def test_ignores_a_fix_for_an_affected_range_that_starts_later(self):
        package = advisory("9.8", "Debian:13")
        affected = package["vulnerabilities"][1]["affected"][0]
        affected["ranges"].append({
            "type": "ECOSYSTEM",
            "events": [{"introduced": "0"}, {"last_affected": "1.0"}],
        })
        affected["ranges"][0]["events"] = [{"introduced": "2.0"}, {"fixed": "2.1"}]
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_blocks_when_the_affected_package_has_a_critical_cvss_vector(self):
        package = advisory("", "Debian:13")
        affected = package["vulnerabilities"][1]["affected"][0]
        affected["severity"] = [{
            "type": "CVSS_V3",
            "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        }]
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([float(f["score"]) for f in json.loads(result.stdout)], [9.8])

    def test_ignores_package_severity_from_a_different_ecosystem(self):
        package = advisory("8.9", "Debian:13")
        package["vulnerabilities"][1]["affected"].append({
            "package": {"name": "example", "ecosystem": "Debian:14"},
            "severity": [{
                "type": "CVSS_V3",
                "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            }],
        })
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_uses_package_severity_only_for_the_installed_version(self):
        cases = [
            ([{"introduced": "2.0"}, {"fixed": "2.1"}], [], []),
            ([{"introduced": "0"}, {"last_affected": "0.9"}], [], []),
            ([{"introduced": "0"}, {"last_affected": "1.0"}], [], [9.8]),
            ([], ["2.0"], []),
            ([], ["1.0"], [9.8]),
        ]
        for events, versions, scores in cases:
            with self.subTest(events=events, versions=versions):
                package = advisory("", "Debian:13")
                package["vulnerabilities"][1]["affected"].append({
                    "package": {"name": "example", "ecosystem": "Debian:13"},
                    "ranges": [{"type": "ECOSYSTEM", "events": events}] if events else [],
                    "versions": versions,
                    "severity": [{
                        "type": "CVSS_V3",
                        "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
                    }],
                })
                result = self.evaluate({"results": [{"packages": [package]}]})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([finding["score"] for finding in json.loads(result.stdout)], scores)

    def test_git_commit_fix_does_not_block_a_python_package(self):
        package = advisory("9.8", "PyPI")
        package["package"]["ecosystem"] = "PyPI"
        ranges = package["vulnerabilities"][1]["affected"][0]["ranges"]
        ranges[0]["events"] = [{"introduced": "0"}, {"last_affected": "1.0"}]
        ranges.append({
            "type": "GIT",
            "repo": "https://example.com/example.git",
            "events": [{"introduced": "0"}, {"fixed": "a" * 40}],
        })
        result = self.evaluate({"results": [{"packages": [package]}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_clean_report_passes_and_missing_results_fail(self):
        self.assertEqual(self.evaluate({"results": None}).stdout.strip(), "[]")
        self.assertNotEqual(self.evaluate({}).returncode, 0)


if __name__ == "__main__":
    unittest.main()
