#!/usr/bin/env python3
"""Generate Homebrew and AUR candidates from verified stable DIYPets release assets."""
import argparse
import base64
import hashlib
import json
import re
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

REPO = "smresponsibilities/diypets"
TARGETS = {"mac": "aarch64-apple-darwin", "linux": "x86_64-unknown-linux-gnu"}
BINS = ("diypets", "diypets-settings", "diypets-creator")
PACKS = ("dog", "polar_bear", "goat", "stegosaurus", "highland_cow")


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "DIYPets-package-candidate"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def verify_tar(path, stem):
    with tarfile.open(path, "r:gz") as archive:
        members = {}
        total = 0
        for item in archive:
            p = PurePosixPath(item.name)
            if (p.is_absolute() or ".." in p.parts or not p.parts or p.parts[0] != stem
                    or "\\" in item.name or ":" in item.name or not (item.isfile() or item.isdir())):
                raise ValueError(f"Unsafe tar member: {item.name}")
            key = str(p).casefold()
            if key in members:
                raise ValueError(f"Duplicate tar member: {item.name}")
            members[key] = item
            total += item.size
            if total > 1024 * 1024 * 1024 or len(members) > 20000:
                raise ValueError("Archive exceeds reviewed bounds")
        required = list(BINS) + ["README.md", "CREDITS.md", "LICENSE-MIT", "LICENSE-APACHE", "catalog.json"]
        required += [f"assets/{name}/deskpet.xml" for name in PACKS]
        for name in required:
            item = members.get(f"{stem}/{name}".casefold())
            if not item or not item.isfile() or not item.size:
                raise ValueError(f"Missing required archive file: {name}")
            if name in BINS and not item.mode & 0o111:
                raise ValueError(f"Non-executable {name}")
        if not any(k.startswith(f"{stem}/catalog_icons/".casefold()) and v.isfile() for k, v in members.items()):
            raise ValueError("Missing catalog icons")


def verified_assets(release, version):
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version):
        raise ValueError("Stable numeric version required")
    if release["tag_name"] != "v" + version or release["draft"] or release["prerelease"] or not release["published_at"]:
        raise ValueError("Expected published stable release")
    assets = {a["name"]: a for a in release["assets"]}
    if len(assets) != len(release["assets"]):
        raise ValueError("Duplicate asset names")
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for platform, target in TARGETS.items():
            stem = f"diypets-{target}"
            name = stem + ".tar.gz"
            base = f"https://github.com/{REPO}/releases/download/v{version}/"
            for filename in (name, name + ".sha256"):
                if assets[filename]["browser_download_url"] != base + filename:
                    raise ValueError("Unexpected asset URL")
            data = fetch(base + name)
            checksum = fetch(base + name + ".sha256").decode("ascii").split()
            digest = hashlib.sha256(data).hexdigest()
            if (len(checksum) != 2 or checksum[0].lower() != digest or checksum[1].lstrip("*") != name
                    or len(data) != assets[name]["size"] or assets[name].get("digest") != "sha256:" + digest):
                raise ValueError(f"Release hash, checksum file or asset metadata mismatch: {name}")
            path = Path(tmp) / name
            path.write_bytes(data)
            verify_tar(path, stem)
            result[platform] = {"url": base + name, "sha256": digest}
    return result


def formula(version, assets):
    return f'''class Diypets < Formula
  desc "Desktop mascot engine with pet studio and MCP server"
  homepage "https://shivammahajan.com/diypets/"
  version "{version}"
  license any_of: ["MIT", "Apache-2.0"]

  on_macos do
    depends_on arch: :arm64
    url "{assets['mac']['url']}"
    sha256 "{assets['mac']['sha256']}"
  end

  on_linux do
    depends_on arch: :x86_64
    url "{assets['linux']['url']}"
    sha256 "{assets['linux']['sha256']}"
  end

  def install
    %w[diypets diypets-settings diypets-creator].each do |name|
      odie "Missing executable: #{{name}}" unless (buildpath/name).file? && (buildpath/name).executable?
    end
    %w[assets catalog_icons].each do |name|
      odie "Missing asset directory: #{{name}}" unless (buildpath/name).directory?
    end
    libexec.install "diypets", "diypets-settings", "diypets-creator", "assets", "catalog_icons", "catalog.json"
    prefix.install "LICENSE-MIT", "LICENSE-APACHE", "CREDITS.md"
    %w[diypets diypets-settings diypets-creator].each do |name|
      bin.install_symlink libexec/name
    end
  end

  def caveats
    on_linux do
      "Requires compatible system GTK 3, Ayatana AppIndicator and desktop graphics libraries. Tested on Ubuntu 24.04."
    end
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/diypets --version")
    system bin/"diypets", "--check-builtins"
    system bin/"diypets-settings", "--check-builtins"
    assert_predicate bin/"diypets-creator", :executable?
    assert_predicate libexec/"catalog.json", :file?
  end
end
'''


