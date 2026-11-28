#!/bin/bash
# scripts/refimg 를 유니버설(Apple Silicon + Intel)로 빌드하고 소스 도장(scripts/refimg.sha256)을 남긴다.
# 배포 전에 매번 실행: refsort.py 는 도장이 scripts/refimg.swift 와 맞으면 동봉된 바이너리를 그대로 쓴다(컴파일러 불필요).
set -euo pipefail
cd "$(dirname "$0")/.."
MIN="${MIN_MACOS:-14.0}"   # 더 낮추면 Intel 쪽 링크에 Swift 호환 라이브러리가 필요해 최신 CLT에서 실패할 수 있음
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
swiftc -O -target "arm64-apple-macos$MIN" -o "$tmp/refimg-arm64" scripts/refimg.swift
swiftc -O -target "x86_64-apple-macos$MIN" -o "$tmp/refimg-x86_64" scripts/refimg.swift
lipo -create -output scripts/refimg "$tmp/refimg-arm64" "$tmp/refimg-x86_64"
shasum -a 256 scripts/refimg.swift | cut -d' ' -f1 > scripts/refimg.sha256
lipo -info scripts/refimg
