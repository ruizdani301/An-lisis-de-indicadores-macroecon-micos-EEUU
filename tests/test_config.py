import os
import unittest
from unittest.mock import patch

from app.config import obtener_puerto


class ConfigTest(unittest.TestCase):
    def test_usa_la_variable_puerto(self):
        with patch.dict(os.environ, {"puerto": "6543"}, clear=False):
            self.assertEqual(obtener_puerto(), "6543")

    def test_fallback_a_5432(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(obtener_puerto(), "5432")


if __name__ == "__main__":
    unittest.main()
