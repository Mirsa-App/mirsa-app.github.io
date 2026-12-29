"""Synthetic archive regression tests, no network or installation."""
import copy
import hashlib
import plistlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from verify_update_manifest import verify


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ipa = Path(self.temp.name) / "Mirsa.ipa"
        self.info = {"CFBundleIdentifier": "com.alaa.mirsa",
                     "CFBundleVersion": "8.544.73", "CFBundleShortVersionString": "3.6"}
        self.write_ipa(self.info)
        self.manifest = {"schema": 1, "bundle_id": "com.alaa.mirsa", "version": "3.6.1",
                         "build": "8.544.73", "ipa_url":
                         "https://github.com/Alaaaya/Mirsa-iOS/releases/download/3.6.1/Mirsa.ipa",
                         "notes": {"ar": "اختبار", "en": "Test"}}
        self.release = {"tag_name": "3.6.1", "draft": False, "prerelease": False,
                        "assets": [{"name": "Mirsa.ipa",
                                    "browser_download_url": self.manifest["ipa_url"]}]}
        self.refresh_digest()

    def write_ipa(self, info):
        with zipfile.ZipFile(self.ipa, "w") as archive:
            archive.writestr("Payload/Mirsa.app/Info.plist", plistlib.dumps(info))

    def refresh_digest(self):
        data = self.ipa.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        self.manifest.update(sha256=digest, size=len(data))
        self.release["assets"][0].update(digest="sha256:" + digest, size=len(data))

    def run_check(self):
        return verify(self.manifest, self.release, self.ipa)

    def test_matching_bytes_are_not_device_or_signature_acceptance(self):
        result = self.run_check()
        self.assertTrue(result["metadata_and_download_verified"])
        for key in ("marketing_version_matches", "signature_validated",
                    "device_update_tested", "publication_ready"):
            self.assertFalse(result[key])

    def test_wrong_release_tag(self):
        self.release["tag_name"] = "3.3.1"
        with self.assertRaises(ValueError): self.run_check()

    def test_old_manifest_fields_rejected(self):
        for key, value in (("build", "8.544.71"), ("size", 38508094),
                           ("sha256", "b" * 64),
                           ("ipa_url", self.manifest["ipa_url"].replace("3.6.1", "3.3.1"))):
            with self.subTest(field=key):
                saved = copy.deepcopy(self.manifest)
                self.manifest[key] = value
                with self.assertRaises(ValueError): self.run_check()
                self.manifest = saved

    def test_schema_boolean_and_future_schema_rejected(self):
        for value in (True, 2, "1"):
            self.manifest["schema"] = value
            with self.assertRaises(ValueError): self.run_check()

    def test_malformed_versions(self):
        for field in ("version", "build"):
            for value in ("", "3..6", "v3.6.1", "3.6.1.2", "18446744073709551616"):
                original = self.manifest[field]
                self.manifest[field] = value
                with self.assertRaises(ValueError): self.run_check()
                self.manifest[field] = original

    def test_boolean_zero_negative_and_oversized_size(self):
        for value in (True, 0, -1, 128 * 1024 * 1024 + 1):
            self.manifest["size"] = value
            with self.assertRaises(ValueError): self.run_check()

    def test_malformed_digest(self):
        for value in ("A" * 64, "f" * 63, "z" * 64, None):
            self.manifest["sha256"] = value
            with self.assertRaises(ValueError): self.run_check()

    def test_unexpected_asset_url_even_when_both_sources_agree(self):
        for url in ("http://github.com/a.ipa", "https://evil.invalid/Mirsa.ipa",
                    "https://user:secret@github.com/Alaaaya/Mirsa-iOS/releases/download/3.6.1/Mirsa.ipa"):
            self.manifest["ipa_url"] = self.release["assets"][0]["browser_download_url"] = url
            with self.assertRaises(ValueError): self.run_check()

    def test_draft_and_prerelease_rejected(self):
        for field in ("draft", "prerelease"):
            self.release[field] = True
            with self.assertRaises(ValueError): self.run_check()
            self.release[field] = False

    def test_missing_or_duplicate_asset_rejected(self):
        asset = self.release["assets"][0]
        for assets in ([], [asset, asset]):
            self.release["assets"] = assets
            with self.assertRaises(ValueError): self.run_check()

    def test_missing_localized_notes_rejected(self):
        for notes in ({}, {"ar": "اختبار", "en": " "}, None):
            self.manifest["notes"] = notes
            with self.assertRaises(ValueError): self.run_check()

    def test_wrong_bundle_in_manifest(self):
        self.manifest["bundle_id"] = "another.app"
        with self.assertRaises(ValueError): self.run_check()

    def test_wrong_bundle_inside_archive(self):
        self.info["CFBundleIdentifier"] = "another.app"
        self.write_ipa(self.info)
        self.refresh_digest()
        with self.assertRaises(ValueError): self.run_check()

    def test_wrong_build_inside_archive(self):
        self.info["CFBundleVersion"] = "8.544.71"
        self.write_ipa(self.info)
        self.refresh_digest()
        with self.assertRaises(ValueError): self.run_check()

    def test_truncated_download(self):
        self.ipa.write_bytes(self.ipa.read_bytes()[:-1])
        with self.assertRaises(ValueError): self.run_check()

    def test_tampered_download_same_size(self):
        data = bytearray(self.ipa.read_bytes())
        data[-1] ^= 1
        self.ipa.write_bytes(data)
        with self.assertRaises(ValueError): self.run_check()


if __name__ == "__main__":
    unittest.main()
