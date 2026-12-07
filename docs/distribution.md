# Distribution release verification

The existing published formula stays unchanged until the candidate passes installation checks. This PR does not list a new package in AUR or Homebrew/core.

Run the workflow to fetch the current published stable release and validate both archives against the release checksum files and GitHub asset digests. The candidate retains all three executables and the release assets in a single libexec directory. The workflow tests the candidate on Apple Silicon macOS, Ubuntu x86_64, and an Arch Linux container. AUR's .SRCINFO is produced by makepkg rather than hand-written. Native GUI rendering, upgrade tests and clean hardware permission tests are separate gates.

After all three jobs succeed, commit the exact generated Formula/diypets.rb from the artifact, review the diff, and merge. For AUR, check package-name availability and policy before pushing only PKGBUILD and .SRCINFO using the maintainer's AUR account and SSH key. Do not upload built binary archives to AUR. The daily schedule generates verified candidates; it does not yet publish automatically.

Clickless is intentionally not generated until its own published stable macOS and Linux archives exist and its permissions/desktop limitations are documented. Do not substitute expiring CI artifacts.

References: https://docs.brew.sh/Formula-Cookbook and https://wiki.archlinux.org/title/AUR_submission_guidelines.

## Confirmed v0.4.3 compatibility findings

The published Linux binary imports GLIBC_2.43 and libxdo.so.3. The Ubuntu 24.04 Homebrew gate failed and Arch's xdotool now provides libxdo.so.4. Do not bypass these with symlinks or substitute an unpublished build. The Arch candidate is therefore a native source package named `diypets` (not `diypets-bin`), compiling with current Arch libraries. The Linux Homebrew gate stays blocking pending a new compatible stable release. The Windows release-hardening PR already pins Ubuntu 24.04 and audits glibc <= 2.39; it must pass all release gates before the next release. The independent download metrics job records observed GitHub asset counters and crates.io crate downloads; checksum/skill assets are separated from executable archives. Counts include automated downloads and upgrades and are not unique users.

The native Arch source build passed on run 47916886239, including installed executable dependency and mascot checks and package removal. The next gate uses namcap on both PKGBUILD and the built package; errors are blocking. A separate live AUR RPC lookup checks name collisions. Review nonblocking namcap warnings before actual submission; no SSH writes happen in this workflow. The package license is expressed as the upstream SPDX alternative `MIT OR Apache-2.0`.

## Nixpkgs candidate

An independent x86_64-linux source derivation uses the exact archive SHA256 and Cargo.lock extracted from that archive. Git dependencies fail closed until explicitly hashed. CI records an immutable Nixpkgs revision, builds using the source lockfile, runs upstream tests and installed-program smoke checks, and audits dynamic dependencies. Nixpkgs requires accountable human review and disclosure of substantial automation (https://github.com/NixOS/nixpkgs/blob/master/CONTRIBUTING.md). No upstream PR is opened by CI. Review the final recipe, maintainer metadata, and sandbox/test results before submission.

## Guarded recurring promotion

The daily schedule and manual workflow always collect metrics and validate packages. The manual Promote input defaults false. Only main can propose Homebrew updates or publish AUR, and both channels default disabled. Set BREW_AUTO_PROPOSE=true after permitting Actions to create PRs; a deterministic branch/PR is created only after both Homebrew OS tests pass. It never merges. GitHub may require approval of workflow-created PR checks. Set AUR_AUTO_PUBLISH=true only after configuring a protected aur environment with AUR_SSH_KEY (dedicated key), AUR_KNOWN_HOSTS (verified official AUR host key, not blind ssh-keyscan), and AUR_MAINTAINER (real account login). Verify https://wiki.archlinux.org/title/AUR_submission_guidelines and ownership first. The AUR job compares the tested recipe and .SRCINFO against generated evidence, refuses foreign ownership, unexpected files, rollback or same-version mutation, and pushes only those two files without force. No credentials are available to PR verification jobs. Nixpkgs remains human-reviewed; no automated upstream submission. Daily metric artifacts retain 90 days. Enable flags only after owner review; no account creation or credential injection is performed by this PR.
