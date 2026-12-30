"""Compile the local rules and evaluate synthetic events in an in-memory database."""

import sqlite3
from pathlib import Path

from sigma.backends.sqlite.sqlite import sqliteBackend
from sigma.collection import SigmaCollection

ROOT = Path(__file__).parent


def matches(rule: str, events: list[dict[str, str]]) -> bool:
    rules = SigmaCollection.from_yaml((ROOT / f"{rule}.yml").read_text(encoding="utf-8"))
    (query,) = sqliteBackend().convert(rules)
    with sqlite3.connect(":memory:") as db:
        db.execute("""CREATE TABLE logs(timestamp, eventTime, eventSource, eventName, policyArn,
                   identityType, principalId, bucketName, errorCode, event, query)""")
        columns = [field[1] for field in db.execute("PRAGMA table_info(logs)")]
        db.executemany(
            "INSERT INTO logs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [tuple(row.get(key) for key in columns) for row in events],
        )
        return db.execute(query).fetchone() is not None


def check() -> None:
    admin = {
        "eventSource": "iam.amazonaws.com",
        "eventName": "AttachUserPolicy",
        "policyArn": "arn:aws:iam::aws:policy/AdministratorAccess",
    }
    for hour, expected in [("00:00", True), ("05:59", True), ("06:00", False), ("23:59", False)]:
        row = dict(admin, eventTime=f"2026-01-01T{hour}:00Z")
        assert matches("aws_iam_admin_outside_hours", [row]) == expected
        assert not matches("aws_iam_admin_outside_hours", [dict(row, policyArn="ReadOnlyAccess")])
    trail = {"eventSource": "cloudtrail.amazonaws.com", "eventName": "DeleteTrail"}
    assert matches("aws_cloudtrail_delete_attempt", [trail])
    assert matches("aws_cloudtrail_delete_attempt", [dict(trail, errorCode="AccessDenied")])
    assert not matches("aws_cloudtrail_delete_attempt", [dict(trail, eventName="DescribeTrails")])
    assert matches(
        "fleetsec_query_sql_indicators", [{"event": "http_request", "query": "q=UNION SELECT"}]
    )
    assert not matches(
        "fleetsec_query_sql_indicators", [{"event": "http_request", "query": "q=DEM101"}]
    )
    assert not matches(
        "fleetsec_query_sql_indicators", [{"event": "other", "query": "q=UNION SELECT"}]
    )
    base = {
        "eventSource": "s3.amazonaws.com",
        "eventName": "GetObject",
        "identityType": "IAMUser",
        "principalId": "A",
        "bucketName": "demo",
        "timestamp": "2026-01-01T00:00:00Z",
    }
    batch = [base] * 100
    assert not matches("aws_s3_bulk_object_reads", batch)
    assert matches(
        "aws_s3_bulk_object_reads", batch + [dict(base, timestamp="2026-01-01T00:04:59Z")]
    )
    for update in [
        {"principalId": "B"},
        {"bucketName": "other"},
        {"identityType": "AssumedRole"},
        {"timestamp": "2026-01-01T00:05:01Z"},
    ]:
        assert not matches("aws_s3_bulk_object_reads", batch + [dict(base, **update)])
    print("OK: 4 detections, 20 synthetic checks")


if __name__ == "__main__":
    check()
