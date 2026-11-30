import json
import os
import tempfile
import unittest

from after import (
    AssetItem,
    MobileDemoPolicy,
    PackagerService,
    ReportWriter,
    validate_assets,
)
from before import run_package, save_result


SAMPLE_DICT_ASSETS = [
    {"id": "A1", "name": "hero.png", "kind": "sprite", "size_kb": 300, "status": "ready"},
    {"id": "A2", "name": "title.txt", "kind": "text", "size_kb": 512, "status": "ready"},
    {"id": "A3", "name": "wip.png", "kind": "sprite", "size_kb": 120, "status": "draft"},
    {"id": "A4", "name": "heavy.ogg", "kind": "audio", "size_kb": 700, "status": "ready"},
]


def _dict_to_asset_items(raw_assets: list[dict]) -> list[AssetItem]:
    return [
        AssetItem(
            asset_id=item["id"],
            name=item["name"],
            kind=item["kind"],
            size_kb=item["size_kb"],
            status=item["status"],
        )
        for item in raw_assets
    ]


class AssetPackerTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.report_path = os.path.join(self.temp_dir.name, "test_report.json")
        self.before_report_path = os.path.join(self.temp_dir.name, "before_report.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_before_and_after_equivalence(self):
        before_ok, _, before_payload = run_package(SAMPLE_DICT_ASSETS, "web")
        self.assertTrue(before_ok)
        self.assertIsNotNone(before_payload)
        save_result(before_payload, self.before_report_path)

        writer = ReportWriter(self.report_path)
        service = PackagerService(writer)
        after_items = _dict_to_asset_items(SAMPLE_DICT_ASSETS)
        after_ok, _, after_payload = service.pack(after_items, "web")

        self.assertTrue(after_ok)
        self.assertIsNotNone(after_payload)
        self.assertEqual(after_payload["target"], before_payload["target"])
        self.assertEqual(after_payload["included_ids"], before_payload["included_ids"])
        self.assertEqual(after_payload["excluded"], before_payload["excluded"])
        self.assertEqual(after_payload["total_kb"], before_payload["total_kb"])
        self.assertEqual(after_payload["within_total_limit"], before_payload["within_total_limit"])

        with open(self.report_path, "r", encoding="utf-8") as f:
            saved_payload = json.load(f)
        self.assertEqual(saved_payload, after_payload)

    def test_invalid_inputs(self):
        bad_cases = [
            [],
            [{"id": "B1", "name": "neg.png", "kind": "sprite", "size_kb": -5, "status": "ready"}],
            [{"id": "B2", "name": "bool_size.png", "kind": "sprite", "size_kb": True, "status": "ready"}],
            [{"id": "B3", "name": "no_status.png", "kind": "sprite", "size_kb": 50}],
        ]
        for bad in bad_cases:
            before_ok, before_err, before_res = run_package(bad, "web")
            self.assertFalse(before_ok)
            self.assertTrue(len(before_err) > 0)
            self.assertIsNone(before_res)

            ok, err = validate_assets(bad)
            self.assertFalse(ok)
            self.assertTrue(len(err) > 0)

    def test_before_and_after_invalid_inputs_and_file_unchanged(self):
        invalid_cases = [
            [],  # 빈 목록
            [{"id": "X1", "name": "bad_size", "kind": "sprite", "size_kb": -10, "status": "ready"}],  # 음수 용량
            [{"id": "X2", "name": "missing_status", "kind": "sprite", "size_kb": 100}],  # status 키 누락
        ]
        writer = ReportWriter(self.report_path)
        initial_payload = {
            "target": "web",
            "included_ids": ["KEEP"],
            "excluded": [],
            "total_kb": 10,
            "within_total_limit": True,
        }
        writer.write(initial_payload)
        before_snapshot = writer.read()

        save_result(initial_payload, self.before_report_path)

        service = PackagerService(writer)
        for bad_assets in invalid_cases:
            before_ok, _, before_result = run_package(bad_assets, "web")
            self.assertFalse(before_ok)
            self.assertIsNone(before_result)
            with open(self.before_report_path, "r", encoding="utf-8") as f:
                self.assertEqual(json.load(f), initial_payload)

            after_ok, _, after_result = service.pack(bad_assets, "web")
            self.assertFalse(after_ok)
            self.assertIsNone(after_result)
            self.assertEqual(writer.read(), before_snapshot)

    def test_small_change_mobile_demo_policy(self):
        policy = MobileDemoPolicy()
        self.assertEqual(policy.name, "mobile_demo")
        self.assertEqual(policy.max_single_kb, 256)
        self.assertEqual(policy.max_total_kb, 1024)
        self.assertEqual(policy.allowed_kinds(), {"sprite", "text"})

        assets = [
            AssetItem(asset_id="A1", name="over_single.png", kind="sprite", size_kb=300, status="ready"),
            AssetItem(asset_id="A2", name="ok_sprite.png", kind="sprite", size_kb=200, status="ready"),
            AssetItem(asset_id="A3", name="ok_text.txt", kind="text", size_kb=150, status="ready"),
            AssetItem(asset_id="A4", name="heavy_audio.ogg", kind="audio", size_kb=700, status="ready"),
        ]
        writer = ReportWriter(self.report_path)
        service = PackagerService(writer)
        ok, _, result = service.pack(assets, "mobile_demo")

        self.assertTrue(ok)
        self.assertIsNotNone(result)
        self.assertEqual(result["included_ids"], ["A2", "A3"])
        self.assertEqual(result["total_kb"], 350)
        self.assertTrue(result["within_total_limit"])
        excluded_map = {item["id"]: item["reason"] for item in result["excluded"]}
        self.assertEqual(excluded_map.get("A1"), "exceeds_single_limit")
        self.assertEqual(excluded_map.get("A4"), "unsupported_kind")


if __name__ == "__main__":
    unittest.main()