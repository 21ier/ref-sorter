#!/bin/bash
# ref-sorter 설치 도우미 — Claude 없이 Gemini로 레퍼런스를 자동 정리하는 방식 (macOS 14+)
#   터미널에 한 줄:  curl -fsSL https://raw.githubusercontent.com/21ier/ref-sorter/main/install.sh | bash
#   또는 받은 폴더에서 '설치.command' 더블클릭
# 다시 실행하면 프로그램만 새 버전으로 바뀌고, 레퍼런스·설정·API 키는 그대로예요.
set -eo pipefail
REPO="21ier/ref-sorter"
BRANCH="${REF_SORTER_BRANCH:-main}"

echo "레퍼런스 자동 정리(ref-sorter) 설치를 시작해요."
if [ "$(uname)" != "Darwin" ]; then echo "macOS에서만 쓸 수 있어요."; exit 1; fi
ver="$(sw_vers -productVersion)"; major="${ver%%.*}"
if [ "$major" -lt 14 ]; then echo "macOS 14 이상이 필요해요(지금 $ver)."; exit 1; fi
clt_ready() {   # 애플 명령어 도구(python3 포함)가 쓸 수 있는 상태인지
  if [ -n "${REF_SORTER_TEST_CLT_FLAG:-}" ]; then [ -e "$REF_SORTER_TEST_CLT_FLAG" ]; return; fi   # 시험용
  xcode-select -p >/dev/null 2>&1 && /usr/bin/python3 -c "" >/dev/null 2>&1
}
if ! clt_ready; then
  echo
  echo "먼저 애플의 '명령어 도구(Command Line Tools)'가 필요해요."
  echo "곧 뜨는 창에서 [설치]를 누르세요. 설치가 끝날 때까지 여기서 기다렸다가 자동으로 이어서 진행해요(보통 5~15분)."
  echo "창을 닫았거나 취소했다면 Ctrl-C로 멈추고, 나중에 이 설치를 다시 실행하면 돼요."
  [ -n "${REF_SORTER_TEST_CLT_FLAG:-}" ] || xcode-select --install >/dev/null 2>&1 || true
  poll="${REF_SORTER_TEST_POLL:-10}"; i=0
  until clt_ready; do
    sleep "$poll"; i=$((i + 1))
    if [ $((i % 6)) -eq 0 ]; then echo "  …명령어 도구 설치를 기다리는 중"; fi
    if [ $((i * poll)) -ge 3600 ]; then
      echo "한 시간이 지나도 설치가 끝나지 않았어요. 설치가 끝난 뒤 이 설치를 다시 실행해 주세요."; exit 1
    fi
  done
  echo "명령어 도구 준비 완료 ✓"
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" 2>/dev/null && pwd || true)"
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "$here/scripts/refsort.py" ]; then
  SRC="$here"                      # 받은 폴더 안에서 실행
else
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  echo "필요한 파일을 내려받는 중…"
  curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" | tar -xz -C "$tmp"
  SRC="$(find "$tmp" -mindepth 1 -maxdepth 1 -type d | head -1)"
fi

# curl | bash 로 실행하면 표준 입력이 스크립트라서, 질문에 답할 수 있게 터미널을 직접 연결한다
if [ ! -t 0 ] && (exec </dev/tty) 2>/dev/null; then
  /usr/bin/python3 "$SRC/scripts/refsort.py" setup --from "$SRC" "$@" </dev/tty
else
  /usr/bin/python3 "$SRC/scripts/refsort.py" setup --from "$SRC" "$@"
fi
