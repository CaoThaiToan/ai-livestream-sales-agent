"""Native identity and payload tests; no network/live-acceptance claim."""
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import threading
import unittest

from collectors.contracts import CaptureEvent
from collectors import normalize


def capture(**changes):
    event = CaptureEvent(
        capture_id="capture-1", platform="tiktok", native_live_id="73123456789",
        native_comment_id="74123456789", raw_text="  Không mua M220 giá 299k!  ",
        received_at="2026-12-06T10:00:00+07:00", platform_created_at=None,
        collector_version="tiktok-capture/1;TikTokLive/7.0.1",
    )
    return replace(event, **changes)


class NativeNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.api = normalize

    def test_exact_six_field_projection_keeps_capture_private(self):
        original = capture()
        self.assertEqual(self.api.canonicalize(original, " SID-1 "), {
            "sessionid": "SID-1", "source": "tiktok", "live_id": "73123456789",
            "comment_id": "74123456789", "text": "Không mua M220 giá 299k!",
            "created_at": "2026-12-06T10:00:00+07:00",
        })
        self.assertEqual(original.raw_text, "  Không mua M220 giá 299k!  ")
        self.assertEqual(original.timestamp_basis, "received_at")

    def test_nfc_only_preserves_diacritics_negation_model_price_and_inner_spaces(self):
        result = self.api.canonicalize(capture(
            raw_text=" \tKho\u0302ng  mua M220: gia\u0301 299k, không 299.000đ!\n"), "SID-1")
        self.assertEqual(result["text"], "Không  mua M220: giá 299k, không 299.000đ!")

    def test_platform_time_preferred_and_received_time_never_invented(self):
        event = capture(platform_created_at="2026-12-06T02:59:59Z",
                        timestamp_basis="platform_created_at", platform_timestamp_raw=1796525999000)
        self.assertEqual(self.api.canonicalize(event, "SID-1")["created_at"],
                         "2026-12-06T02:59:59Z")
        fallback = capture(platform_timestamp_raw=999999999999999999)
        self.assertEqual(self.api.canonicalize(fallback, "SID-1")["created_at"],
                         "2026-12-06T10:00:00+07:00")
        self.assertEqual(fallback.platform_timestamp_raw, 999999999999999999)

    def test_reconnect_metadata_does_not_change_native_identity(self):
        first = self.api.canonicalize(capture(), "SID-1")
        second = self.api.canonicalize(capture(capture_id="reconnected", collector_version="v2",
            received_at="2026-12-06T10:01:00+07:00"), "SID-2")
        self.assertEqual((first["live_id"], first["comment_id"]), ("73123456789", "74123456789"))
        self.assertEqual((second["live_id"], second["comment_id"]), ("73123456789", "74123456789"))

    def test_same_text_new_id_and_same_id_other_room_stay_distinct(self):
        one = self.api.canonicalize(capture(), "SID-1")
        two = self.api.canonicalize(capture(native_comment_id="new"), "SID-1")
        other = self.api.canonicalize(capture(native_live_id="other-room"), "SID-1")
        self.assertEqual(two["comment_id"], "new")
        self.assertEqual(two["text"], one["text"])
        self.assertEqual(other["live_id"], "other-room")
        self.assertEqual(other["comment_id"], one["comment_id"])

    def test_128_character_native_ids_retained_129_hashed_with_version_and_namespace(self):
        retained = self.api.canonicalize(capture(native_live_id="r" * 128,
                                                 native_comment_id="c" * 128), "SID-1")
        self.assertEqual(retained["live_id"], "r" * 128)
        self.assertEqual(retained["comment_id"], "c" * 128)
        mapped = self.api.canonicalize(capture(native_live_id="r" * 129,
                                               native_comment_id="c" * 129), "SID-1")
        self.assertEqual(mapped["live_id"],
            "tiktok:v1:sha256:live:cfbdbee1d22c70d23aaa8d4c0c2e3450653f602ce2ed99efb00f538f67893378")
        self.assertEqual(mapped["comment_id"],
            "tiktok:v1:sha256:comment:73dd7d17fe446d6e69c19245b2326cf31e736c92c66e02997d98ef9d880b4b96")

    def test_native_id_cannot_impersonate_reserved_hash_namespace(self):
        result = self.api.canonicalize(capture(
            native_comment_id="tiktok:v1:sha256:comment:" + "0" * 64), "SID-1")
        self.assertEqual(result["comment_id"],
            "tiktok:v1:sha256:comment:888c463b54daf7437e42b4fd4b0961b326f50eff5f70201e6915721a87ba3762")
        long_id = self.api.canonicalize(capture(native_comment_id="c" * 129), "SID-1")["comment_id"]
        self.assertNotEqual(self.api.canonicalize(capture(native_comment_id=long_id), "SID-1")["comment_id"], long_id)

    def test_opaque_native_ids_are_never_collapsed_by_trim_or_unicode_normalization(self):
        for field in ("native_live_id", "native_comment_id"):
            for value in (" id", "id ", "\tid\n"):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.api.canonicalize(capture(**{field: value}), "SID-1")
        one = self.api.canonicalize(capture(native_comment_id="é"), "SID-1")
        two = self.api.canonicalize(capture(native_comment_id="e\u0301"), "SID-1")
        self.assertNotEqual(one["comment_id"], two["comment_id"])

    def test_nfc_and_trim_precede_500_character_limit(self):
        result = self.api.canonicalize(capture(raw_text="  " + "e\u0301" * 500 + "\n"), "SID-1")
        self.assertEqual(result["text"], "é" * 500)
        for raw in ("", " \n\t", "x" * 501, 7, "\ud800"):
            with self.subTest(raw_type=type(raw).__name__), self.assertRaises(ValueError):
                self.api.canonicalize(capture(raw_text=raw), "SID-1")

    def test_missing_identity_unsupported_platform_and_invalid_sid_rejected(self):
        for changes in ({"native_live_id": " "}, {"native_comment_id": ""},
                        {"native_comment_id": 8}, {"platform": "facebook"},
                        {"platform": "simulated"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.api.canonicalize(capture(**changes), "SID-1")
        for sid in ("", " ", "x" * 129, None, 7, "\ud800"):
            with self.subTest(sid=sid), self.assertRaises(ValueError):
                self.api.canonicalize(capture(), sid)
        with self.assertRaises(ValueError):
            self.api.canonicalize({"platform": "tiktok"}, "SID-1")

    def test_timezone_and_timestamp_basis_must_be_honest(self):
        for changes in ({"received_at": "2026-12-06T10:00:00"},
                        {"received_at": "bad"}, {"received_at": 7},
                        {"platform_created_at": "2026-12-06", "timestamp_basis": "platform_created_at"},
                        {"platform_created_at": "", "timestamp_basis": "platform_created_at"},
                        {"platform_created_at": "2026-12-06T02:00:00Z"},
                        {"timestamp_basis": "invented"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.api.canonicalize(capture(**changes), "SID-1")

    def test_registry_flags_conflict_before_submission_without_overwriting_identity(self):
        registry = self.api.IdentityRegistry()
        self.assertEqual(registry.observe(capture()), "new")
        self.assertEqual(registry.observe(capture(capture_id="other", received_at="2026-12-06T10:01:00Z")), "duplicate")
        self.assertEqual(registry.observe(capture(raw_text="Có mua M220 giá 299k!")), "conflict")
        self.assertEqual(registry.observe(capture()), "duplicate")
        self.assertEqual(registry.observe(capture(native_comment_id="new")), "new")
        self.assertEqual(registry.observe(capture(native_live_id="room-2", raw_text="khác")), "new")

    def test_registry_compares_canonical_text_not_raw_encoding(self):
        registry = self.api.IdentityRegistry()
        self.assertEqual(registry.observe(capture(raw_text="gia\u0301 299k")), "new")
        self.assertEqual(registry.observe(capture(raw_text=" giá 299k ")), "duplicate")

    def test_registry_full_never_evicts_and_still_detects_conflicting_replay(self):
        registry = self.api.IdentityRegistry(max_entries=1)
        self.assertEqual(registry.observe(capture()), "new")
        with self.assertRaises(self.api.IdentityRegistryFull):
            registry.observe(capture(native_comment_id="second"))
        self.assertEqual(registry.observe(capture(raw_text="changed")), "conflict")
        self.assertEqual(registry.observe(capture()), "duplicate")

    def test_registry_rejects_invalid_input_without_consuming_capacity(self):
        registry = self.api.IdentityRegistry(max_entries=1)
        with self.assertRaises(ValueError):
            registry.observe(capture(raw_text=" "))
        self.assertEqual(registry.observe(capture()), "new")
        for size in (0, -1, True, 1.5, "1"):
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.api.IdentityRegistry(max_entries=size)

    def test_concurrent_observation_claims_one_identity_once(self):
        registry = self.api.IdentityRegistry(max_entries=1)
        barrier = threading.Barrier(2)
        def observe():
            barrier.wait(timeout=2)
            return registry.observe(capture())
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: observe(), range(2)))
        self.assertCountEqual(outcomes, ["new", "duplicate"])


if __name__ == "__main__":
    unittest.main()
