#!/usr/bin/env bash
# Research Hub — build (and optionally launch) the native macOS 26 Liquid Glass client.
#
#   bash clients/macos/build_and_run.sh                 # build native SwiftUI macOS 26 app + launch
#   bash clients/macos/build_and_run.sh --build-only    # CI: compile, do not launch
#   bash clients/macos/build_and_run.sh --legacy-webview # build legacy AppKit/WKWebView shell
#   RH_URL=https://rh.example.com bash clients/macos/build_and_run.sh
#   bash clients/macos/build_and_run.sh --start-server  # boot server if not running
#
# The app bundle is written to clients/macos/ResearchHub.app (git-ignored).

set -euo pipefail
cd "$(dirname "$0")"

BUILD_ONLY=0
START_SERVER=0
LEGACY_WEBVIEW=0
URL_ARG="${RH_URL:-}"

usage() {
  cat <<'EOF'
Research Hub macOS 26 Liquid Glass Native Client

Usage: bash clients/macos/build_and_run.sh [options]

Options:
  --build-only        compile ResearchHub.app and exit (no GUI launch)
  --start-server      start `python3 -m server.app` if /api/health is not up
  --legacy-webview    build the legacy AppKit + WKWebView shell (ResearchHub.swift)
  --url URL           connect to server URL (default: http://127.0.0.1:8765)
  -h, --help          show this help

Environment:
  RH_URL              same as --url (CLI wins)
  RH_SERVER_ROOT      repository root for --start-server (default: two levels up)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build-only)
      BUILD_ONLY=1
      shift
      ;;
    --start-server)
      START_SERVER=1
      shift
      ;;
    --legacy-webview)
      LEGACY_WEBVIEW=1
      shift
      ;;
    --url)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "error: --url requires a value" >&2
        exit 2
      fi
      URL_ARG="$2"
      shift 2
      ;;
    --url=*)
      URL_ARG="${1#*=}"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if ! command -v swiftc >/dev/null 2>&1; then
  echo "error: swiftc not found. Install Xcode 26+ or Command Line Tools." >&2
  exit 2
fi

PLIST="$PWD/Info.plist"
APP_BUNDLE="$PWD/ResearchHub.app"
CONTENTS="$APP_BUNDLE/Contents"
MACOS_DIR="$CONTENTS/MacOS"
RESOURCES_DIR="$CONTENTS/Resources"
BINARY="$MACOS_DIR/ResearchHub"
APPLE_SOURCES_DIR="$(cd "$PWD/../apple/Sources/ResearchHubApp" && pwd)"

mkdir -p "$MACOS_DIR" "$RESOURCES_DIR"
cp -f "$PLIST" "$CONTENTS/Info.plist"
printf 'APPL????' > "$CONTENTS/PkgInfo"

BUILD_CACHE="$PWD/.build"
mkdir -p "$BUILD_CACHE/module-cache"
TMP_BINARY="$MACOS_DIR/.ResearchHub.build"

if [[ "$LEGACY_WEBVIEW" -eq 1 ]]; then
  SOURCE="$PWD/ResearchHub.swift"
  echo "→ compiling legacy WebKit wrapper (ResearchHub.swift)"
  swiftc \
    -swift-version 5 \
    -parse-as-library \
    -O \
    -whole-module-optimization \
    -module-cache-path "$BUILD_CACHE/module-cache" \
    -framework AppKit \
    -framework WebKit \
    -o "$TMP_BINARY" \
    "$SOURCE"
else
  # Prefer MacOSX26 SDK when compiling via CLT (ensures SwiftUI @State & macOS 26 glassEffect() compile cleanly without Xcode macro plugin)
  SDK_ARGS=()
  if [[ -d "/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk" ]] && ! xcodebuild -version >/dev/null 2>&1; then
    SDK_ARGS=(-sdk "/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk")
  elif [[ -d "/Library/Developer/CommandLineTools/SDKs/MacOSX26.sdk" ]] && ! xcodebuild -version >/dev/null 2>&1; then
    SDK_ARGS=(-sdk "/Library/Developer/CommandLineTools/SDKs/MacOSX26.sdk")
  fi

  ARCH="$(uname -m)"
  TARGET_TRIPLE="${ARCH}-apple-macosx26.0"

  echo "→ compiling native macOS 26 Liquid Glass SwiftUI app ($TARGET_TRIPLE)"
  swiftc \
    -swift-version 6 \
    -parse-as-library \
    -O \
    -whole-module-optimization \
    -target "$TARGET_TRIPLE" \
    "${SDK_ARGS[@]}" \
    -module-cache-path "$BUILD_CACHE/module-cache" \
    -framework SwiftUI \
    -framework AppKit \
    -framework Foundation \
    -o "$TMP_BINARY" \
    "$APPLE_SOURCES_DIR"/*.swift
fi

mv -f "$TMP_BINARY" "$BINARY"
chmod 755 "$BINARY"

if command -v plutil >/dev/null 2>&1; then
  plutil -lint "$CONTENTS/Info.plist" >/dev/null
fi

if command -v codesign >/dev/null 2>&1; then
  if ! codesign --force --deep --sign - --timestamp=none "$APP_BUNDLE" >/dev/null 2>&1; then
    echo "warning: ad-hoc codesign failed; the app can still run locally" >&2
  fi
fi

echo "✓ built $APP_BUNDLE"

if [[ "$BUILD_ONLY" -eq 1 ]]; then
  exit 0
fi

if [[ "$START_SERVER" -eq 1 ]]; then
  ROOT="${RH_SERVER_ROOT:-$(cd "$PWD/../.." && pwd)}"
  if [[ ! -f "$ROOT/server/app.py" ]]; then
    echo "warning: --start-server set but $ROOT/server/app.py was not found" >&2
  elif ! curl -fsS --max-time 1 "http://127.0.0.1:8765/api/health" >/dev/null 2>&1; then
    mkdir -p "$HOME/.research_hub"
    LOG="$HOME/.research_hub/macos_server.log"
    echo "→ starting Research Hub server (log: $LOG)"
    (
      cd "$ROOT"
      nohup python3 -m server.app >>"$LOG" 2>&1 &
      echo $! > "$HOME/.research_hub/macos_server.pid"
    )
    for _ in $(seq 1 40); do
      if curl -fsS --max-time 1 "http://127.0.0.1:8765/api/health" >/dev/null 2>&1; then
        echo "✓ server is up"
        break
      fi
      sleep 0.5
    done
  else
    echo "✓ server already running"
  fi
fi

if [[ -n "$URL_ARG" ]]; then
  RH_URL="$URL_ARG" open -n "$APP_BUNDLE"
else
  open -n "$APP_BUNDLE"
fi
