#!/bin/sh
# Installs Retake: https://github.com/nodetool-ai/retake
#
#   curl -fsSL https://nodetool-ai.github.io/retake/install.sh | sh
#
# Download the verified desktop release. Use RETAKE_INSTALL=source for a local build.
set -eu

BLOOD_VERSION=0.0.29
WGPU_VERSION=v29.0.1.1
LINUX_PACKAGES="git curl unzip clang-19 lld-19 pkg-config libwayland-dev libxkbcommon-dev libxcb1-dev libxcb-randr0-dev libfreetype-dev libharfbuzz-dev libfontconfig-dev fonts-inter fonts-dejavu-core zenity"
REPO=${RETAKE_REPO:-https://github.com/nodetool-ai/retake.git}

say() { printf '%s\n' "$*"; }
die() { printf 'retake: %s\n' "$*" >&2; exit 1; }

link_skill() {
  skills=$1
  link=$skills/retake
  mkdir -p "$skills"
  if [ -e "$link" ] && [ ! -L "$link" ]; then
    say "  $link is a folder of yours. I left it alone."
    return
  fi
  rm -f "$link"
  ln -s "$DIR" "$link"
  say "  $link"
}

# Linux needs a compiler and the desktop development packages. This script does not use sudo.
check_linux() {
  for tool in git curl unzip; do
    command -v $tool >/dev/null || die "Install $tool first."
  done
  CLANG=
  for c in clang clang-23 clang-22 clang-21 clang-20 clang-19; do
    if command -v $c >/dev/null && [ "$($c -dumpversion | cut -d. -f1)" -ge 19 ]; then CLANG=$(command -v $c); break; fi
  done
  missing=
  for h in wayland-client.h xkbcommon/xkbcommon.h xcb/xcb.h xcb/randr.h fontconfig/fontconfig.h \
    freetype2/ft2build.h harfbuzz/hb.h; do
    [ -e "/usr/include/$h" ] || missing="$missing $h"
  done
  if [ -z "$CLANG" ]; then
    missing="$missing clang-19"
  fi
  if ! command -v zenity >/dev/null && ! command -v kdialog >/dev/null; then
    say "For the export folder picker, install Zenity or KDialog."
  fi
  [ -z "$missing" ] || die "Some packages are missing:$missing
On Debian or Ubuntu, run: sudo apt-get install $LINUX_PACKAGES
On another system, install the packages with the same content."
  if [ ! -e /usr/local/lib/libwgpu_native.so ] || [ ! -e /usr/local/include/webgpu/wgpu.h ]; then
    die "The GPU library wgpu-native is missing. This command puts it in /usr/local:
  curl -fsSL https://nodetool-ai.github.io/retake/install.sh | sudo sh -s -- --gpu-library
Then run this script again."
  fi
  # The window needs Clang 19 or newer, and \`clang\` can be older.
  BLOOD_CC=$CLANG
  export BLOOD_CC
}

# Puts the GPU library of the window in /usr/local, the place where Blood accepts it. Needs root.
gpu_library() {
  [ "$(uname -s)" = Linux ] || die "Only Linux needs the GPU library."
  case "$(uname -m)" in
    x86_64) sum=95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a ;;
    aarch64) sum=015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a ;;
    *) die "There is no GPU library for $(uname -m)." ;;
  esac
  gpu=$(mktemp -d)
  trap 'rm -rf "$gpu"' EXIT
  curl -fsSL --retry 4 --connect-timeout 30 -o "$gpu/wgpu.zip" "https://github.com/gfx-rs/wgpu-native/releases/download/$WGPU_VERSION/wgpu-linux-$(uname -m)-release.zip"
  echo "$sum  $gpu/wgpu.zip" | sha256sum -c - >/dev/null || die "The GPU library has a wrong checksum."
  unzip -q "$gpu/wgpu.zip" -d "$gpu"
  mkdir -p /usr/local/include/webgpu /usr/local/lib
  install -m 644 "$gpu"/include/webgpu/*.h /usr/local/include/webgpu/
  install -m 755 "$gpu/lib/libwgpu_native.so" /usr/local/lib/
  say "The GPU library wgpu-native $WGPU_VERSION is in /usr/local."
}

install_binary() {
  case "$(uname -sm)" in
    "Darwin arm64")
      [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ] || die "Retake needs macOS 15 or newer."
      target=macos-arm64 ;;
    "Linux x86_64") target=linux-x64 ;;
    "Linux aarch64") target=linux-arm64 ;;
    *) die "No desktop release for $(uname -sm). On Windows x64 use install.ps1." ;;
  esac
  DIR=${RETAKE_DIR:-$HOME/retake}
  case "$DIR" in /*) ;; *) DIR="$(pwd -P)/$DIR" ;; esac
  if [ -e "$DIR" ] || [ -L "$DIR" ]; then
    die "$DIR already exists. Set RETAKE_DIR to a new folder to keep your projects and install side by side."
  fi
  base=https://github.com/nodetool-ai/retake/releases
  if [ -n "${RETAKE_VERSION:-}" ]; then base="$base/download/$RETAKE_VERSION"; else base="$base/latest/download"; fi
  base=${RETAKE_RELEASE_URL:-$base}
  file=Retake-$target.tar.gz
  parent=$(dirname "$DIR")
  mkdir -p "$parent"
  tmp=$(mktemp -d "$parent/.retake.XXXXXXXX")
  trap 'rm -rf "$tmp"' EXIT
  say "Downloading $file"
  for part in SHA256SUMS "$file"; do
    curl -fsSL --retry 3 --connect-timeout 30 -o "$tmp/$part" "$base/$part" ||
      die "Cannot download $part. Check the release version or set RETAKE_INSTALL=source to build locally."
  done
  expected=$(awk -v file="$file" 'NF==2 && $2==file {print $1}' "$tmp/SHA256SUMS")
  if command -v sha256sum >/dev/null; then actual=$(sha256sum < "$tmp/$file")
  else actual=$(shasum -a 256 < "$tmp/$file"); fi
  [ "$expected" = "${actual%% *}" ] || die "Wrong or missing checksum for $file."
  tar -xzf "$tmp/$file" -C "$tmp"
  for program in retake retake-app renderers/starter/render; do
    [ -x "$tmp/Retake/build/$program" ] || die "Incomplete release: $program"
  done
  [ ! -e "$DIR" ] && [ ! -L "$DIR" ] || die "$DIR already exists."
  mv "$tmp/Retake" "$DIR"
  if ! "$DIR/build/retake" help >/dev/null; then
    say "The verified files remain in $DIR. This release has no publisher signature."
    case "$target" in
      macos-*) say "If macOS blocked launch, review Privacy & Security in System Settings. Only approve files you trust." ;;
      linux-*) say "Check runtime dependencies and whether the installation drive allows execution." ;;
    esac
    die "See $DIR/README.md for launch help. Retry with $DIR/build/retake help."
  fi
  link_skill "$HOME/.agents/skills"
  if [ -d "$HOME/.claude" ]; then link_skill "$HOME/.claude/skills"; fi
  say "Ready in $DIR. Start a new agent session or run:"
  say "cd \"$DIR\" && build/retake open songs/how-low-60s"
}

main() {
  case "${1:-}" in
    --rebuild) RETAKE_DIR=$(pwd -P) ;;
    --source) ;;
    "") if [ "${RETAKE_INSTALL:-binary}" != source ]; then install_binary; return; fi ;;
    --binary) install_binary; return ;;
    --linux-packages) echo "$LINUX_PACKAGES"; return ;;
    --gpu-library) gpu_library; return ;;
    *) die "Use --binary or --source." ;;
  esac
  case "$(uname -sm)" in
    "Darwin arm64")
      [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ] || die "Retake needs macOS 15 or newer."
      xcode-select -p >/dev/null 2>&1 || die "Retake needs the Xcode Command Line Tools. Run: xcode-select --install" ;;
    "Linux x86_64" | "Linux aarch64") check_linux ;;
    *) die "Retake runs on macOS (Apple silicon), Linux (x86-64, arm64) and Windows (x86-64: use install.ps1)." ;;
  esac
  [ -n "${HOME:-}" ] || die "HOME is not set."
  DIR=${RETAKE_DIR:-$HOME/retake}
  # Started from a copy of Retake: use that copy.
  if [ -z "${RETAKE_DIR:-}" ] && [ -f ./cli/main.blood ] && [ -f ./docs/install.sh ]; then DIR=$(pwd -P); fi

  blood=$HOME/.blood/toolchains/v$BLOOD_VERSION/blood
  if [ ! -x "$blood" ]; then
    say "Installing the Blood compiler $BLOOD_VERSION"
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL --retry 4 --connect-timeout 30 -o "$tmp/install.sh" "https://raw.githubusercontent.com/anomalyco/blood/v$BLOOD_VERSION/tools/install/install.sh"
    # A Blood that is already there stays the default.
    if [ -e "$HOME/.blood/bin/blood" ]; then
      sh "$tmp/install.sh" --version "$BLOOD_VERSION" --no-default >/dev/null
    else
      sh "$tmp/install.sh" --version "$BLOOD_VERSION" >/dev/null
    fi
  fi

  if [ "$DIR" = "$(pwd -P)" ]; then
    say "Using this copy: $DIR"
  elif [ -d "$DIR/.git" ]; then
    say "Updating $DIR"
    git -C "$DIR" pull --quiet --ff-only || die "Could not update $DIR. Your changes there are safe. Commit or move them, then run this again."
  elif [ -e "$DIR" ]; then
    die "$DIR exists and is not Retake. Set RETAKE_DIR to another folder."
  else
    say "Downloading Retake to $DIR"
    git clone --quiet --depth 1 "$REPO" "$DIR"
  fi

  say "Building (less than a minute)"
  cd "$DIR"
  mkdir -p build
  BLOOD_CPU=${BLOOD_CPU:-native}
  export BLOOD_CPU
  "$blood" pkg fetch >/dev/null
  # Finish both builds before replacing either running program.
  "$blood" build --release retake.cli.main -o build/retake.new >/dev/null
  "$blood" build --release retake.app.main -o build/retake-app.new >/dev/null
  mv build/retake-app.new build/retake-app
  mv build/retake.new build/retake
  if [ "${1:-}" = --rebuild ]; then return 0; fi

  say "Linking the skill"
  link_skill "$HOME/.agents/skills"
  if [ -d "$HOME/.claude" ]; then link_skill "$HOME/.claude/skills"; fi

  say ""
  say "Retake is ready. It is in $DIR"
  say "Start a new agent session and say: open Retake"
}

main "$@"
