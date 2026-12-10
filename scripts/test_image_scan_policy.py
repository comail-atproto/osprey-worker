import json
import subprocess
import unittest
from pathlib import Path


POLICY = Path(__file__).with_name("image-scan-policy.jq")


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
    def evaluate(self, report):
        return subprocess.run(
            ["jq", "-c", "-f", str(POLICY)],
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
