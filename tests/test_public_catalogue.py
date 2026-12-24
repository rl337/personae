import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from build_site import build
from validate_metadata import validate_public

ROOT = Path(__file__).resolve().parents[1]

class PublicCatalogueTests(unittest.TestCase):
    def test_approved_catalogue_and_determinism(self):
        count = validate_public(ROOT, approved=True)
        self.assertGreater(count, 0)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a", Path(tmp)/"b"
            self.assertEqual(build(ROOT, a, "public"), count)
            self.assertEqual(build(ROOT, b, "public"), count)
            def snapshot(p):
                return {x.relative_to(p): hashlib.sha256(x.read_bytes()).hexdigest() for x in p.rglob("*") if x.is_file()}
            self.assertEqual(snapshot(a), snapshot(b))
            self.assertTrue((a/"index.html").is_file())
            self.assertTrue((a/"projects"/"index.html").is_file())
            self.assertEqual(len(list((a/"persona").rglob("index.html"))), count)
            with self.assertRaises(ValueError):
                build(ROOT, a, "public")

if __name__ == "__main__":
    unittest.main()
