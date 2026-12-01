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
        "date": {"type": "string", "format": "date-time"},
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


def validate(ipa=None):
    feed = json.loads((ROOT / "apps.json").read_text())
    Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(feed)
    assert len(feed["apps"]) == 1
    app = feed["apps"][0]
    proof = json.loads((ROOT / "docs/public-source-verification.json").read_text())
    assert not proof["draft"] and not proof["prerelease"]
    assert app["bundleIdentifier"] == proof["bundleIdentifier"] == "com.alaa.mirsa"
    assert app["iconURL"] == "https://github.com/Alaaaya/Mirsa/releases/download/setup/Mirsa.png"
    assert feed["sourceURL"] == "https://Mirsa-App.github.io/apps.json"
    assert len(app["versions"]) == 1
    version = app["versions"][0]
    assert all(version[k] == v for k, v in proof["ipa"].items())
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
    validate(parser.parse_args().ipa)
