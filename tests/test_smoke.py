import unittest

from src.config_manager import _resolve_path
from pathlib import Path


class TestSmoke(unittest.TestCase):
    def test_resolve_relative_path(self):
        root = Path("C:/tmp/proyecto")
        resolved = _resolve_path(root, "config/config.local.json")
        self.assertTrue(str(resolved).lower().endswith("config\\config.local.json"))


if __name__ == "__main__":
    unittest.main()
