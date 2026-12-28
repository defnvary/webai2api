#!/usr/bin/env bash
# Build in a fresh, private artifact directory; never overwrite an existing dist.
# A prepared manifest pins local bytes only. This script does not publish them.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
case "$(uname -s):$(uname -m)" in
  Linux:x86_64) spec=packaging/magpie-linux.spec; platform=linux-x64 ;;
  MINGW*:x86_64|MSYS*:x86_64|CYGWIN*:x86_64) spec=webai2api.spec; platform=win64 ;;
  *) printf '%s\n' 'Sidecar builds require Linux x64 or Windows x64 (Git Bash).' >&2; exit 1 ;;
esac
PY="${WEBAI2API_BUILD_PYTHON:-}"
if [[ -z "$PY" ]]; then
  for candidate in "$ROOT/.venv-p0/bin/python" "$ROOT/.venv/bin/python" \
                   "$ROOT/.venv-p0/Scripts/python.exe" "$ROOT/.venv/Scripts/python.exe" python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then PY="$candidate"; break; fi
  done
fi
if [[ -z "$PY" ]]; then printf '%s\n' "找不到 Python 解释器" >&2; exit 1; fi
if [[ "$platform" == linux-x64 ]]; then
  "$PY" -c 'import webview.platforms.gtk' || {
    printf '%s\n' 'Use the system Python venv with --system-site-packages and install GTK 3 / WebKit2GTK 4.1.' >&2
    exit 1
  }
fi
"$PY" -B scripts/check_versions.py --strict
if [[ $# -gt 0 ]]; then
  OUT="$1"
  if [[ -e "$OUT" ]]; then printf '%s\n' "产物目录必须是新的独立目录: $OUT" >&2; exit 1; fi
  mkdir -p "$OUT"
else
  mkdir -p "$ROOT/artifacts"
  OUT="$(mktemp -d "$ROOT/artifacts/sidecar-XXXXXXXX")"
fi
OUT="$(cd "$OUT" && pwd)"
printf '%s\n' "== 构建 sidecar → $OUT =="
"$PY" -m PyInstaller "$spec" --noconfirm --distpath "$OUT/dist" --workpath "$OUT/build"
version="$("$PY" -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
archive="$OUT/webai2api-sidecar-$version-$platform.zip"
"$PY" -B plugin/scripts/archive-sidecar.py "$OUT/dist/webai2api" "$archive"
"$PY" -B scripts/stage_release.py --dist "$OUT" --plugin-manifest "$OUT/release-manifest.json"
node plugin/scripts/check-plugin.mjs --require-assets --manifest "$OUT/release-manifest.json" --sidecar-archive "$archive"
printf '%s\n' "本地产物已核验（未签名/未发布）: $OUT" "发布插件前，把该目录的 release-manifest.json 装入待打包插件，再运行 --require-assets。"
