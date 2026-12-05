from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

FAKE = {
    "sources": [{"doc": "police.txt", "kind": "police_report", "authority": 5},
                {"doc": "form.txt", "kind": "claimant_statement", "authority": 1}],
    "facts": [
        {"topic": "damage", "value": "14,000", "doc": "form.txt", "quote": "damage is 14,000", "supports": "NEUTRAL", "strength": 3},
        {"topic": "damage", "value": "6,200", "doc": "police.txt", "quote": "damage is 6,200", "supports": "APPROVE", "strength": 4},
        {"topic": "fault", "value": "other driver", "doc": "police.txt", "quote": "other driver admitted fault", "supports": "APPROVE", "strength": 5},
    ],
    "policy_rules": [], "missing": [],
}


class ApiTests(TestCase):
    def upload(self):
        return self.client.post("/api/claims/", {
            "claim_id": "T-1", "title": "test",
            "files": [SimpleUploadedFile("form.txt", b"my damage is 14,000"),
                      SimpleUploadedFile("police.txt", b"damage is 6,200 and other driver admitted fault")],
        })

    def test_create_list_detail(self):
        r = self.upload()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(r.json()["documents"]), 2)
        self.assertEqual(len(self.client.get("/api/claims/").json()), 1)
        self.assertEqual(self.client.get("/api/claims/T-1/").json()["latest"], None)

    @patch("audit.extract.extract", return_value=FAKE)
    def test_analyze_and_chain(self, _):
        self.upload()
        r = self.client.post("/api/claims/T-1/analyze/")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["latest"]["decision"], "APPROVE")
        self.assertEqual(len(body["latest"]["trace"]["conflicts"]), 1)
        self.assertTrue(body["latest"]["trace"]["graph"]["nodes"])
        self.assertTrue(self.client.get("/api/audit/verify/").json()["ok"])
        self.assertEqual(len(self.client.get("/api/audit/events/").json()), 1)

    def test_analyze_without_docs_and_unknown_claim(self):
        self.client.post("/api/claims/", {"claim_id": "T-2"})
        self.assertEqual(self.client.post("/api/claims/T-2/analyze/").status_code, 400)
        self.assertEqual(self.client.post("/api/claims/NOPE/analyze/").status_code, 404)

    def test_json_documents(self):
        r = self.client.post("/api/claims/", {"claim_id": "T-3", "documents": [{"name": "a.txt", "text": "hello"}]},
                             content_type="application/json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["documents"][0]["name"], "a.txt")