import unittest

from hands.controller import catalog, execute, projects, read_document


class HandsTests(unittest.TestCase):
    def test_catalog_is_allowlisted(self):
        data = catalog()
        self.assertEqual(data["execution"], "allowlist_only")
        self.assertIn("arbitrary_shell", data["blocked"])

    def test_projects_include_triad(self):
        data = projects()
        modules = {item["name"]: item["exists"] for item in data["modules"]}
        self.assertTrue(modules["triad_engine"])
        self.assertTrue(modules["hands"])

    def test_document_allowlist(self):
        self.assertEqual(read_document("../../etc/passwd")["error"], "document_id_not_allowed")

    def test_unknown_action_is_rejected(self):
        result = execute("shell", {"command": "id"})
        self.assertEqual(result["error"], "action_not_allowed")


if __name__ == "__main__":
    unittest.main()
