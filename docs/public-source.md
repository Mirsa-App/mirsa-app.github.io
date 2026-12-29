# Public Mirsa source, approval required

Prepared on 2026-12-01. Nothing in this branch is deployed. Merge and deployment require Alaa's explicit approval.

The intended URL is https://Mirsa-App.github.io/apps.json . This is a separate Mirsa-only feed. Existing source.json and its scheduled upstream mirroring remain unchanged. The Pages staging copy includes the new JSON and stylesheet after approval.

## Release provenance

The feed contains only the public stable release 2.9.6, published 2026-11-22T00:14:19Z at https://github.com/Alaaaya/Mirsa-iOS/releases/tag/2.9.6 .

Downloaded Mirsa.ipa is 30,783,306 bytes. SHA256 is 16324ea79d1f62027e180c9092f3ea3a8fa7b265d842f68b01cfe273254b1438 and matches GitHub's asset digest. Info.plist confirms com.alaa.mirsa, version 2.9.6, build 8.536.1, minimum iOS 18.0. This is not a 3.0 test build.

docs/public-source-verification.json records public asset and corresponding source archive provenance. The source tarball was downloaded and its SHA256 independently matched the release notice. Source availability and release licensing remain upstream's responsibility; no IPA is redistributed in this repository.

The official Mirsa icon and all four screenshot URLs from the existing official feed returned HTTP 200 with image data. Screenshots are official marketing assets, not newly captured tests of this IPA. The main executable's embedded XML entitlement blob contains com.apple.security.application-groups. No XML entitlement blob was present in the Live Activity executable. All NS...UsageDescription entries from the downloaded IPA are disclosed verbatim.

## Compatibility and launch links

AltStore Classic and SideStore use the AltSource apps/versions format. Modern appPermissions and buildVersion are included, with legacy top-level aliases for older readers. Not an AltStore PAL/notarized feed.

AltLoad explicitly documents common AltStore fields, including this versions format. Add by pasting the source in its Sources UI. Its acceptance of altstore/sidestore text links is not evidence of an AltLoad Safari URL scheme.

BariStore src/store.rs parse_source reads apps, bundleIdentifier, versions, size, sha256, minOSVersion, notes and screenshots from this format. Add by pasting in Sources. No BariStore or AltLoad custom Safari launch button is invented.

LiveContainer documents AltStore-style sources and livecontainer://source?url=ENCODED_URL. Source import is supported, but Mirsa's device services, signing and installation have NOT been verified to work from inside a container.

Feather documents AltStore repositories. Its FeatherApp.swift handler accepts feather://source/HTTPS_URL. The direct link uses that exact path syntax.

AltStore button uses the current altstore-classic://source?url=ENCODED_URL mapping, not the PAL route. SideStore uses sidestore://source?url=ENCODED_URL. Scheme syntax is verified in documentation/source, not by tapping on an iPhone.

ESign has no verified authoritative current scheme/format contract here, so no ESign button or tested compatibility claim is made. Users can try manually importing the URL; that remains untested.

References checked
* https://faq.altstore.io/developers/make-a-source
* https://github.com/mirazbakis/AltLoad/blob/main/docs/SOURCES.md
* https://github.com/barismd/BariStore/blob/main/src/store.rs
* https://livecontainer.github.io/docs/guides/sources
* https://github.com/claration/Feather/blob/main/Feather/FeatherApp.swift
* https://github.com/StikDebug/altdirect

## Validation

Install the validator with its required format-checking dependencies into an isolated environment, then run
```sh
python3 -m pip install -r scripts/requirements-validation.txt
python3 scripts/validate-public-source.py --ipa /path/to/public/Mirsa.ipa
```

The executable schema is our subset derived from the current official AltStore Classic prose contract, NOT an official published JSON Schema. It checks required fields/types, dates/URLs, permissions, legacy alias equality, pinned provenance, and optionally actual IPA hash/size/plist. The old SideStore source-types schema predates modern appPermissions/buildVersion and rejects those extra keys, so it is not used as a false modern compatibility gate.

No actual install or iPhone deep-link test has been performed. Test source import and installation on device before announcing universal compatibility.

## Publishing and future versions

After Alaa approves, merge this branch to main; the existing Pages workflow copies apps.json and mirsa-source.css to the website. Verify the live JSON and one-tap buttons after deployment. Do not change the current legacy source URL or delete its other apps.

This feed is deliberately pinned. It does not silently promote new releases. For every future public release, verify draft=false and prerelease=false, download the official asset, check GitHub digest and byte count, read actual IPA Info.plist/permissions/entitlements, update both apps.json and the provenance record, then run validation before publishing. Never use unpublished test IPAs.

## Approved Setup addition, 2026-12-01

Alaa approved copying com.alaa.mirsa.setup exactly from https://mirsa-source.mooo.com/source.json and publishing directly to main. apps.json now contains only Mirsa and Mirsa Setup, never Alaa Player. The Setup object is preserved without edits, including all seven upstream version records. The validator checks its canonical object hash against docs/setup-source-verification.json, in addition to the separate modern Mirsa validation.

Downloaded public Setup 2.5 is 28,306,264 bytes; SHA256 875a5838a759407065451a554e8918ea03557123d4b639b0a1b9a99e4897816b matches the GitHub release asset digest. IPA plist confirms com.alaa.mirsa.setup, version 2.5, build 6.1.1, iOS 18.0. All current download URLs and sizes match upstream.

Upstream limitations are preserved, not silently repaired. Setup has no appPermissions object, so modern AltStore Classic installation is not certified. Its old version entries reuse the current mutable IPA URL and their historical size/version declarations do not match today's bytes. Only latest Setup 2.5 is live-byte verified. No device installation test.

Run the validator with --ipa /path/to/Mirsa.ipa --setup-ipa /path/to/Mirsa-Setup.ipa to verify both downloaded packages. Earlier Mirsa-only approval/pinning notes above describe the initial publication; this approved addition supersedes that one-app scope.


## Multi-version validator repair, 2026-12-29

The original provenance file pins Mirsa 2.9.7. The catalog now retains five
Mirsa releases, newest first. The validator checks every entry against the
schema, requires exactly one unchanged match for every original provenance
field, and rejects duplicate version/build identities. It does not silently
repin provenance to the newest release. The current release must also exactly match the committed release overlay.
Legacy aliases and optional --ipa byte,
plist, and privacy checks still target the first (current) release. Setup's exact
canonical hash, byte checks and all other existing constraints remain intact.

Dates accept the documented ISO date or timestamp forms. The validator fails
closed when jsonschema's date/time/URI format dependencies are missing, rather
than silently skipping those checks. Reference checked on 2026-12-29,
https://faq.altstore.io/developers/make-a-source .

Run all offline tests with python3 -m unittest discover -s scripts -p 'test_*.py'.
The manifest update is separate from the public catalog and overlay, which stay
unchanged. Alaa authorized merging and publishing after these checks and owns
the physical-device update test; that test is not a publication prerequisite.
