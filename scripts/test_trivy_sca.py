import unittest

from trivy_sca import evaluate


def sample(relationship: str = "direct") -> dict:
    return {
        "Target": "uv.lock",
        "Type": "uv",
        "Packages": [{"Name": "demo", "Version": "1", "Relationship": relationship}],
    }


def finding(score: float) -> dict:
    return {
        "PkgName": "demo",
        "InstalledVersion": "1",
        "VulnerabilityID": "TEST-1",
        "CVSS": {"source": {"V3Score": score}},
    }


class PolicyTests(unittest.TestCase):
    def test_clean(self) -> None:
        self.assertEqual(evaluate({"Results": [sample()]}), [])

    def test_thresholds(self) -> None:
        for relation, score, blocked in [
            ("direct", 7.9, False),
            ("direct", 8, True),
            ("indirect", 8.9, False),
            ("indirect", 9, True),
        ]:
            with self.subTest(relation=relation, score=score):
                result = sample(relation)
                result["Vulnerabilities"] = [finding(score)]
                self.assertEqual(bool(evaluate({"Results": [result]})), blocked)

    def test_highest_source(self) -> None:
        item = finding(6)
        item["CVSS"]["other"] = {"V3Score": 8}
        result = sample()
        result["Vulnerabilities"] = [item]
        self.assertTrue(evaluate({"Results": [result]}))

    def test_invalid_reports(self) -> None:
        for result in [
            [],
            [sample("unknown")],
            [sample("root")],
            [dict(sample(), Packages=[])],
            [dict(sample(), Target="other")],
            [dict(sample(), Vulnerabilities=None)],
        ]:
            with self.assertRaises(ValueError):
                evaluate({"Results": result})

    def test_incomplete_findings(self) -> None:
        for item in [finding(11), dict(finding(3), CVSS={}), dict(finding(4), PkgName="missing")]:
            with self.assertRaises(ValueError):
                evaluate({"Results": [dict(sample(), Vulnerabilities=[item])]})


if __name__ == "__main__":
    unittest.main()
