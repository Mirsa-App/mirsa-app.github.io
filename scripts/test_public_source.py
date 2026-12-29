"""Offline multi-version regressions for the existing public-feed validator."""
import copy
import hashlib
import importlib.util
import json
import pathlib
import plistlib
import tempfile
import unittest
from unittest import mock
import zipfile

from jsonschema import ValidationError

SCRIPT = pathlib.Path(__file__).with_name("validate-public-source.py")
spec = importlib.util.spec_from_file_location("public_source", SCRIPT)
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        (self.root / "docs").mkdir()
        (self.root / "scripts").mkdir()
        original = SCRIPT.parents[1]
        self.feed = json.loads((original / "apps.json").read_text())
        self.proof = json.loads((original / "docs/public-source-verification.json").read_text())
        self.overlay = json.loads((original / "scripts/mirsa-release-overlay.json").read_text())
        self.setup_proof = json.loads((original / "docs/setup-source-verification.json").read_text())

    def check(self, ipa=None, setup_ipa=None):
        (self.root / "apps.json").write_text(json.dumps(self.feed))
        (self.root / "docs/public-source-verification.json").write_text(json.dumps(self.proof))
        (self.root / "docs/setup-source-verification.json").write_text(json.dumps(self.setup_proof))
        (self.root / "scripts/mirsa-release-overlay.json").write_text(json.dumps(self.overlay))
        with mock.patch.object(catalog, "ROOT", self.root):
            catalog.validate(ipa, setup_ipa)

    def aliases(self):
        app = self.feed["apps"][0]
        for old, new in (("version", "version"), ("versionDate", "date"),
                         ("downloadURL", "downloadURL"), ("size", "size")):
            app[old] = app["versions"][0][new]

    def assert_rejected(self):
        with self.assertRaises((AssertionError, ValidationError)):
            self.check()

    def test_missing_format_dependencies_fail_closed(self):
        checker = mock.Mock()
        checker.checkers = {"date": object()}
        with mock.patch.object(catalog, "FormatChecker", return_value=checker):
            with self.assertRaisesRegex(RuntimeError, "must not silently"):
                self.check()

    def test_invalid_calendar_date_rejected(self):
        self.feed["apps"][0]["versions"][1]["date"] = "2026-02-30"
        self.assert_rejected()

    def test_current_multi_version_catalog(self):
        self.assertGreater(len(self.feed["apps"][0]["versions"]), 1)
        self.check()

    def test_original_single_pinned_version_still_passes(self):
        app = self.feed["apps"][0]
        app["versions"] = [v for v in app["versions"]
                           if v["buildVersion"] == self.proof["ipa"]["buildVersion"]]
        self.aliases()
        self.overlay["version"] = copy.deepcopy(app["versions"][0])
        self.check()

    def test_current_release_fields_remain_pinned_to_overlay(self):
        original = copy.deepcopy(self.feed)
        for field, value in self.overlay["version"].items():
            with self.subTest(field=field):
                self.feed = copy.deepcopy(original)
                self.feed["apps"][0]["versions"][0][field] = (
                    value + 1 if isinstance(value, int) else "changed")
                self.aliases()
                self.assert_rejected()

    def test_missing_historical_pin_rejected(self):
        self.feed["apps"][0]["versions"].pop()
        self.assert_rejected()

    def test_each_pinned_field_is_still_required_exactly(self):
        original = copy.deepcopy(self.feed)
        for field, value in self.proof["ipa"].items():
            for mutation in ("remove", "change"):
                with self.subTest(field=field, mutation=mutation):
                    self.feed = copy.deepcopy(original)
                    pinned = next(v for v in self.feed["apps"][0]["versions"]
                                  if v["buildVersion"] == self.proof["ipa"]["buildVersion"])
                    if mutation == "remove":
                        pinned.pop(field)
                    else:
                        pinned[field] = value + 1 if isinstance(value, int) else value + "x"
                    self.assert_rejected()

    def test_duplicate_pinned_and_nonpinned_release_rejected(self):
        original = copy.deepcopy(self.feed)
        for index in (0, -1):
            self.feed = copy.deepcopy(original)
            self.feed["apps"][0]["versions"].append(copy.deepcopy(
                self.feed["apps"][0]["versions"][index]))
            self.assert_rejected()

    def test_empty_versions_rejected(self):
        self.feed["apps"][0]["versions"] = []
        self.assert_rejected()

    def test_legacy_aliases_describe_latest_not_historical_pin(self):
        original = copy.deepcopy(self.feed)
        for field in ("version", "versionDate", "downloadURL", "size"):
            with self.subTest(field=field):
                self.feed = copy.deepcopy(original)
                self.feed["apps"][0][field] = "wrong"
                self.assert_rejected()

    def test_every_historical_entry_has_schema_checked(self):
        original = copy.deepcopy(self.feed)
        for field, value in (("size", 0), ("sha256", "f" * 63),
                             ("downloadURL", "http://example.invalid/a.ipa"),
                             ("date", "not-a-date"), ("buildVersion", "")):
            with self.subTest(field=field):
                self.feed = copy.deepcopy(original)
                self.feed["apps"][0]["versions"][1][field] = value
                self.assert_rejected()

    def test_proof_stable_release_flags_not_weakened(self):
        for field in ("draft", "prerelease"):
            self.proof[field] = True
            self.assert_rejected()
            self.proof[field] = False

    def test_privacy_entitlements_and_identity_checks_retained(self):
        original = copy.deepcopy(self.feed)
        for field in ("privacy", "entitlements", "bundleIdentifier", "iconURL", "sourceURL"):
            with self.subTest(field=field):
                self.feed = copy.deepcopy(original)
                app = self.feed["apps"][0]
                if field == "privacy":
                    app["appPermissions"][field]["NSUnexpectedUsageDescription"] = "test"
                elif field == "entitlements":
                    app["appPermissions"][field].append("unexpected.entitlement")
                elif field == "sourceURL":
                    self.feed[field] = "https://example.invalid/apps.json"
                else:
                    app[field] = "https://example.invalid/wrong"
                self.assert_rejected()

    def test_setup_canonical_pin_still_enforced(self):
        self.feed["apps"][1]["name"] += " changed"
        self.assert_rejected()

    def test_other_app_schema_still_enforced(self):
        self.feed["apps"][2]["versions"][0]["size"] = 0
        self.assert_rejected()

    def synthetic_latest(self):
        app = self.feed["apps"][0]
        version = app["versions"][0]
        info = {
            "CFBundleIdentifier": app["bundleIdentifier"],
            "CFBundleShortVersionString": version["version"],
            "CFBundleVersion": version["buildVersion"],
            "MinimumOSVersion": version["minOSVersion"],
            **app["appPermissions"]["privacy"],
        }
        path = self.root / "Mirsa.ipa"
        self.write_ipa(path, info)
        self.pin_latest_bytes(path)
        return path, info

    def write_ipa(self, path, info):
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("Payload/Mirsa.app/Info.plist", plistlib.dumps(info))

    def pin_latest_bytes(self, path):
        version = self.feed["apps"][0]["versions"][0]
        version["size"] = path.stat().st_size
        version["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.aliases()
        self.overlay["version"] = copy.deepcopy(version)

    def test_ipa_still_targets_current_release(self):
        path, _ = self.synthetic_latest()
        self.check(path)

    def test_current_ipa_wrong_hash_and_size_rejected(self):
        path, _ = self.synthetic_latest()
        original = path.read_bytes()
        for content in (original + b"x", original[:-1] + bytes([original[-1] ^ 1])):
            path.write_bytes(content)
            with self.assertRaises(AssertionError):
                self.check(path)

    def test_current_ipa_plist_and_privacy_checks_retained(self):
        path, info = self.synthetic_latest()
        for field in ("CFBundleShortVersionString", "CFBundleVersion",
                      "MinimumOSVersion", "NSCameraUsageDescription"):
            with self.subTest(field=field):
                changed = dict(info)
                changed[field] += "wrong"
                self.write_ipa(path, changed)
                self.pin_latest_bytes(path)
                with self.assertRaises(AssertionError):
                    self.check(path)

    def test_setup_ipa_hash_and_size_checks_retained(self):
        path = self.root / "wrong-setup.ipa"
        path.write_bytes(b"not the pinned setup")
        with self.assertRaises(AssertionError):
            self.check(setup_ipa=path)


if __name__ == "__main__":
    unittest.main()
