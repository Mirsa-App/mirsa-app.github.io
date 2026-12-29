"""Validate the public feed against the documented AltStore Classic contract.

The schema below is our executable subset of the official prose specification,
not an official AltStore schema. Cross-check pinned IPA provenance separately.
"""
import argparse
import hashlib
import json
import pathlib
import plistlib
import zipfile

from jsonschema import Draft202012Validator, FormatChecker

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEXT = {"type": "string", "minLength": 1}
URI = {"type": "string", "format": "uri", "pattern": "^https://"}
VERSION = {
    "type": "object",
    "required": ["version", "buildVersion", "date", "downloadURL", "size"],
    "properties": {
        "version": TEXT, "buildVersion": TEXT,
        # The source contract permits an ISO date with or without a time.
        "date": {"type": "string", "anyOf": [
            {"format": "date"}, {"format": "date-time"}
        ]},
        "downloadURL": URI,
        "size": {"type": "integer", "minimum": 1},
        "minOSVersion": TEXT,
        "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    },
}
APP = {
    "type": "object",
    "required": ["name", "bundleIdentifier", "developerName",
                 "localizedDescription", "iconURL", "versions", "appPermissions"],
    "properties": {
        **{key: TEXT for key in ["name", "bundleIdentifier", "developerName",
                                 "localizedDescription"]},
        "iconURL": URI,
        "screenshotURLs": {"type": "array", "items": URI},
        "versions": {"type": "array", "minItems": 1, "items": VERSION},
        "appPermissions": {
            "type": "object", "required": ["entitlements", "privacy"],
            "properties": {
                "entitlements": {"type": "array", "uniqueItems": True, "items": TEXT},
                "privacy": {"type": "object", "additionalProperties": TEXT},
            },
        },
    },
}
SCHEMA = {
    "type": "object", "required": ["name", "apps"],
    "properties": {
        "name": TEXT, "identifier": TEXT, "sourceURL": URI,
        "apps": {"type": "array", "minItems": 1, "items": APP},
    },
}


def validate(ipa=None, setup_ipa=None):
    checker = FormatChecker()
    if not {"date", "date-time", "uri"}.issubset(checker.checkers):
        raise RuntimeError("Install scripts/requirements-validation.txt; "
                           "JSON Schema format checks must not silently be skipped")
    feed = json.loads((ROOT / "apps.json").read_text())
    assert [a["bundleIdentifier"] for a in feed["apps"]] == [
        "com.alaa.mirsa", "com.alaa.mirsa.setup", "com.eifrig.blitzerdepro"
    ]
    # Mirsa uses the modern contract. Setup is intentionally an exact upstream
    # legacy entry, including its missing appPermissions and historical URLs.
    Draft202012Validator(SCHEMA, format_checker=checker).validate(
        {**feed, "apps": [feed["apps"][0]]}
    )
    Draft202012Validator(APP, format_checker=checker).validate(feed["apps"][2])
    setup = feed["apps"][1]
    setup_schema = {**APP, "required": [k for k in APP["required"] if k != "appPermissions"]}
    Draft202012Validator(setup_schema, format_checker=checker).validate(setup)
    setup_proof = json.loads((ROOT / "docs/setup-source-verification.json").read_text())
    canonical = json.dumps(setup, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(canonical).hexdigest() == setup_proof["entrySHA256"]
    for key in ["downloadURL", "size", "version"]:
        assert setup[key] == setup["versions"][0][key] == setup_proof[key]
    if setup_ipa:
        path = pathlib.Path(setup_ipa)
        assert path.stat().st_size == setup_proof["size"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == setup_proof["sha256"]
        with zipfile.ZipFile(path) as archive:
            entry = next(n for n in archive.namelist()
                         if n.count("/") == 2 and n.endswith("/Info.plist"))
            setup_info = plistlib.loads(archive.read(entry))
        assert setup_info["CFBundleIdentifier"] == setup["bundleIdentifier"]
        assert setup_info["CFBundleShortVersionString"] == setup_proof["version"]
        assert setup_info["CFBundleVersion"] == setup_proof["buildVersion"]
    app = feed["apps"][0]
    proof = json.loads((ROOT / "docs/public-source-verification.json").read_text())
    assert not proof["draft"] and not proof["prerelease"]
    assert app["bundleIdentifier"] == proof["bundleIdentifier"] == "com.alaa.mirsa"
    assert app["iconURL"] == "https://github.com/Alaaaya/Mirsa/releases/download/setup/Mirsa.png"
    assert feed["sourceURL"] == "https://Mirsa-App.github.io/apps.json"
    # The original proof pins a specific historical release, not necessarily
    # versions[0]. Keep every pinned field mandatory and require a unique match.
    versions = app["versions"]
    identities = [(v["version"], v["buildVersion"]) for v in versions]
    assert len(set(identities)) == len(identities), "Duplicate version/build"
    pinned = [v for v in versions if all(
        v.get(k) == value for k, value in proof["ipa"].items()
    )]
    assert len(pinned) == 1, "Missing, changed or duplicated pinned release"
    # Legacy aliases and --ipa still describe the first (current) release.
    version = versions[0]
    overlay = json.loads((ROOT / "scripts/mirsa-release-overlay.json").read_text())
    assert overlay["bundleIdentifier"] == app["bundleIdentifier"]
    assert version == overlay["version"], "Current release differs from pinned overlay"
    assert sorted(app["appPermissions"]["privacy"]) == proof["privacyKeys"]
    declared = set(app["appPermissions"]["entitlements"])
    extracted = {k for ent in proof["entitlements"].values() for k in ent}
    assert declared == extracted
    for old, new in [("version", "version"), ("versionDate", "date"),
                     ("downloadURL", "downloadURL"), ("size", "size")]:
        assert app[old] == version[new]
    if ipa:
        path = pathlib.Path(ipa)
        assert path.stat().st_size == version["size"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == version["sha256"]
        with zipfile.ZipFile(path) as archive:
            info = plistlib.loads(archive.read("Payload/Mirsa.app/Info.plist"))
        for field, key in [("version", "CFBundleShortVersionString"),
                           ("buildVersion", "CFBundleVersion"),
                           ("minOSVersion", "MinimumOSVersion")]:
            assert version[field] == info[key]
        assert app["appPermissions"]["privacy"] == {
            k: v for k, v in info.items()
            if k.startswith("NS") and k.endswith("UsageDescription")
        }
    print("Public Mirsa feed valid; provenance and legacy aliases match.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ipa", help="Also verify a downloaded public IPA")
    parser.add_argument("--setup-ipa", help="Verify downloaded public Setup IPA")
    args = parser.parse_args()
    validate(args.ipa, args.setup_ipa)
