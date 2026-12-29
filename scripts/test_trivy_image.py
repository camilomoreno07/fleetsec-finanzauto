import unittest

from trivy_image import check_bases, check_report


class ImageTests(unittest.TestCase):
    def test_internal_stages(self) -> None:
        check_bases("FROM python:3.13.18-slim-trixie AS base\nFROM base AS runtime")

    def test_reject_floating_bases(self) -> None:
        for image in (
            "python",
            "python:latest",
            "python:3",
            "python:3.13",
            "python:$TAG",
            "host:5000/python",
        ):
            with self.subTest(image=image), self.assertRaises(ValueError):
                check_bases(f"FROM python:3.13.18 AS base\nfrom {image} as runtime")

    def test_clean_and_high(self) -> None:
        for findings in ([], [{"Severity": "HIGH"}]):
            check_report(
                {
                    "ArtifactType": "container_image",
                    "Results": [
                        {
                            "Class": "os-pkgs",
                            "Packages": [{"Name": "demo"}],
                            "Vulnerabilities": findings,
                        }
                    ],
                }
            )

    def test_critical_in_any_package_class(self) -> None:
        for kind in ("os-pkgs", "lang-pkgs"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                check_report(
                    {
                        "ArtifactType": "container_image",
                        "Results": [
                            {"Class": "os-pkgs", "Packages": [{"Name": "demo"}]},
                            {"Class": kind, "Vulnerabilities": [{"Severity": "CRITICAL"}]},
                        ],
                    }
                )

    def test_invalid_report(self) -> None:
        for results in (
            [],
            [{}],
            [{"Class": "os-pkgs", "Packages": []}],
            [{"Class": "os-pkgs", "Packages": [{"Name": "demo"}], "Vulnerabilities": None}],
            [{"Class": "os-pkgs", "Packages": [{"Name": "demo"}], "Vulnerabilities": [{}]}],
        ):
            with self.subTest(results=results), self.assertRaises(ValueError):
                check_report({"ArtifactType": "container_image", "Results": results})


if __name__ == "__main__":
    unittest.main()
