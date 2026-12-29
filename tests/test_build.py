"""Verify the self-contained exercise and its browser policy."""
import base64
from hashlib import sha256
import json
import re
import unittest
from unittest.mock import patch

import build


class BuildTests(unittest.TestCase):
    def test_embedded_data_matches_shift_and_plan(self):
        shift = build.make_shift(build.FIXTURE)
        page = build.render(shift)
        payload = re.search(r'<script type="application/json" id="shift">(.*?)</script>', page)
        data = json.loads(payload.group(1))
        days = data.pop("days")
        self.assertEqual(shift, data)
        self.assertEqual(len(days), 10)
        self.assertEqual(sum(d["hours"] for d in days), 70)
        self.assertNotRegex(page, r"@@[A-Z_]+@@")
        self.assertEqual(page, build.render(shift))

    def test_inline_resources_match_restrictive_browser_policy(self):
        page = build.render(build.make_shift(build.FIXTURE))
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("unsafe-inline", page)
        self.assertNotRegex(page, r'<(?:script|link|img) [^>]*(?:src|href)=')
        for tag in ("style", "script"):
            text = re.search(f'<{tag}>(.*?)</{tag}>', page, re.S).group(1)
            digest = base64.b64encode(sha256(text.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", page)

    def test_builder_rejects_invalid_evidence_links(self):
        for ids in (["evt-0001", "evt-0001"], ["missing"]):
            with self.subTest(ids=ids), patch.object(build, "detect", return_value=[
                {"id": "A", "severity": "high", "start": "09:00", "evidence": ids}
            ]):
                with self.assertRaisesRegex(ValueError, "evidence"):
                    build.make_shift(build.FIXTURE)