def pkgbuild(version, source_url, source_sha):
    return f'''# Maintainer: Shivam Mahajan
pkgname=diypets
pkgver={version}
pkgrel=1
pkgdesc='Desktop mascot engine with pet studio and MCP server'
arch=('x86_64')
url='https://shivammahajan.com/diypets/'
license=('MIT OR Apache-2.0')
depends=('glibc' 'gcc-libs' 'gtk3' 'libayatana-appindicator' 'libx11' 'libxcb' 'libxkbcommon' 'libxkbcommon-x11' 'libglvnd' 'wayland' 'xdotool')
conflicts=('diypets-bin')
makedepends=('rust' 'cargo' 'pkgconf')
options=('!strip' '!debug' '!lto')
source=("diypets-$pkgver.tar.gz::{source_url}")
sha256sums=('{source_sha}')

prepare() {{
  cd "$srcdir/diypets-$pkgver"
  cargo fetch --locked --target host-tuple
}}

build() {{
  cd "$srcdir/diypets-$pkgver"
  cargo build --frozen --release --bins
}}

check() {{
  cd "$srcdir/diypets-$pkgver"
  target/release/diypets --check-builtins
  target/release/diypets-settings --check-builtins
}}

package() {{
  cd "$srcdir/diypets-$pkgver"
  local name
  install -d "$pkgdir/usr/lib/diypets" "$pkgdir/usr/bin"
  for name in diypets diypets-settings diypets-creator; do
    install -Dm755 "target/release/$name" "$pkgdir/usr/lib/diypets/$name"
    ln -s "../lib/diypets/$name" "$pkgdir/usr/bin/$name"
  done
  install -d "$pkgdir/usr/lib/diypets/assets"
  for name in dog polar_bear goat stegosaurus highland_cow; do
    cp -a "assets/$name" "$pkgdir/usr/lib/diypets/assets/"
  done
  cp -a catalog_icons catalog.json "$pkgdir/usr/lib/diypets/"
  install -Dm644 LICENSE-MIT "$pkgdir/usr/share/licenses/$pkgname/LICENSE-MIT"
  install -Dm644 LICENSE-APACHE "$pkgdir/usr/share/licenses/$pkgname/LICENSE-APACHE"
  install -Dm644 CREDITS.md "$pkgdir/usr/share/doc/$pkgname/CREDITS.md"
}}
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="")
    parser.add_argument("--out", type=Path, default=Path("candidate"))
    args = parser.parse_args()
    if args.version and not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        parser.error("Use numeric stable version")
    endpoint = f"tags/v{args.version}" if args.version else "latest"
    release = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/{endpoint}"))
    version = release["tag_name"].removeprefix("v")
    assets = verified_assets(release, version)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "Formula").mkdir()
    (args.out / "aur").mkdir()
    (args.out / "Formula/diypets.rb").write_text(formula(version, assets), encoding="utf-8")
    source_url = f"https://github.com/{REPO}/archive/refs/tags/v{version}.tar.gz"
    source = fetch(source_url)
    source_sha = hashlib.sha256(source).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "source.tar.gz"
        path.write_bytes(source)
        with tarfile.open(path, "r:gz") as archive:
            files = {m.name: m for m in archive}
            for name in ("Cargo.toml", "Cargo.lock", "src/bin/diypets.rs", "LICENSE-MIT", "LICENSE-APACHE"):
                item = files.get(f"diypets-{version}/{name}")
                if not item or not item.isfile() or not item.size:
                    raise ValueError(f"Missing source member {name}")
            lock = archive.extractfile(files[f"diypets-{version}/Cargo.lock"]).read()
            if b'source = "git+' in lock:
                raise ValueError("Git dependency requires explicit Nix output hash")
    (args.out / "nix").mkdir()
    (args.out / "nix/Cargo.lock").write_bytes(lock)
    template = (Path(__file__).resolve().parent.parent / "nix" / "package.nix.in").read_text(encoding="utf-8")
    rendered = template.replace("@VERSION@", version).replace("@SOURCE_URL@", source_url).replace("@SOURCE_HASH@", "sha256-" + base64.b64encode(bytes.fromhex(source_sha)).decode("ascii"))
    (args.out / "nix/package.nix").write_text(rendered, encoding="utf-8")
    (args.out / "aur/PKGBUILD").write_text(pkgbuild(version, source_url, source_sha), encoding="utf-8")
    evidence = {"version": version, "assets": assets, "source": {"url": source_url, "sha256": source_sha}}
    (args.out / "release-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
