cask "clickless" do
  version "0.1.3"
  sha256 "45219f2ef4965e082248682180066ab79b19a019d942ae8d67e2bb9bf742f935"

  url "https://github.com/smresponsibilities/clickless/releases/download/v#{version}/Clickless-macos.zip"
  name "Clickless"
  desc "Keyboard-driven pointer controller"
  homepage "https://shivammahajan.com/clickless/"

  depends_on macos: ">= :big_sur"

  app "Clickless.app"
  binary "#{appdir}/Clickless.app/Contents/MacOS/Clickless", target: "clickless"
  binary "#{appdir}/Clickless.app/Contents/MacOS/clicklessctl"
  binary "#{appdir}/Clickless.app/Contents/MacOS/clickless-settings"

  caveats "Ad-hoc signed, not notarized. Requires macOS Accessibility permission."
end
