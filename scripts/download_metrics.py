import datetime
import json
import os
import urllib.request
from pathlib import Path

def get(url, github=False):
    headers = {"User-Agent": "DIYPets-distribution-metrics/1.0 (https://github.com/smresponsibilities/diypets)"}
    if github and os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
        return json.load(response)

releases = []
for page in range(1, 21):
    batch = get(f"https://api.github.com/repos/smresponsibilities/diypets/releases?per_page=100&page={page}", github=True)
    releases.extend(batch)
    if len(batch) < 100:
        break
else:
    raise RuntimeError("Incomplete GitHub releases pagination")
platforms = {"windows": 0, "macos": 0, "linux": 0, "other_archive": 0}
details = []
auxiliary = 0
for release in releases:
    if release["draft"]:
        continue
    assets = []
    for asset in release["assets"]:
        name = asset["name"]
        count = asset["download_count"]
        kind = "auxiliary"
        if name.endswith((".zip", ".tar.gz", ".tgz", ".dmg", ".AppImage")):
            kind = "windows" if "windows" in name else "macos" if any(x in name for x in ("darwin", "macos")) else "linux" if "linux" in name else "other_archive"
            platforms[kind] += count
        else:
            auxiliary += count
        assets.append({"name": name, "downloads": count, "kind": kind})
    details.append({"tag": release["tag_name"], "prerelease": release["prerelease"], "assets": assets})
result = {"observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "github_release_archive_downloads": sum(platforms.values()), "platforms": platforms,
          "github_auxiliary_asset_downloads": auxiliary, "releases": details}
try:
    crate = get("https://crates.io/api/v1/crates/diypets")["crate"]
    result["crates_io"] = {"downloads": crate["downloads"], "recent_downloads": crate.get("recent_downloads"), "max_version": crate["max_version"]}
except Exception as error:
    result["crates_io_error"] = str(error)
Path("download-metrics.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
