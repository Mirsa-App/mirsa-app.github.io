"""Offline release metadata checks. Never installs, signs or contacts a device."""
import argparse
import hashlib
import json
import plistlib
import re
from pathlib import Path
from urllib.parse import quote
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(manifest, release, ipa):
    require(type(manifest.get("schema")) is int and manifest["schema"] == 1,
            "Unsupported schema")
    require(not release.get("draft") and not release.get("prerelease"),
            "Expected a published stable release")
    require(manifest.get("version") == release.get("tag_name"), "Release tag mismatch")
    require(manifest.get("bundle_id") == "com.alaa.mirsa", "Bundle identity mismatch")
    for field in ("version", "build"):
        require(isinstance(manifest.get(field), str)
                and re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", manifest[field])
                and all(int(n) < 2**64 for n in manifest[field].split(".")),
                "Invalid numeric " + field)
    digest = manifest.get("sha256")
    require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
            "Invalid SHA-256")
    require(type(manifest.get("size")) is int and 0 < manifest["size"] <= 128 * 1024 * 1024,
            "Invalid size")
    assets = [a for a in release.get("assets", []) if a.get("name") == "Mirsa.ipa"]
    require(len(assets) == 1, "Expected exactly one Mirsa.ipa release asset")
    asset = assets[0]
    expected_url = ("https://github.com/Alaaaya/Mirsa-iOS/releases/download/"
                    + quote(release["tag_name"], safe="") + "/Mirsa.ipa")
    require(manifest.get("ipa_url") == asset.get("browser_download_url") == expected_url,
            "Unexpected IPA URL")
    require(manifest["size"] == asset.get("size"), "GitHub size mismatch")
    require(asset.get("digest") == "sha256:" + digest, "GitHub digest mismatch")
    notes = manifest.get("notes")
    require(isinstance(notes, dict) and all(isinstance(notes.get(lang), str)
            and notes[lang].strip() for lang in ("ar", "en")), "Missing localized notes")
    path = Path(ipa)
    require(path.stat().st_size == manifest["size"], "Downloaded size mismatch")
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    require(hasher.hexdigest() == digest, "Downloaded digest mismatch")
    with zipfile.ZipFile(path) as archive:
        require(len(archive.infolist()) <= 10000, "Too many ZIP entries")
        require(sum(m.file_size for m in archive.infolist()) <= 512 * 1024 * 1024,
                "Archive exceeds expanded size limit")
        require(len(set(archive.namelist())) == len(archive.namelist()), "Duplicate ZIP members")
        member = archive.getinfo("Payload/Mirsa.app/Info.plist")
        require(member.file_size <= 1024 * 1024, "Oversized Info.plist")
        info = plistlib.loads(archive.read(member))
        require(archive.testzip() is None, "Corrupt ZIP")
    require(info.get("CFBundleIdentifier") == manifest["bundle_id"], "IPA bundle mismatch")
    require(info.get("CFBundleVersion") == manifest["build"], "IPA build mismatch")
    return {
        "metadata_and_download_verified": True,
        "release_version": manifest["version"],
        "ipa_version": info.get("CFBundleShortVersionString"),
        "build": info.get("CFBundleVersion"),
        "sha256": digest,
        "size": path.stat().st_size,
        "ipa_url": expected_url,
        "marketing_version_matches": info.get("CFBundleShortVersionString") == manifest["version"],
        "device_update_tested": False,
        "signature_validated": False,
        "publication_ready": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--release", required=True)
    parser.add_argument("--ipa", required=True)
    args = parser.parse_args()
    result = verify(json.loads(Path(args.manifest).read_text()),
                    json.loads(Path(args.release).read_text()), args.ipa)
    print(json.dumps(result, indent=2))
