import unittest
from unittest.mock import patch

import zap_issues

BOT = "github-actions[bot]"


def alert(ref="10038-1", risk="2", uri="http://api:8000/docs"):
    return {
        "alertRef": ref,
        "riskcode": risk,
        "name": "CSP Header Not Set",
        "cweid": "693",
        "count": "1",
        "instances": [{"method": "GET", "uri": uri, "param": ""}],
    }


def report(*alerts):
    return {"site": [{"@host": "api", "alerts": list(alerts)}]}


class FakeGitHub:
    def __init__(self, issues=(), labels=()):
        self.issues, self.labels, self.posts = list(issues), list(labels), []

    def __call__(self, route, body=None, *, pages=False):
        if body is not None:
            self.posts.append((route, body))
            return {"number": 40 + len(self.posts)}
        return self.issues if route.startswith("issues") else self.labels


def existing(ref="10038-1", login=BOT):
    return {"number": 7, "user": {"login": login}, "body": zap_issues.marker(ref)}


class IssuesTest(unittest.TestCase):
    def publish(self, github, *alerts):
        with patch.object(zap_issues, "api", github):
            return zap_issues.publish(report(*alerts), "abc123", "https://example.com/run")

    def test_medium_creates_a_labelled_issue(self):
        github = FakeGitHub()
        self.publish(github, alert())
        self.assertEqual([route for route, _ in github.posts], ["labels", "issues"])
        self.assertEqual(github.posts[0][1]["name"], "security/medium")
        self.assertEqual(github.posts[1][1]["labels"], ["security/medium"])
        self.assertIn("abc123", github.posts[1][1]["body"])

    def test_other_levels_do_not_create_issues(self):
        github = FakeGitHub()
        self.publish(github, alert(risk="3"), alert(risk="1"), alert(risk="0"))
        self.assertEqual(github.posts, [])

    def test_open_issue_is_not_repeated(self):
        github = FakeGitHub([existing()], [{"name": "security/medium"}])
        self.assertEqual(self.publish(github, alert()), [("10038-1", 7, False)])
        self.assertEqual(github.posts, [])

    def test_issue_forged_by_another_user_is_ignored(self):
        github = FakeGitHub([existing(login="someone")], [{"name": "security/medium"}])
        self.publish(github, alert())
        self.assertEqual(len(github.posts), 1)

    def test_similar_reference_is_a_different_finding(self):
        github = FakeGitHub([existing("10038-10")], [{"name": "security/medium"}])
        self.publish(github, alert("10038-1"))
        self.assertEqual(len(github.posts), 1)

    def test_scanned_urls_cannot_break_out_of_the_code_block(self):
        github = FakeGitHub()
        self.publish(github, alert(uri="http://api/```\n@someone"))
        body = github.posts[1][1]["body"]
        self.assertEqual(body.count("```"), 2)
        self.assertNotIn("\n@someone", body)


if __name__ == "__main__":
    unittest.main()
