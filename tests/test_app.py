import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run(timeout=30)
    def test_initial_dashboard(self):
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.metric[0].value,"12,321,779.78")
    def test_filters_and_empty_state(self):
        self.app.multiselect[0].set_value(["Electronics"]).run(timeout=30)
        self.assertFalse(self.app.exception)
        self.assertNotEqual(self.app.metric[0].value,"12,321,779.78")
        self.app.multiselect[0].set_value([]).run(timeout=30)
        self.assertFalse(self.app.exception)
        self.assertTrue(any("No orders" in w.value for w in self.app.warning))

if __name__=="__main__":unittest.main()
