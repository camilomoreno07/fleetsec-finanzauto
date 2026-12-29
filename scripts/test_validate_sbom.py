import unittest

from validate_sbom import validate


class SbomTests(unittest.TestCase):
    def setUp(self) -> None:
        self.report = {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "components": [{"type": "library", "name": "demo"}],
        }

    def test_valid_inventory(self) -> None:
        self.assertEqual(validate(self.report), 1)

    def test_missing_fields(self) -> None:
        for key in self.report:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({k: v for k, v in self.report.items() if k != key})

    def test_wrong_format_or_version(self) -> None:
        for fields in ({"bomFormat": "SPDX"}, {"specVersion": " "}, {"specVersion": 1.6}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate({**self.report, **fields})

    def test_invalid_components(self) -> None:
        for items in (
            [],
            None,
            {},
            [None],
            [{"name": "demo"}],
            [{"type": "library", "name": " "}],
            [*self.report["components"], {}],
        ):
            with self.subTest(items=items), self.assertRaises(ValueError):
                validate({**self.report, "components": items})


if __name__ == "__main__":
    unittest.main()
