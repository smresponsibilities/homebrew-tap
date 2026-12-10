class ClicklessLinux < Formula
  desc "Keyboard-driven pointer controller (experimental X11 backend)"
  homepage "https://shivammahajan.com/clickless/"
  url "https://github.com/smresponsibilities/clickless/releases/download/v0.1.3/Clickless-linux-x64.tar.gz"
  version "0.1.3"
  sha256 "c3d6cba84b39b6157116afcaaa1350578ee903d0fe8f65337878e99c2558be9b"
  license any_of: ["MIT", "Apache-2.0"]

  depends_on :linux
  depends_on arch: :x86_64

  def install
    bin.install "clickless", "clicklessctl", "clickless-settings"
    (share/"applications").install "clickless.desktop"
    (share/"icons").install "icons/hicolor"
  end

  test do
    assert_match "clickless 0.1.3", shell_output("#{bin}/clicklessctl --version")
  end

  def caveats
    "Requires a compatible X11 session, system libraries and input-device permissions."
  end
end
