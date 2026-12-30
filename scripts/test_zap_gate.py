import json
import unittest

from zap_gate import coverage, severities

BEARER = [{"HTTPBearer": []}]
SPEC = {
    "openapi": "3.1.0",
    "info": {"version": "0.1.0"},
    "paths": {
        "/health": {"get": {}},
        "/drivers": {"get": {"security": BEARER}, "post": {"security": BEARER}},
        "/drivers/{id}": {"parameters": [], "get": {"security": BEARER}},
        "/export": {"get": {"security": [{"APIKeyHeader": []}]}},
    },
}


def line(method, route, status=200, user=5, ip="172.18.0.4"):
    return json.dumps(
        {
            "event": "http_request",
            "method": method,
            "route": route,
            "status": status,
            "user_id": user,
            "client_ip": ip,
        }
    )


def report(*risks, host="api"):
    alerts = [{"riskcode": str(risk), "name": "x"} for risk in risks]
    return {"site": [{"@host": host, "alerts": alerts}]}


class CoverageTest(unittest.TestCase):
    def test_counts_operations_and_not_paths(self):
        log = [line("GET", "/health", user=None), line("GET", "/drivers"), line("GET", "/drivers")]
        result = coverage(SPEC, log)
        self.assertEqual((result["covered"], result["total"], result["percent"]), (2, 5, 40.0))

    def test_exact_threshold_passes_and_less_fails(self):
        log = [line("GET", "/health"), line("GET", "/drivers"), line("POST", "/drivers", 201)]
        self.assertFalse(coverage(SPEC, log)["passed"])
        log.append(line("GET", "/drivers/{id}"))
        self.assertTrue(coverage(SPEC, log)["passed"])

    def test_rejected_requests_do_not_count(self):
        for status in (401, 403, 404, 422, 429, 500):
            self.assertEqual(coverage(SPEC, [line("GET", "/drivers", status)])["covered"], 0)

    def test_bearer_operations_need_an_authenticated_user(self):
        self.assertEqual(coverage(SPEC, [line("GET", "/drivers", user=None)])["covered"], 0)

    def test_requests_from_inside_the_container_do_not_count(self):
        self.assertEqual(coverage(SPEC, [line("GET", "/health", ip="127.0.0.1")])["covered"], 0)

    def test_routes_outside_the_contract_do_not_add(self):
        self.assertEqual(coverage(SPEC, [line("GET", "/docs"), "not json", ""])["covered"], 0)

    def test_empty_contract_is_an_error(self):
        with self.assertRaises(ValueError):
            coverage({"info": {}, "paths": {}}, [])


class SeverityTest(unittest.TestCase):
    def test_counts_each_level(self):
        found = severities(report(3, 2, 2, 1, 0))
        self.assertEqual(found, {"HIGH": 1, "MEDIUM": 2, "LOW": 1, "INFO": 1})

    def test_clean_report_is_valid(self):
        self.assertEqual(severities(report())["HIGH"], 0)

    def test_incomplete_reports_are_errors(self):
        for bad in (
            {},
            {"site": []},
            report(host="other"),
            report(9),
            {"site": [{"@host": "api"}]},
        ):
            with self.subTest(bad=bad), self.assertRaises((ValueError, KeyError)):
                severities(bad)


if __name__ == "__main__":
    unittest.main()
