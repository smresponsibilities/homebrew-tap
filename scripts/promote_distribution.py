"""Fail-closed promotion checks for the exact generated/tested recipes."""
import argparse
import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path


def stable(v):
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", v):
        raise ValueError("Expected stable version")
    return tuple(map(int, v.split(".")))


def fields(path):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = map(str.strip, line.split("=", 1))
            result.setdefault(k, []).append(v)
    return result


def one(data, key):
    values = data[key]
    if len(values) != 1:
        raise ValueError(f"Expected one {key}")
    return values[0]


def formula_version(path):
    result = re.findall(r'^\s*version "(\d+\.\d+\.\d+)"\s*$', path.read_text(encoding="utf-8"), re.M)
    if len(result) != 1:
        raise ValueError("Expected exactly one formula version")
    return result[0]


def plan(current, proposed, identical):
    if stable(current) > stable(proposed):
        raise ValueError("Refusing rollback")
    if current == proposed:
        if not identical:
            raise ValueError("Same version changed; review manually instead of replacing")
        return False
    return True


def check_brew(root, candidate):
    evidence = json.loads((candidate / "release-evidence.json").read_text())
    version = evidence["version"]
    recipe = candidate / "Formula/diypets.rb"
    current = root / "Formula/diypets.rb"
    if formula_version(recipe) != version:
        raise ValueError("Formula and evidence version differ")
    text = recipe.read_text()
    for a in evidence["assets"].values():
        if text.count(a["url"]) != 1 or text.count(a["sha256"]) != 1:
            raise ValueError("Formula differs from verified release evidence")
    return version, plan(formula_version(current), version, current.read_bytes() == recipe.read_bytes())


def check_aur(candidate, verified, existing, owner):
    evidence = json.loads((candidate / "release-evidence.json").read_text())
    version = evidence["version"]
    stable(version)
    recipe = verified / "PKGBUILD"
    srcinfo = verified / ".SRCINFO"
    if recipe.read_bytes() != (candidate / "aur/PKGBUILD").read_bytes():
        raise ValueError("Tested PKGBUILD differs from generated candidate")
    data = fields(srcinfo)
    if (one(data, "pkgbase") != "diypets" or one(data, "pkgname") != "diypets"
            or one(data, "pkgver") != version or one(data, "pkgrel") != "1"
            or one(data, "sha256sums") != evidence["source"]["sha256"]):
        raise ValueError("Invalid tested .SRCINFO")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner):
        raise ValueError("Set AUR_MAINTAINER to your actual AUR login")
    query = urllib.parse.urlencode({"arg[]": "diypets"})
    url = "https://aur.archlinux.org/rpc/v5/info?" + query
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "DIYPets-release-automation"}), timeout=30) as response:
        remote = json.load(response)
    if remote.get("type") != "multiinfo" or remote.get("resultcount") != len(remote["results"]) or len(remote["results"]) > 1:
        raise ValueError("Unexpected AUR response")
    if remote["results"] and remote["results"][0].get("Maintainer") != owner:
        raise ValueError("AUR package belongs to another maintainer")
    tracked = sorted(p.name for p in existing.iterdir() if p.name != ".git")
    if not tracked:
        if remote["results"]:
            raise ValueError("AUR RPC and git state disagree")
        return version, True
    if tracked != [".SRCINFO", "PKGBUILD"]:
        raise ValueError("Unexpected existing AUR files; manual review required")
    current = fields(existing / ".SRCINFO")
    if one(current, "pkgbase") != "diypets":
        raise ValueError("Unexpected package identity")
    identical = all((existing / n).read_bytes() == (verified / n).read_bytes() for n in tracked)
    return version, plan(one(current, "pkgver"), version, identical)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("channel", choices=["brew", "aur"])
    p.add_argument("--candidate", type=Path, default=Path("candidate"))
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--verified", type=Path, default=Path("verified"))
    p.add_argument("--existing", type=Path, default=Path("aur-repo"))
    args = p.parse_args()
    if args.channel == "brew":
        version, update = check_brew(args.root, args.candidate)
    else:
        version, update = check_aur(args.candidate, args.verified, args.existing, os.environ.get("AUR_MAINTAINER", ""))
    print(f"{args.channel}: {version}, update={update}")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"version={version}\nupdate={str(update).lower()}\n")
