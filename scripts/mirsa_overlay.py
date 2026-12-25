"""Prepend a repository-owned newer Mirsa version when the upstream feed is behind."""
import copy


def _key(build):
    try:
        return tuple(int(p) for p in str(build).split("."))
    except ValueError:
        return ()


def apply_overlay(feed, overlay):
    result = copy.deepcopy(feed)
    entry = overlay["version"]
    for app in result.get("apps", []):
        if app.get("bundleIdentifier") != overlay["bundleIdentifier"]:
            continue
        versions = app.get("versions") or []
        newest = versions[0].get("buildVersion") if versions else None
        if newest is not None and _key(newest) >= _key(entry["buildVersion"]):
            return result  # upstream already has this build or newer
        # Repository-owned older releases (newer than upstream) stay listed below the newest one.
        newest_key = _key(newest) if newest is not None else ()
        older = [copy.deepcopy(v) for v in overlay.get("olderVersions", [])
                 if _key(v["buildVersion"]) > newest_key and _key(v["buildVersion"]) < _key(entry["buildVersion"])]
        owned = {entry["buildVersion"]} | {v["buildVersion"] for v in older}
        app["versions"] = [copy.deepcopy(entry)] + older + [v for v in versions if v.get("buildVersion") not in owned]
        app["version"] = entry["version"]
        app["versionDate"] = entry["date"]
        app["downloadURL"] = entry["downloadURL"]
        app["size"] = entry["size"]
        app["buildVersion"] = entry["buildVersion"]
        app["sha256"] = entry["sha256"]
        app["localizedDescription"] = entry["localizedDescription"]
        for k in ("sourceURL", "sourceSHA256"):
            if k in overlay:
                app[k] = overlay[k]
    return result
