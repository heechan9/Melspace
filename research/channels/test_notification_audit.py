import unittest
from notification_audit import repeated, sensitivity


class AuditTests(unittest.TestCase):
    def test_duplicate_groups_exclude_all_members(self):
        groups = repeated({"abc": ["A-2","A-1"], "def":["B-1"]})
        self.assertEqual(groups, [["A-1","A-2"]])
        self.assertIsNone(sensitivity({"A-1":{}, "A-2":{}}, groups))

    def test_empty_groups(self):
        self.assertEqual(repeated({}), [])
        self.assertIsNone(sensitivity({}, []))
