#!/usr/bin/env python3
"""refsort: sort design / idea references into PureRef boards.

Library layout (default ~/Pictures/레퍼런스, see `refsort.py where`):
  00_인박스/               drop zone (the Mac folder source)
  라이브러리/<category>/     sorted originals
  보드/                    generated PureRef boards (rewritten by `build`)
  .refsort/                config.json, catalog.json, pending.json, previews/, staging/, display/

Typical flow (driven by the ref-sorter Claude skill):
  ingest -> (Claude looks at each preview and labels it) -> apply labels.json -> boards rebuilt
"""
import argparse
import base64
import colorsys
import contextlib
import datetime as dt
import fcntl
import getpass
import glob
import hashlib
import html
import json
import math
import os
import plistlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import purfile  # noqa: E402

ENGINE_VERSION = "1.8.0"

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POINTER = os.environ.get("REFSORT_POINTER") or os.path.expanduser("~/.config/refsort/home")
DEFAULT_HOME = os.path.expanduser("~/Pictures/레퍼런스")
PUREREF_BIN = "/Applications/PureRef.app/Contents/MacOS/PureRef"
RENDER_PROFILE = os.path.expanduser("~/Library/Caches/refsort/pureref-profile")

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif", ".gif", ".tif", ".tiff", ".bmp", ".avif",
             ".jp2", ".psd", ".pdf"}
TEXT_EXT = {".txt", ".md", ".markdown"}
VIDEO_EXT = {".mp4", ".mov", ".m4v"}  # AVFoundation can read these: a representative frame goes on the boards
LINK_EXT = {".webloc", ".url"}
PARTIAL_EXT = {".crdownload", ".download", ".part", ".partial", ".tmp", ".icloud"}
SKIP_DIRS = {"_processed", "_정리됨", "_중복", "_오류"}
MIME_EXT = {"video/mp4": ".mp4", "video/quicktime": ".mov",
            "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif",
            "image/heic": ".heic", "image/avif": ".avif", "image/tiff": ".tiff", "application/pdf": ".pdf"}

DEFAULT_CATEGORIES = [
    {"id": "ui", "label": "UI · 웹/앱", "folder": "01_UI·웹앱", "color": "#263548",
     "desc": "디지털 제품의 화면 자체가 참고 포인트: 웹·앱 화면, 대시보드, 컴포넌트, 인터랙션",
     "subs": ["모바일 앱", "웹사이트", "랜딩 페이지", "대시보드", "온보딩", "컴포넌트", "인터랙션"],
     "not": "SNS·웹에서 본 포스터·사진·글을 캡처한 것은 그 콘텐츠의 분류로"},
    {"id": "branding", "label": "브랜딩 · 로고", "folder": "02_브랜딩·로고", "color": "#3f2a45",
     "desc": "브랜드 아이덴티티: 로고·심볼, 아이덴티티 시스템, 명함·굿즈·사인 같은 적용물 세트",
     "subs": ["로고", "심볼", "아이덴티티 시스템", "브랜드 적용물", "가이드라인"],
     "not": "패키지 단품은 product, 매장 공간은 space, 네이밍·슬로건 문장은 copy"},
    {"id": "typography", "label": "타이포그래피", "folder": "03_타이포그래피", "color": "#383838",
     "desc": "글자의 형태가 참고 포인트: 레터링, 서체·조합, 타입 중심 레이아웃, 한글 타이포",
     "subs": ["레터링", "서체 조합", "타입 레이아웃", "한글 타이포", "캘리그래피"],
     "not": "글의 내용·문장이 좋아서 모은 것은 copy"},
    {"id": "graphic", "label": "그래픽 · 편집", "folder": "04_그래픽·편집", "color": "#4a3424",
     "desc": "지면·평면 구성이 참고 포인트: 포스터, 편집·북 디자인, 레이아웃, 인포그래픽, 배너·SNS 그래픽",
     "subs": ["포스터", "북 디자인", "편집 레이아웃", "인포그래픽", "배너·SNS", "전시 그래픽"],
     "not": "책 페이지 사진이라도 문장이 포인트면 copy"},
    {"id": "illustration", "label": "일러스트 · 캐릭터", "folder": "05_일러스트·캐릭터", "color": "#24402f",
     "desc": "손이나 디지털로 그린 그림: 일러스트, 캐릭터, 컨셉 아트, 드로잉, 아이콘 세트",
     "subs": ["인물", "캐릭터", "풍경·배경", "아이콘 세트", "드로잉", "패턴 일러스트"],
     "not": "3D 렌더는 3d-motion"},
    {"id": "photo", "label": "사진", "folder": "06_사진", "color": "#213c44",
     "desc": "촬영 자체(구도·조명·색감·무드)가 참고 포인트인 사진",
     "subs": ["인물", "풍경", "정물", "거리", "무드", "조명·구도"],
     "not": "옷이 포인트면 fashion, 제품이면 product, 공간이면 space"},
    {"id": "3d-motion", "label": "3D · 모션", "folder": "07_3D·모션", "color": "#33295a",
     "desc": "3D 렌더, 모션 그래픽 스틸, 이펙트, 제너러티브 아트",
     "subs": ["3D 오브젝트", "3D 타이포", "모션 스틸", "제너러티브"]},
    {"id": "product", "label": "제품 · 패키지", "folder": "08_제품·패키지", "color": "#46401f",
     "desc": "물건의 디자인: 제품·산업 디자인, 패키지, 가구, 오브젝트",
     "subs": ["제품", "패키지", "가구", "오브젝트"]},
    {"id": "space", "label": "공간 · 건축", "folder": "09_공간·건축", "color": "#2a3540",
     "desc": "공간 경험: 인테리어, 건축, 전시·팝업, 사이니지·웨이파인딩",
     "subs": ["인테리어", "건축", "전시·팝업", "사이니지"]},
    {"id": "fashion", "label": "패션 · 뷰티", "folder": "10_패션·뷰티", "color": "#4a2533",
     "desc": "옷·스타일링·뷰티가 참고 포인트: 룩북, 코디, 디테일",
     "subs": ["룩북", "스타일링", "디테일", "뷰티"]},
    {"id": "color-texture", "label": "컬러 · 텍스처 · 패턴", "folder": "11_컬러·텍스처·패턴", "color": "#4a2e22",
     "desc": "색·질감·패턴·소재 그 자체: 팔레트, 그라디언트, 텍스처, 패턴, 소재 샘플",
     "subs": ["컬러 팔레트", "그라디언트", "텍스처", "패턴", "소재"], "order": "color"},
    {"id": "idea", "label": "아이디어 · 메모", "folder": "12_아이디어·메모", "color": "#403b1d",
     "desc": "생각과 자료: 기획 메모, 스케치, 다이어그램, 정보·팁, 링크",
     "subs": ["기획 메모", "스케치", "다이어그램", "정보·팁", "링크"],
     "not": "문장 자체가 좋아서 모은 글은 copy"},
    {"id": "copy", "label": "문구 · 카피", "folder": "13_문구·카피", "color": "#3b3b52",
     "desc": "문장 자체가 참고 포인트: 시·글귀, 산문·에세이, 카피·슬로건, 헤드라인·네이밍 (글을 찍은 사진 포함)",
     "subs": ["시·글귀", "산문·에세이", "카피·슬로건", "헤드라인·네이밍", "시 해설", "대사·인용"],
     "not": "글자 형태가 포인트면 typography, 지면 배치가 포인트면 graphic"},
    {"id": "etc", "label": "기타", "folder": "99_기타", "color": "#303030",
     "desc": "어느 분류에도 맞지 않는 것 (가능하면 쓰지 않기)", "subs": []},
]
GUIDE_NAME = "분류지침.md"
TAG_LIMITS = (2, 8)      # recommended number of tags
TITLE_MAX = 24

DEFAULT_CONFIG = {
    "version": 1,
    "inbox": "00_인박스",
    "library": "라이브러리",
    "boards": "보드",
    "sources": [{"name": "mac", "path": "00_인박스", "after_import": "move"}],
    "categories": DEFAULT_CATEGORIES,
    "boards_options": {
        "master": "00_전체",          # every reference, one coloured group per category
        "per_category": True,          # 보드/01_UI·웹앱.pur ...
        "recent": "00_최근 추가",       # references added in the last `recent_days`
        "recent_days": 14,
        "images": "link",              # "link": boards point at library files (small); "embed": self-contained
        "embed_max_px": 2560,
        "captions": "date+title",      # small text under each image: "date+title" | "date" | "none"
        "order": "date",               # inside a section: "date" (left→right = older→newer) | "color"
        "recent_style": "timeline",    # 최근 추가 board: "timeline" (one card per day) | "category"
    },
    "layout": {"block_width": 4000, "row_height": 560, "gap": 28, "columns": 3, "column_gap": 360,
               "block_gap": 360, "min_aspect": 0.45, "title_scale": 4.0, "label_scale": 2.2,
               "note_scale": 1.4, "note_wrap_units": 560},
    "ocr": True,                       # on-device text recognition (Apple Vision) for search and labelling
}


def cat_subs(c):
    """Recommended sub-categories of a category (falls back to the built-in list for older configs)."""
    if "subs" in c:
        return list(c["subs"])
    d = next((x for x in DEFAULT_CATEGORIES if x["id"] == c["id"]), None)
    return list(d.get("subs", [])) if d else []

HUE_NAMES = [(15, "빨강"), (45, "주황"), (70, "노랑"), (160, "초록"), (195, "청록"), (255, "파랑"),
             (290, "보라"), (345, "분홍"), (360, "빨강")]


# ----------------------------------------------------------------------------- helpers
def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def now_iso():
    return dt.datetime.now().replace(microsecond=0).isoformat()


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def load_json(path, default=None):
    if not os.path.exists(path):
        return json.loads(json.dumps(default)) if default is not None else None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def slug(text, limit=40):
    text = nfc(text).strip()
    text = re.sub(r"[\\/:;,*?\"'‘’“”<>|#%\n\r\t]+", " ", text)
    text = re.sub(r"\s+", "-", text).strip("-.")
    return text[:limit] or "ref"


def text_units(s):
    """Rough rendered width of PureRef note text at scale 1 (Hangul ~20, Latin ~11.5)."""
    w = 0.0
    for ch in s:
        if ch == " ":
            w += 6
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 20
        elif ch.isalnum():
            w += 11.5
        else:
            w += 8
    return w


def est_note(lines, scale, bold=False):
    if isinstance(lines, str):
        lines = [lines]
    tw = max([text_units(x) for x in lines] or [0]) * (1.08 if bold else 1.0)
    return (tw + 24) * scale, (31 + 30 * max(1, len(lines))) * scale


def wrap_units(text, max_units):
    out = []
    for para in (text or "").splitlines() or [""]:
        line, lw = "", 0.0
        for tok in re.split(r"(\s+)", para):
            if not tok:
                continue
            tw = text_units(tok)
            if tw > max_units:  # very long word: split by characters
                for ch in tok:
                    cw = text_units(ch)
                    if lw + cw > max_units and line:
                        out.append(line.rstrip())
                        line, lw = "", 0.0
                    line += ch
                    lw += cw
                continue
            if lw + tw > max_units and line.strip():
                out.append(line.rstrip())
                line, lw = tok.lstrip(), text_units(tok.lstrip())
            else:
                line += tok
                lw += tw
        out.append(line.rstrip())
    return out


def esc(s):
    return html.escape(s or "", quote=True)


# ----------------------------------------------------------------------------- image helper (Swift/ImageIO)
def refimg_bin():
    """The ImageIO/Vision helper. Rebuilt from refimg.swift only when the source changed, judged by a sha256
    stamp next to the binary (not mtimes: a git checkout or a plugin install leaves them in any order).
    A shipped universal binary with a matching stamp is used as is, so no compiler is needed."""
    b = os.path.join(SKILL_DIR, "scripts", "refimg")  # not bin/: a plugin puts bin/ on PATH
    src = os.path.join(SKILL_DIR, "scripts", "refimg.swift")
    if not os.path.exists(src):
        if os.path.exists(b):
            return b
        die("refimg 도우미가 없어요: " + src)
    stamp = b + ".sha256"
    want = hashlib.sha256(open(src, "rb").read()).hexdigest()
    have = open(stamp, encoding="utf-8").read().strip() if os.path.exists(stamp) else ""
    if os.path.exists(b) and have == want:
        return b
    os.makedirs(os.path.dirname(b), exist_ok=True)
    tmp = f"{b}.build{os.getpid()}"
    try:
        r = subprocess.run(["swiftc", "-O", "-o", tmp, src], capture_output=True, text=True)
        ok, err = r.returncode == 0, r.stderr
    except OSError as e:  # no swiftc at all
        ok, err = False, str(e)
    if ok:
        os.replace(tmp, b)
        with open(stamp, "w", encoding="utf-8") as f:
            f.write(want + "\n")
        return b
    with contextlib.suppress(OSError):
        os.remove(tmp)
    if os.path.exists(b):  # keep using the existing build rather than stopping
        return b
    die("이미지 도우미(refimg) 빌드 실패 — Xcode Command Line Tools가 필요해요(`xcode-select --install`).\n" + err[-1500:])


def refimg(*args):
    r = subprocess.run([refimg_bin(), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "refimg failed")
    out = r.stdout.strip()
    return json.loads(out) if out else None


@contextlib.contextmanager
def decodable(path):
    """Yield (path ImageIO can read, info). Falls back to sips (e.g. PDF first page)."""
    try:
        yield path, refimg("info", path)
        return
    except RuntimeError:
        pass
    tmpdir = tempfile.mkdtemp(prefix="refsort-")
    try:
        out = os.path.join(tmpdir, "page.png")
        subprocess.run(["sips", "-s", "format", "png", path, "--out", out], capture_output=True)
        if not os.path.exists(out):
            raise RuntimeError("이미지를 읽을 수 없어요: " + os.path.basename(path))
        yield out, refimg("info", out)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def fmt_from_type(t):
    return {"public.png": "PNG", "public.jpeg": "JPG", "public.heic": "HEIC", "public.heif": "HEIF",
            "org.webmproject.webp": "WEBP", "com.compuserve.gif": "GIF", "public.tiff": "TIFF",
            "com.microsoft.bmp": "BMP", "public.avif": "AVIF", "com.adobe.pdf": "PDF",
            "com.adobe.photoshop-image": "PSD"}.get(t, t.split(".")[-1].upper())


def analyze_colors(path):
    """Palette + tone tags from a 40x40 sample (k-means, k=5)."""
    with tempfile.NamedTemporaryFile(suffix=".raw", delete=False) as tf:
        raw_path = tf.name
    try:
        refimg("pixels", path, raw_path, "40")
        data = open(raw_path, "rb").read()
    finally:
        os.remove(raw_path)
    px = []
    for i in range(0, len(data), 4):
        r, g, b, a = data[i], data[i + 1], data[i + 2], data[i + 3]
        if a < 128:
            continue
        if a < 255:
            r, g, b = (min(255, c * 255 // a) for c in (r, g, b))
        px.append((r, g, b))
    if not px:
        return {"palette": [], "chromatic": False, "hue": 0.0, "lightness": 0.5, "chroma": 0.0,
                "hue_name": "", "tone_tags": ["투명"]}
    k = min(5, len(px))
    srt = sorted(px, key=lambda p: 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2])
    cents = [srt[int((i + 0.5) * len(srt) / k)] for i in range(k)]
    for _ in range(10):
        sums = [[0, 0, 0, 0] for _ in range(k)]
        for p in px:
            j = min(range(k), key=lambda c: (p[0] - cents[c][0]) ** 2 + (p[1] - cents[c][1]) ** 2 + (p[2] - cents[c][2]) ** 2)
            s = sums[j]
            s[0] += p[0]; s[1] += p[1]; s[2] += p[2]; s[3] += 1
        cents = [(s[0] / s[3], s[1] / s[3], s[2] / s[3]) if s[3] else cents[j] for j, s in enumerate(sums)]
    counts = sums
    # exact colour for flat areas (swatches, solid backgrounds): the most frequent pixel value of a cluster
    modes = [{} for _ in range(k)]
    for p in px:
        j = min(range(k), key=lambda c: (p[0] - cents[c][0]) ** 2 + (p[1] - cents[c][1]) ** 2 + (p[2] - cents[c][2]) ** 2)
        modes[j][p] = modes[j].get(p, 0) + 1
    for j, s in enumerate(counts):
        if s[3] and modes[j]:
            col, n_col = max(modes[j].items(), key=lambda kv: kv[1])
            if n_col >= 0.3 * s[3]:
                cents[j] = col
    clusters = sorted(((s[3], cents[j]) for j, s in enumerate(counts) if s[3]), reverse=True)
    total = float(len(px))
    palette, best, mean_l, mean_c = [], None, 0.0, 0.0
    for n, (r, g, b) in clusters:
        h, l, _s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        chroma = (max(r, g, b) - min(r, g, b)) / 255
        mean_l += l * n / total
        mean_c += chroma * n / total
        palette.append({"hex": "#%02x%02x%02x" % (round(r), round(g), round(b)), "share": round(n / total, 3)})
        if chroma > 0.15 and 0.12 < l < 0.92:
            score = n * chroma
            if best is None or score > best[0]:
                best = (score, h * 360)
    chromatic = best is not None and mean_c > 0.06
    hue = best[1] if best else 0.0
    tags = []
    if mean_l < 0.3:
        tags.append("다크톤")
    elif mean_l > 0.72:
        tags.append("라이트톤")
    if not chromatic:
        tags.append("모노톤")
    else:
        if mean_c > 0.42:
            tags.append("비비드")
        elif mean_l > 0.68 and mean_c < 0.35:
            tags.append("파스텔")
        if hue < 70 or hue >= 300:
            tags.append("웜톤")
        elif 160 <= hue < 280:
            tags.append("쿨톤")
    hue_name = next(name for lim, name in HUE_NAMES if hue < lim) if chromatic else "무채색"
    return {"palette": palette, "chromatic": chromatic, "hue": round(hue, 1), "lightness": round(mean_l, 3),
            "chroma": round(mean_c, 3), "hue_name": hue_name, "tone_tags": tags}


class DuplicateRef(Exception):
    pass


def pixel_sig(path):
    with tempfile.NamedTemporaryFile(suffix=".raw", delete=False) as tf:
        raw = tf.name
    try:
        refimg("pixels", path, raw, "64")
        return open(raw, "rb").read()
    finally:
        os.remove(raw)


def sig_path(lib, iid):
    return os.path.join(lib.meta, "sigs", iid + ".bin")


def item_sig(lib, it):
    """Cached 64x64 pixel signature of a catalog/pending image (computed once, kept in .refsort/sigs)."""
    p = sig_path(lib, it["id"])
    if os.path.exists(p):
        return open(p, "rb").read()
    src = lib.p(it.get("file") or it.get("staged") or "")
    if not os.path.isfile(src):
        return None
    try:
        with decodable(src) as (dec, _info):
            sig = pixel_sig(dec)
    except Exception:
        return None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(sig)
    return sig


def find_visual_duplicate(lib, sig, w, h):
    """id of an existing image with the same size and (almost) the same pixels, else None."""
    for it in list(lib.catalog["items"].values()) + list(lib.pending["items"].values()):
        if it.get("kind") != "image" or it.get("w") != w or it.get("h") != h:
            continue
        other = item_sig(lib, it)
        if other and len(other) == len(sig) and max(abs(a - b) for a, b in zip(sig, other)) <= 12:
            return it["id"]
    return None


def ocr_text(path):
    """Text found in an image by Apple Vision (Korean + English), '' when none or unavailable."""
    try:
        return (refimg("ocr", path) or {}).get("text", "").strip()
    except Exception:
        return ""


def color_key(it):
    if it.get("chromatic"):
        return (0, int(((it.get("hue", 0) + 20) % 360) // 20), -it.get("lightness", 0.5))
    return (1, 0, -it.get("lightness", 0.5))


# ----------------------------------------------------------------------------- library
def resolve_home(arg=None):
    if arg:
        return os.path.abspath(os.path.expanduser(arg))
    if os.environ.get("REFSORT_HOME"):
        return os.path.abspath(os.path.expanduser(os.environ["REFSORT_HOME"]))
    if os.path.exists(POINTER):
        p = open(POINTER, encoding="utf-8").read().strip()
        if p:
            return p
    return DEFAULT_HOME


class Lib:
    def __init__(self, home):
        self.home = home
        self.meta = os.path.join(home, ".refsort")
        cfg_path = os.path.join(self.meta, "config.json")
        if not os.path.exists(cfg_path):
            die(f"레퍼런스 라이브러리가 아직 없어요: {home}\n먼저 `refsort.py init` 을 실행하세요.")
        self.cfg_path = cfg_path
        self.cfg = load_json(cfg_path)
        self.catalog = load_json(os.path.join(self.meta, "catalog.json"), {"version": 1, "items": {}})
        self.pending = load_json(os.path.join(self.meta, "pending.json"), {"items": {}})
        self.seen = load_json(os.path.join(self.meta, "seen.json"), {})
        self._dinfo_path = os.path.join(self.meta, "display_info.json")
        self._dinfo = load_json(self._dinfo_path, {})
        self._dinfo_dirty = False
        for d in ("staging", "previews", "display", "renders", "sigs"):
            os.makedirs(os.path.join(self.meta, d), exist_ok=True)

    def guide_path(self):
        return self.p(GUIDE_NAME)

    # paths --------------------------------------------------------------
    def p(self, *parts):
        return os.path.join(self.home, *parts)

    def rel(self, path):
        return os.path.relpath(path, self.home)

    def cats(self):
        return self.cfg["categories"]

    def cat(self, cid):
        return next((c for c in self.cats() if c["id"] == cid), None)

    def sources(self):
        out = []
        for s in self.cfg.get("sources", []):
            path = os.path.expanduser(s["path"])
            out.append(dict(s, abs=path if os.path.isabs(path) else self.p(path)))
        return out

    def boards_dir(self):
        d = self.p(self.cfg.get("boards", "보드"))
        os.makedirs(d, exist_ok=True)
        return d

    # persistence --------------------------------------------------------
    def save(self):
        save_json(os.path.join(self.meta, "catalog.json"), self.catalog)
        save_json(os.path.join(self.meta, "pending.json"), self.pending)
        save_json(os.path.join(self.meta, "seen.json"), self.seen)

    def save_cfg(self):
        save_json(self.cfg_path, self.cfg)

    def reload(self):
        """Re-read the shared state: another run (Claude, the Gemini agent, a manual command) may have saved since."""
        self.cfg = load_json(self.cfg_path)
        self.catalog = load_json(os.path.join(self.meta, "catalog.json"), {"version": 1, "items": {}})
        self.pending = load_json(os.path.join(self.meta, "pending.json"), {"items": {}})
        self.seen = load_json(os.path.join(self.meta, "seen.json"), {})

    @contextlib.contextmanager
    def locked(self):
        fd = os.open(os.path.join(self.meta, ".lock"), os.O_CREAT | os.O_RDWR)
        try:
            for _ in range(240):
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(0.5)
            else:
                die("다른 정리 작업이 실행 중이에요. 잠시 후 다시 시도하세요.")
            self.reload()  # not what this process read when it started: that may be minutes old
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def find_item(self, ref):
        items = self.catalog["items"]
        if ref in items:
            return items[ref]
        hits = [v for k, v in items.items() if k.startswith(ref)]
        if len(hits) == 1:
            return hits[0]
        die(f"항목을 찾을 수 없어요: {ref}" if not hits else f"여러 항목과 일치해요: {ref}")

    # images used on boards ---------------------------------------------
    def display_file(self, it, embed=None):
        """PNG/JPEG PureRef can show as-is: the library file when possible, else an oriented copy.
        A video shows its poster (a frame with a play badge), remade from the video when it is missing."""
        src = self.p(it["file"])
        if not os.path.exists(src):
            raise RuntimeError("라이브러리 원본 파일이 없어요: " + src)
        if it.get("kind") == "video":
            poster = self.p(it.get("poster") or "") if it.get("poster") else poster_path(self, it["id"])
            if not os.path.exists(poster):
                tmp = poster + ".frame.jpg"
                refimg("frame", src, tmp, poster)
                with contextlib.suppress(OSError):
                    os.remove(tmp)
            src = poster
        opts = self.cfg["boards_options"]
        if embed is None:
            embed = opts.get("images", "link") == "embed"
        limit = int(opts.get("embed_max_px", 2560)) if embed else 16384
        if (it.get("format") in ("PNG", "JPG") and it.get("orientation", 1) == 1
                and max(it["w"], it["h"]) <= limit and os.path.exists(src)):
            return src
        ext = ".png" if (it.get("alpha") or it.get("format") in ("PNG", "GIF", "PDF")) else ".jpg"
        out = os.path.join(self.meta, "display", f"{it['id']}_{limit}{ext}")
        if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
            with decodable(src) as (dec, _info):
                refimg("convert", dec, out, str(limit))
        return out

    def display_info(self, path):
        """(format, w, h, md5) of a board image, cached by mtime+size so builds stay fast as the library grows."""
        st = os.stat(path)
        key = f"{st.st_mtime_ns}:{st.st_size}"
        hit = self._dinfo.get(path)
        if hit and hit[0] == key:
            return tuple(hit[1:])
        fmt, w, h = purfile.image_info(path)
        info = (fmt, w, h, file_md5(path))
        self._dinfo[path] = [key, *info]
        self._dinfo_dirty = True
        return info

    def save_display_info(self):
        if self._dinfo_dirty:
            self._dinfo = {k: v for k, v in self._dinfo.items() if os.path.exists(k)}
            save_json(self._dinfo_path, self._dinfo)
            self._dinfo_dirty = False


# ----------------------------------------------------------------------------- staging new items
def read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp949", "utf-16"):
        try:
            return nfc(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    return nfc(raw.decode("utf-8", "replace"))


def read_link(path):
    if path.lower().endswith(".webloc"):
        try:
            with open(path, "rb") as f:
                return plistlib.load(f).get("URL", ""), ""
        except Exception:
            pass
    txt = read_text(path)
    m = re.search(r"^URL=(.+)$", txt, re.M) or re.search(r"https?://\S+", txt)
    t = re.search(r"^TITLE=(.*)$", txt, re.M)
    return ((m.group(1) if m.lastindex else m.group(0)).strip() if m else ""), (t.group(1).strip() if t else "")


def stage(lib, path, kind, md5, source, after_import, hint="", source_ref=""):
    iid = md5[:12]
    ext = os.path.splitext(path)[1].lower() or ".bin"
    staged = os.path.join(lib.meta, "staging", iid + ext)
    shutil.copy2(path, staged)
    try:
        return _describe(lib, path, staged, kind, iid, md5, source, after_import, hint, source_ref)
    except Exception:
        os.remove(staged)
        raise


def _describe(lib, path, staged, kind, iid, md5, source, after_import, hint, source_ref):
    ext = os.path.splitext(staged)[1]
    item = {"id": iid, "md5": md5, "kind": kind, "staged": lib.rel(staged),
            "original_name": nfc(os.path.basename(path)), "source": source, "source_path": path,
            "source_ref": source_ref, "after_import": after_import, "hint": nfc(hint), "found": now_iso(),
            "date": dt.date.today().isoformat()}  # 올린 날짜 (Discord overrides it with the message time)
    if kind == "image":
        with decodable(staged) as (dec, info):
            fmt = fmt_from_type(info["type"]) if dec == staged else ext.lstrip(".").upper()
            item.update(w=info["w"], h=info["h"], alpha=info["alpha"], orientation=info["orientation"],
                        format=fmt, frames=info["frames"])
            sig = pixel_sig(dec)
            dup = find_visual_duplicate(lib, sig, info["w"], info["h"])
            if dup:
                raise DuplicateRef(dup)
            preview = os.path.join(lib.meta, "previews", iid + (".png" if info["alpha"] else ".jpg"))
            refimg("convert", dec, preview, "1024")
            item["preview"] = lib.rel(preview)
            item.update(analyze_colors(dec))
            if lib.cfg.get("ocr", True):
                item["ocr"] = ocr_text(dec)[:2000]
            with open(sig_path(lib, iid), "wb") as f:
                f.write(sig)
    elif kind == "video":
        frame = os.path.join(lib.meta, "staging", iid + "_frame.jpg")
        poster = poster_path(lib, iid)
        info = refimg("frame", staged, frame, poster)
        try:
            item.update(w=info["w"], h=info["h"], alpha=False, orientation=1, format="JPG", frames=1,
                        duration=round(float(info.get("duration") or 0), 1), poster=lib.rel(poster))
            preview = os.path.join(lib.meta, "previews", iid + ".jpg")
            refimg("convert", frame, preview, "1024")
            item["preview"] = lib.rel(preview)
            item.update(analyze_colors(frame))
            if lib.cfg.get("ocr", True):
                item["ocr"] = ocr_text(frame)[:2000]
        finally:
            with contextlib.suppress(OSError):
                os.remove(frame)
    elif kind == "text":
        item["text"] = read_text(staged)[:6000]
    elif kind == "link":
        item["url"], item["link_title"] = read_link(staged)
    return item


def poster_path(lib, iid):
    d = os.path.join(lib.meta, "posters")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, iid + ".jpg")


def fmt_duration(sec):
    sec = int(round(float(sec or 0)))
    return f"{sec // 60}:{sec % 60:02d}" if sec else ""


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    if ext in TEXT_EXT:
        return "text"
    if ext in LINK_EXT:
        return "link"
    return None


def describe_pending(lib, it):
    bits = [f"id={it['id']}", f"kind={it['kind']}", f"source={it['source']}", f'name="{it["original_name"]}"']
    if it.get("hint"):
        bits.append(f'hint="{it["hint"]}"')
    if it.get("adopt_category"):
        bits.append(f"category={it['adopt_category']} (사용자가 폴더로 지정 — 바꾸지 말 것)")
    if it["kind"] in ("image", "video"):
        if it["kind"] == "video":
            bits.append(f"영상 {fmt_duration(it.get('duration')) or '?'} (미리보기는 대표 장면)")
        bits.append(f"{it['w']}x{it['h']}")
        bits.append("tone=" + ",".join(it.get("tone_tags", [])) + f" hue={it.get('hue_name', '')}")
        if it.get("ocr"):
            snippet = re.sub(r"\s+", " ", it["ocr"])[:90]
            bits.append(f'ocr="{snippet}{"…" if len(it["ocr"]) > 90 else ""}"')
        bits.append("preview=" + lib.p(it["preview"]))
    elif it["kind"] == "link":
        bits.append("url=" + it.get("url", "") + (f' title="{it["link_title"]}"' if it.get("link_title") else ""))
    else:
        bits.append("text=" + json.dumps(it.get("text", "")[:300], ensure_ascii=False))
    return "  - " + " | ".join(bits)


def move_aside(path, root, folder):
    rel = os.path.relpath(path, root)
    dest = os.path.join(root, folder, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest):
        base, ext = os.path.splitext(dest)
        dest = f"{base}_{int(time.time())}{ext}"
    shutil.move(path, dest)
    return dest


# ----------------------------------------------------------------------------- commands
def cmd_init(args):
    home = resolve_home(args.home)
    meta = os.path.join(home, ".refsort")
    cfg_path = os.path.join(meta, "config.json")
    os.makedirs(meta, exist_ok=True)
    if os.path.exists(cfg_path) and not args.reset_config:
        cfg = load_json(cfg_path)
        print(f"기존 설정을 유지해요: {cfg_path}")
    else:
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        save_json(cfg_path, cfg)
    for d in (cfg["inbox"], cfg["boards"], os.path.join(cfg["boards"], "모음")):
        os.makedirs(os.path.join(home, d), exist_ok=True)
    for c in cfg["categories"]:
        os.makedirs(os.path.join(home, cfg["library"], c["folder"]), exist_ok=True)
    os.makedirs(os.path.dirname(POINTER), exist_ok=True)
    with open(POINTER, "w", encoding="utf-8") as f:
        f.write(home)
    guide = os.path.join(home, "사용법.md")
    if not os.path.exists(guide):
        with open(guide, "w", encoding="utf-8") as f:
            f.write(GUIDE_TEXT.format(inbox=cfg["inbox"], boards=cfg["boards"]))
    rules = os.path.join(home, GUIDE_NAME)
    template = os.path.join(SKILL_DIR, "templates", GUIDE_NAME)
    if not os.path.exists(rules) and os.path.exists(template):
        shutil.copy2(template, rules)  # the user's own copy: edits take effect on the next sort
    lib = Lib(home)
    refimg_bin()
    build_all(lib, quiet=True)
    print(f"레퍼런스 라이브러리 준비 완료: {home}")
    print(f"  인박스(여기에 넣기): {lib.p(cfg['inbox'])}")
    print(f"  보드: {lib.boards_dir()}")


def cmd_where(lib, args):
    print(json.dumps({"home": lib.home, "inbox": lib.p(lib.cfg["inbox"]), "library": lib.p(lib.cfg["library"]),
                      "boards": lib.boards_dir(), "config": lib.cfg_path,
                      "sources": [{"name": s["name"], "path": s["abs"], "after_import": s.get("after_import")}
                                  for s in lib.sources()],
                      "backup": (backup_cfg(lib) or {}).get("path")}, ensure_ascii=False, indent=1))


def cloud_hint(path):
    """Extra words for a missing / unreadable path inside a cloud-synced folder (Google Drive app)."""
    return " (구글 드라이브 앱이 실행 중이고 로그인돼 있는지 확인)" if "/Library/CloudStorage/" in path else ""


def cmd_ingest(lib, args):
    new, dups, unsupported, missing, unreadable = [], [], [], [], []
    with lib.locked():
        new, dc_notes = discord_sync(lib)
        for src in lib.sources():
            root = src["abs"]
            if not os.path.isdir(root):
                missing.append(f"{src['name']}: {root}{cloud_hint(root)}")
                continue
            for dirpath, dirnames, filenames in os.walk(root):
                dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS)
                for fn in sorted(filenames):
                    path = os.path.join(dirpath, fn)
                    ext = os.path.splitext(fn)[1].lower()
                    if fn.startswith((".", "~$", "Icon\r")) or ext in PARTIAL_EXT:
                        continue
                    kind = kind_of(path)
                    if not kind:
                        unsupported.append(path)
                        continue
                    try:
                        st = os.stat(path)
                    except FileNotFoundError:
                        continue
                    if time.time() - st.st_mtime < 3:
                        continue  # still being written / synced
                    key = f"{path}|{st.st_size}|{int(st.st_mtime)}"
                    try:  # a cloud file (Google Drive) is downloaded on first read; offline -> retry next run
                        md5 = lib.seen.get(key) or file_md5(path)
                    except OSError as e:
                        unreadable.append(f"{path} ({e.strerror or e}){cloud_hint(path)}")
                        continue
                    lib.seen[key] = md5
                    iid = md5[:12]
                    waiting = lib.pending["items"].get(iid)
                    done_item = lib.catalog["items"].get(iid)
                    if waiting and waiting.get("source_path") == path:
                        continue  # already staged, waiting for classification
                    if done_item and done_item.get("source_path") == path and src.get("after_import") == "keep":
                        continue  # kept in place on purpose
                    if waiting or done_item:
                        dups.append((src, path))
                        continue
                    hint = os.path.relpath(dirpath, root)
                    try:
                        item = stage(lib, path, kind, md5, src["name"], src.get("after_import", "move"),
                                     "" if hint == "." else hint)
                    except DuplicateRef:
                        dups.append((src, path))
                        continue
                    except OSError as e:  # could not read / copy (e.g. cloud file not downloaded): retry next run
                        unreadable.append(f"{path} ({e.strerror or e}){cloud_hint(path)}")
                        continue
                    except Exception as e:  # unreadable file: leave it, report it
                        unsupported.append(f"{path} ({e})")
                        continue
                    lib.pending["items"][iid] = item
                    new.append(item)
        adopted, moved, lib_notes = scan_library(lib)
        new += adopted
        lib.seen = {k: v for k, v in lib.seen.items() if os.path.exists(k.rsplit("|", 2)[0])}
        for src, path in dups:
            mode = src.get("after_import", "move")
            try:
                if mode == "move":
                    move_aside(path, src["abs"], "_중복")
                elif mode == "archive":
                    move_aside(path, src["abs"], "_정리됨")
            except OSError as e:
                lib_notes.append(f"중복 파일을 옮기지 못했어요(다음 정리 때 다시 시도): {path} ({e.strerror or e})")
        lib.save()
        if moved:
            build_all(lib, quiet=True)  # links and groups changed
        backup_notes = maybe_backup(lib)  # every `backup.every_days` days (the hourly run calls ingest)
    if not getattr(args, "auto", False) and claude_first(lib):
        note_claude(lib)
    pend = list(lib.pending["items"].values())
    if args.json:
        print(json.dumps({"new": [i["id"] for i in new], "pending": pend, "duplicates": [p for _, p in dups],
                          "unsupported": unsupported, "unreadable": unreadable, "missing_sources": missing,
                          "notes": dc_notes + lib_notes, "backup": backup_notes,
                          "auto_sorter": "claude" if claude_first(lib) or claude_turn(lib) else "gemini" if gemini_auto_on(lib) else None,
                          "moved": [i["id"] for i in moved]}, ensure_ascii=False, indent=1))
        return
    counts = {}
    for i in new:
        counts[i.get("source")] = counts.get(i.get("source"), 0) + 1
    names = {"discord": "Discord", "library": "라이브러리 폴더", "drive": "구글 드라이브"}
    extra = ", ".join(f"{names.get(s, s)} {n}개" for s, n in counts.items() if s not in ("mac", "chat"))
    print(f"새 항목 {len(new)}개{f' ({extra})' if extra else ''} · 분류 대기 {len(pend)}개 · 중복 {len(dups)}개")
    if claude_first(lib):  # the scheduled-task prompt sorts on this line and skips on the Gemini one
        print("자동 정리 담당: Claude — Claude가 한 시간 넘게 정리하지 못한 것(한도·앱 꺼짐)만 Gemini가 대신 정리해요")
    elif claude_turn(lib):
        at = lib.cfg["ai"]["quota_until"][5:16].replace("T", " ")
        print(f"자동 정리 담당: Claude — 오늘 Gemini 무료 한도를 다 써서 {at}까지 예약된 Claude 실행이 대기 항목을 분류해요")
    elif gemini_auto_on(lib):
        print("자동 정리 담당: Gemini (매시간) — 예약된 Claude 실행은 분류하지 않아도 돼요")
    for it in moved:
        print(f"  · Finder에서 옮긴 파일 반영: {it.get('title')} → {(lib.cat(it['category']) or {}).get('label')}")
    for n in dc_notes + lib_notes:
        print(f"  ! {n}")
    for m in missing:
        print(f"  ! 소스 폴더가 없어요 → {m}")
    for u in unreadable[:20]:
        print(f"  ! 아직 읽지 못한 파일(다음 정리 때 다시 시도): {u}")
    for u in unsupported[:20]:
        print(f"  ! 지원하지 않는 파일(그대로 둠): {u}")
    for b in backup_notes:
        print(f"  {b}")
    if pend:
        print("분류 대기:")
        for it in pend:
            print(describe_pending(lib, it))


def scan_library(lib):
    """Files the user put straight into 라이브러리/<분류>/ (Finder): new files are staged with that category,
    catalogued files that were moved/renamed just get their new place (and the folder's category)."""
    known = {os.path.normpath(lib.p(it["file"])) for it in lib.catalog["items"].values()}
    waiting = {it.get("source_path") for it in lib.pending["items"].values()}
    by_md5 = {it["md5"]: it for it in lib.catalog["items"].values()}
    root = lib.p(lib.cfg["library"])
    adopted, moved, notes = [], [], []
    for cat in lib.cats():
        folder = os.path.join(root, cat["folder"])
        if not os.path.isdir(folder):
            continue
        for dirpath, dirnames, filenames in os.walk(folder):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for fn in sorted(filenames):
                path = os.path.join(dirpath, fn)
                if fn.startswith(".") or os.path.normpath(path) in known or path in waiting:
                    continue
                kind = kind_of(path)
                if not kind:
                    notes.append(f"라이브러리 안의 지원하지 않는 파일(그대로 둠): {lib.rel(path)}")
                    continue
                md5 = file_md5(path)
                old = by_md5.get(md5)
                if old:
                    if os.path.exists(lib.p(old["file"])):
                        notes.append(f"라이브러리에 같은 파일이 두 개 있어요(그대로 둠): {lib.rel(path)}")
                        continue
                    old["file"] = lib.rel(path)
                    if old["category"] != cat["id"]:
                        old["category"], old["subcategory"] = cat["id"], ""
                    moved.append(old)
                    continue
                if md5[:12] in lib.pending["items"]:
                    continue
                sub = os.path.relpath(dirpath, folder)
                hint = f"사용자가 '{cat['label']}' 폴더" + (f"의 '{nfc(sub)}' 하위 폴더" if sub != "." else "") + "에 직접 넣음"
                try:
                    item = stage(lib, path, kind, md5, "library", "adopt", hint)
                except DuplicateRef as d:
                    notes.append(f"라이브러리에 넣은 {fn}: 이미 있는 레퍼런스와 같은 이미지예요 (id={d}) — 그대로 둠")
                    continue
                except Exception as e:
                    notes.append(f"라이브러리 파일을 읽지 못했어요: {lib.rel(path)} ({e})")
                    continue
                item["adopt_category"] = cat["id"]
                lib.pending["items"][item["id"]] = item
                adopted.append(item)
    return adopted, moved, notes


def cmd_pending(lib, args):
    pend = list(lib.pending["items"].values())
    if args.json:
        print(json.dumps(pend, ensure_ascii=False, indent=1))
        return
    print(f"분류 대기 {len(pend)}개")
    for it in pend:
        print(describe_pending(lib, it))


class NotAnImage(Exception):
    def __init__(self, msg, title=""):
        super().__init__(msg)
        self.title = title


def download(url, dest_dir, depth=0):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) refsort/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        data = r.read(80 * 1024 * 1024 + 1)
        final_url = r.geturl()
    if len(data) > 80 * 1024 * 1024:
        raise RuntimeError("파일이 너무 커요 (80MB 초과)")
    if ctype.startswith("text/html") and depth == 0:
        page = data.decode("utf-8", "replace")
        m = (re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]*content=["\']([^"\']+)', page)
             or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\'](?:og:image|twitter:image)["\']', page))
        if not m:
            t = (re.search(r'<meta[^>]+property=["\']og:title["\'][^>]*content=["\']([^"\']+)', page)
                 or re.search(r"<title[^>]*>([^<]+)</title>", page, re.I))
            raise NotAnImage("페이지에 대표 이미지가 없어요", html.unescape(t.group(1)).strip()[:120] if t else "")
        return download(urllib.parse.urljoin(final_url, html.unescape(m.group(1))), dest_dir, depth + 1)
    ext = MIME_EXT.get(ctype)
    if not ext:
        ext = os.path.splitext(urllib.parse.urlparse(final_url).path)[1].lower()
        if ext not in IMAGE_EXT:
            raise NotAnImage(f"이미지가 아니에요 ({ctype or '알 수 없는 형식'})")
    name = os.path.basename(urllib.parse.urlparse(final_url).path) or "web"
    name = re.sub(r"[^\w.\-가-힣]+", "_", os.path.splitext(name)[0])[:40] or "web"
    path = os.path.join(dest_dir, name + ext)
    with open(path, "wb") as f:
        f.write(data)
    return path


CLIPBOARD_SCRIPT = """on run argv
  set outPath to item 1 of argv
  try
    set f to (the clipboard as «class furl»)
    return "FILE:" & (POSIX path of f)
  end try
  set d to missing value
  try
    set d to (the clipboard as «class PNGf»)
  on error
    try
      set d to (the clipboard as TIFF picture)
    end try
  end try
  if d is missing value then return "NONE"
  set fh to open for access (POSIX file outPath) with write permission
  set eof fh to 0
  write d to fh
  close access fh
  return "DATA"
end run"""


def save_clipboard(dest_dir):
    out = os.path.join(dest_dir, "clipboard.bin")
    r = subprocess.run(["osascript", "-", out], input=CLIPBOARD_SCRIPT, capture_output=True, text=True)
    res = r.stdout.strip()
    if res.startswith("FILE:"):
        return res[5:]
    if res != "DATA" or not os.path.exists(out):
        raise RuntimeError("클립보드에 이미지가 없어요.")
    head = open(out, "rb").read(8)
    ext = ".png" if head.startswith(b"\x89PNG") else ".tiff"
    final = os.path.join(dest_dir, "clipboard-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + ext)
    os.replace(out, final)
    return final


def fetch_url(url, dest_dir):
    """Image URL or page with og:image -> image file; anything else -> a .url link note."""
    os.makedirs(dest_dir, exist_ok=True)
    try:
        return download(url, dest_dir)
    except NotAnImage as e:
        title = e.title
    except (urllib.error.URLError, OSError, ValueError):
        title = ""  # unreachable, login-only or bot-blocked page: keep the link itself so nothing is lost
    path = os.path.join(dest_dir, "link-" + hashlib.md5(url.encode()).hexdigest()[:10] + ".url")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"[InternetShortcut]\nURL={url}\nTITLE={title}\n")
    return path


def known_title(lib, iid):
    it = lib.catalog["items"].get(iid) or lib.pending["items"].get(iid) or {}
    return f"'{it['title']}', " if it.get("title") else ""


def _stage_jobs(lib, jobs, errors, dups=None):
    """Stage (path, source, source_ref, after_import, hint[, extra fields]) jobs. Caller holds the lock.
    Ids of existing references that a job turned out to duplicate are appended to `dups`."""
    added = []
    for job in jobs:
        path, source, ref, after, hint = job[:5]
        extra = job[5] if len(job) > 5 else None
        kind = kind_of(path)
        if not kind:
            errors.append(f"{os.path.basename(path)}: 지원하지 않는 형식")
            continue
        md5 = file_md5(path)
        iid = md5[:12]
        if iid in lib.catalog["items"] or iid in lib.pending["items"]:
            errors.append(f"{os.path.basename(path)}: 이미 있는 레퍼런스와 같은 파일이라 건너뛰었어요 ({known_title(lib, iid)}id={iid})")
            if dups is not None:
                dups.append(iid)
            continue
        try:
            item = stage(lib, path, kind, md5, source, after, hint or "", ref)
        except DuplicateRef as d:
            errors.append(f"{os.path.basename(path)}: 이미 있는 레퍼런스와 같은 이미지라 건너뛰었어요 ({known_title(lib, str(d))}id={d})")
            if dups is not None:
                dups.append(str(d))
            continue
        except Exception as e:
            errors.append(f"{os.path.basename(path)}: {e}")
            continue
        if after == "temp":
            item["source_path"] = ""
        if extra:
            item.update(extra)
        lib.pending["items"][iid] = item
        added.append(item)
    return added


def cmd_add(lib, args):
    errors, jobs, hint = [], [], args.hint or ""
    tmpdir = tempfile.mkdtemp(prefix="refsort-add-")
    try:
        for i, t in enumerate(args.targets):
            if re.match(r"^https?://", t, re.I):
                try:
                    jobs.append((fetch_url(t, os.path.join(tmpdir, f"url{i}")), "url", t, "temp", hint))
                except Exception as e:
                    errors.append(f"{t}: {e}")
                continue
            path = os.path.abspath(os.path.expanduser(t))
            if os.path.isdir(path):
                for dp, dn, fns in os.walk(path):
                    dn[:] = [d for d in dn if not d.startswith(".")]
                    jobs += [(os.path.join(dp, f), args.source, "", "keep", hint)
                             for f in sorted(fns) if not f.startswith(".")]
            elif os.path.exists(path):
                jobs.append((path, args.source, "", "keep", hint))
            else:
                errors.append(f"{t}: 파일이 없어요")
        if args.clipboard:
            try:
                p = save_clipboard(tmpdir)
                jobs.append((p, "clipboard", "", "temp" if p.startswith(tmpdir) else "keep", hint))
            except Exception as e:
                errors.append(f"clipboard: {e}")
        if args.text:
            p = os.path.join(tmpdir, "memo-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + ".md")
            with open(p, "w", encoding="utf-8") as f:
                f.write(args.text)
            jobs.append((p, args.source, "", "temp", hint))
        with lib.locked():
            added = _stage_jobs(lib, jobs, errors)
            lib.save()
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"추가됨 {len(added)}개 (분류 대기 {len(lib.pending['items'])}개)")
    for it in added:
        print(describe_pending(lib, it))
    for e in errors:
        print("  ! " + e)


def normalize_list(v):
    if not v:
        return []
    if isinstance(v, str):
        v = re.split(r"[,/]", v)
    return [nfc(str(x)).strip() for x in v if str(x).strip()]


def _norm_sub(s):
    return re.sub(r"[\s·・ㆍ,./_-]+", "", s or "").lower()


def canonical_sub(lib, cid, sub):
    """Use the existing spelling when a sub-category differs only by spacing/punctuation ('시 글귀' → '시·글귀')."""
    if not sub:
        return sub
    known = cat_subs(lib.cat(cid) or {}) + [i.get("subcategory") for i in lib.catalog["items"].values()
                                            if i["category"] == cid and i.get("subcategory")]  # standard spelling first
    n = _norm_sub(sub)
    return next((k for k in known if k != sub and _norm_sub(k) == n), sub)


def check_label(lib, iid, cid, sub, title, tags, mood):
    """Guideline checks for one label (warnings only, nothing is blocked)."""
    out = []
    cat = lib.cat(cid) or {}
    existing = {i.get("subcategory") for i in lib.catalog["items"].values() if i["category"] == cid}
    known = existing | set(cat_subs(cat))
    if not sub and cid != "etc":
        out.append(f"{iid}: 세부분류가 비어 있어요")
    elif sub and sub not in known:
        close = [k for k in known if k and (_norm_sub(k) in _norm_sub(sub) or _norm_sub(sub) in _norm_sub(k))]
        out.append(f"{iid}: 새 세부분류 '{sub}'" + (f" — 비슷한 기존 것: {', '.join(sorted(close))}" if close
                                                   else f" (권장: {', '.join(cat_subs(cat)) or '없음'})"))
    if len(title) > TITLE_MAX:
        out.append(f"{iid}: 제목이 길어요({len(title)}자) — {TITLE_MAX}자 이내 권장")
    n_tags = len([t for t in tags if t != "확인필요"])
    if not TAG_LIMITS[0] <= n_tags <= TAG_LIMITS[1]:
        out.append(f"{iid}: 태그 {n_tags}개 — {TAG_LIMITS[0]}~{TAG_LIMITS[1]}개 권장")
    tone = {"다크톤", "라이트톤", "웜톤", "쿨톤", "비비드", "파스텔", "모노톤"}
    if tone & set(tags):
        out.append(f"{iid}: 색조 태그({', '.join(sorted(tone & set(tags)))})는 자동으로 붙으니 빼도 돼요")
    if len(mood) > 3:
        out.append(f"{iid}: 분위기는 3개까지만 남겨요")
    return [f"지침 확인 · {x}" for x in out]


def cmd_apply(lib, args):
    if not getattr(args, "auto", False) and claude_first(lib):
        note_claude(lib)
    raw = sys.stdin.read() if args.labels == "-" else open(args.labels, encoding="utf-8").read()
    labels = json.loads(raw)
    if isinstance(labels, dict):
        labels = labels.get("items", [dict(v, id=k) for k, v in labels.items()])
    done, problems = [], []
    today = dt.date.today().isoformat()
    with lib.locked():
        for lab in labels:
            iid = str(lab.get("id", ""))
            item = lib.pending["items"].get(iid) or next(
                (v for k, v in lib.pending["items"].items() if iid and k.startswith(iid)), None)
            if not item:
                problems.append(f"대기 목록에 없는 id: {iid}")
                continue
            iid = item["id"]
            cid = lab.get("category")
            if item.get("adopt_category"):
                if cid and cid != item["adopt_category"]:
                    problems.append(f"{iid}: 사용자가 넣은 폴더({item['adopt_category']})를 따라요 (제안: {cid})")
                cid = item["adopt_category"]  # the folder the user chose wins
            if not lib.cat(cid):
                problems.append(f"{iid}: 알 수 없는 분류 '{cid}' → {'idea' if item['kind'] not in ('image', 'video') else 'etc'}")
                cid = "idea" if item["kind"] not in ("image", "video") else "etc"
            cat = lib.cat(cid)
            title = nfc(lab.get("title") or os.path.splitext(item["original_name"])[0])[:60]
            sub = canonical_sub(lib, cid, nfc(lab.get("subcategory", "")).strip())
            tags, mood = normalize_list(lab.get("tags")), normalize_list(lab.get("mood"))
            problems += check_label(lib, iid, cid, sub, title, tags, mood)
            ext = os.path.splitext(item["staged"])[1]
            if item.get("after_import") == "adopt":
                dest = item["source_path"]  # keep the user's file where they put it
                os.remove(lib.p(item["staged"]))
            else:
                dest_dir = lib.p(lib.cfg["library"], cat["folder"])
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, f"{today}_{slug(title)}_{iid[:6]}{ext}")
                shutil.move(lib.p(item["staged"]), dest)
            entry = {k: v for k, v in item.items() if k not in ("staged", "found", "adopt_category")}
            entry.update(file=lib.rel(dest), category=cid, subcategory=sub, title=title, tags=tags[:TAG_LIMITS[1]],
                         mood=mood[:3], note=nfc(lab.get("note", "")).strip(),
                         project=nfc(lab.get("project", "")).strip(), added=now_iso(),
                         labeled_by=str(lab.get("by") or "claude"))
            lib.catalog["items"][iid] = entry
            del lib.pending["items"][iid]
            done.append(entry)
        lib.save()
        # only now touch the originals in the source folders
        roots = {s["name"]: s["abs"] for s in lib.sources()}
        for e in done:
            sp, mode = e.get("source_path"), e.get("after_import")
            if not sp or not os.path.exists(sp) or mode not in ("move", "archive"):
                continue
            try:
                if file_md5(sp) != e["md5"]:
                    continue
                if mode == "move":
                    os.remove(sp)  # identical copy now lives in the library
                elif e["source"] in roots:
                    move_aside(sp, roots[e["source"]], "_정리됨")
            except OSError as ex:  # e.g. Google Drive busy: the next ingest finds it as a duplicate and files it
                problems.append(f"원본을 정리 폴더로 옮기지 못했어요(다음 정리 때 다시 시도): {sp} ({ex.strerror or ex})")
        written = build_all(lib, quiet=True) if done and not args.no_build else None  # from this very state
    discord_mark_filed(lib, done)
    for p in problems:
        print("  ! " + p)
    by_cat = {}
    for e in done:
        by_cat.setdefault(e["category"], []).append(e)
    print(f"정리 완료 {len(done)}개")
    for c in lib.cats():
        if c["id"] in by_cat:
            print(f"  {c['label']}: " + ", ".join(e["title"] for e in by_cat[c["id"]]))
    if written:
        print_written(lib, written)
    return len(done)


# ----------------------------------------------------------------------------- board layout
def justify(imgs, width, rh, gap, min_aspect):
    tiles = []
    for it in imgs:
        w, h = float(it["w"]), float(it["h"])
        crop = None
        if w / h < min_aspect:  # very tall (e.g. full-page captures): show the top part
            ch = round(w / min_aspect)
            crop, h = (0, 0, int(w), int(ch)), float(ch)
        tiles.append((it, w, h, crop))
    rows, cur = [], []

    def row_height(ts):
        return (width - gap * (len(ts) - 1)) / sum(w / h for _, w, h, _ in ts)

    def flush(ts, last):
        h_row = row_height(ts)
        if last:
            h_row = min(h_row, rh)
        h_row = min(h_row, rh * 1.8)
        x, placed = 0.0, []
        for it, w, h, crop in ts:
            tw = h_row * w / h
            placed.append((it, x, tw, h_row, crop, h_row / h))
            x += tw + gap
        rows.append({"h": h_row, "tiles": placed})

    for t in tiles:
        natural = sum(rh * w / h for _, w, h, _ in cur) + gap * len(cur)
        if cur and natural + rh * t[1] / t[2] > width:
            with_t, without_t = row_height(cur + [t]), row_height(cur)
            if abs(math.log(with_t / rh)) < abs(math.log(without_t / rh)):
                cur.append(t)
                flush(cur, False)
                cur = []
                continue
            flush(cur, False)
            cur = []
        cur.append(t)
    if cur:
        flush(cur, True)
    return rows


WEEKDAYS = "월화수목금토일"


def item_date(it):
    """'올린 날짜' (YYYY-MM-DD): Discord message time, the day it reached the inbox/chat, or the original date
    of references imported from older boards."""
    d = it.get("date") or it.get("added") or it.get("found") or now_iso()
    return d[:10]


def short_date(d):
    return f"{d[2:4]}.{d[5:7]}.{d[8:10]}"  # 2026-11-28 -> 26.11.28


def color_codes(it):
    """Hex codes worth writing under an image: the main colours of a colour reference (컬러·텍스처),
    or the one colour an image is mostly made of. Neutral (white/grey/black) dominants are skipped."""
    pal = [p for p in it.get("palette") or [] if p.get("hex")]
    if it.get("kind") not in ("image", "video") or not pal:
        return []
    info = []
    for p in pal:
        r, g, b = (int(p["hex"][i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, l, _s = colorsys.rgb_to_hls(r, g, b)
        info.append((p, h * 360, max(r, g, b) - min(r, g, b), l))
    if it.get("category") == "color-texture":  # palette: main colours, dark to light
        return [p["hex"].upper() for p, _h, _c, _l in sorted(info, key=lambda x: x[3]) if p.get("share", 0) >= 0.08][:5]
    best = None
    for _p, hue, chroma, _l in info:
        if chroma < 0.12:
            continue
        family = [(q, qc) for q, qh, qc, _ql in info if qc >= 0.1 and min(abs(hue - qh), 360 - abs(hue - qh)) <= 25]
        share = sum(q.get("share", 0) for q, _qc in family)
        rep, rep_c = max(family, key=lambda x: x[0].get("share", 0))
        if rep_c >= 0.12 and (best is None or share > best[0]):  # the colour shown must itself be clearly coloured
            best = (share, rep)
    return [best[1]["hex"].upper()] if best and best[0] >= 0.6 else []


def time_key(it):
    """Oldest first: by 올린 날짜, then the moment it arrived (Discord post time / first seen)."""
    return (item_date(it), it.get("posted") or it.get("found") or it.get("added") or "",
            nfc(it.get("original_name", "")), it["id"])  # same-second batches: file names usually carry the time


def day_label(d):
    day = dt.date.fromisoformat(d)
    return f"{day.month}월 {day.day}일 ({WEEKDAYS[day.weekday()]})" + ("" if day.year == dt.date.today().year
                                                                     else f" · {day.year}")


def note_for(it, L, caption=None):
    scale = L["note_scale"]
    tail = f'<br><span style="color:#8a8a8a">{esc(caption)}</span>' if caption else ""
    if it["kind"] == "link":
        url = it.get("url", "")
        title = it.get("title") or it.get("link_title") or url
        tl = wrap_units(title, L["note_wrap_units"])
        short = re.sub(r"^https?://(www\.)?", "", url)
        short = short if len(short) <= 48 else short[:45] + "…"
        body = "<br>".join(f"<b>{esc(x)}</b>" for x in tl) + f'<br><a href="{esc(url)}">{esc(short)}</a>' + tail
        w, h = est_note(tl + [short] + ([caption] if caption else []), scale, bold=True)
        return body, (w, h), "#e6edf7", "#1d2a3a"
    lines = wrap_units(it.get("text", ""), L["note_wrap_units"])
    if len(lines) > 16:
        lines = lines[:15] + ["…"]
    title = it.get("title", "")
    head = [title] if title else []
    body = (f"<b>{esc(title)}</b><br>" if title else "") + "<br>".join(esc(x) for x in lines) + tail
    w, h = est_note(head + lines + ([caption] if caption else []), scale)
    return body, (w, h), "#f3efe4", "#222222"


def video_link(lib, it):
    """(duration text, file URL) of a video reference, for its caption; None for anything else."""
    if it.get("kind") != "video":
        return None
    return fmt_duration(it.get("duration")), "file://" + urllib.parse.quote(os.path.abspath(lib.p(it["file"])))


def caption_html(lead, title, max_units, codes=(), video=None):
    """Caption under an image: lead (date or category) dim, title lighter, at most two lines cut with '…',
    then colour chips with hex codes (■ #3B5BFD) when the image is mostly one colour / a colour reference."""
    max_units = max(40.0, max_units)
    lines = wrap_units(f"{lead}  {title}" if title else lead, max_units)
    if len(lines) > 2:
        lines = lines[:2]
        while lines[1] and text_units(lines[1] + "…") > max_units:
            lines[1] = lines[1][:-1]
        lines[1] = lines[1].rstrip() + "…"
    out = []
    for n, ln in enumerate(lines):
        if n == 0 and ln.startswith(lead):
            rest = re.sub(r"^ +", lambda m: "&nbsp;" * len(m.group(0)), esc(ln[len(lead):]))
            out.append(f'<span style="color:#7c7c7c">{esc(lead)}</span><span style="color:#bdbdbd">{rest}</span>')
        else:
            out.append(f'<span style="color:#bdbdbd">{esc(ln)}</span>')
    row, row_units, chip_lines = [], 0.0, []
    for code in codes:  # chips wrap to the image width
        u = text_units(f"■ {code}  ") + 12
        if row and row_units + u > max_units:
            chip_lines.append(row)
            row, row_units = [], 0.0
        row.append(code)
        row_units += u
    if row:
        chip_lines.append(row)
    for chips in chip_lines:
        out.append("&nbsp;&nbsp;".join(f'<span style="color:{c}">■</span>&nbsp;<span style="color:#9a9a9a">{c}</span>'
                                       for c in chips))
        lines.append("  ".join(f"■ {c}" for c in chips))
    if video:  # PureRef opens links in notes: this one plays the original
        dur, url = video
        label = "▶ 영상 열기" + (f" · {dur}" if dur else "")
        out.append(f'<a href="{esc(url)}" style="color:#8ab4f8">{esc(label)}</a>')
        lines.append(label)
    return "<br>".join(out), lines


def layout_block(cat, items, L, sub_key=None, caption_of=None, sort_key=None, caption_lines=1):
    """One coloured card: title, then sub-sections (rows of images, then notes).
    sub_key(item) -> section label (default: sub-category); caption_of(item) -> (lead, title) shown small
    under each image; sort_key(item) -> image order inside a section, left to right (default: by colour)."""
    W, RH, G = L["block_width"], L["row_height"], L["gap"]
    cap_scale = L.get("caption_scale", 1.3)
    cap_h = est_note(["가"] * caption_lines, cap_scale)[1] if caption_of else 0.0
    els = []
    ts = L["title_scale"]
    tw, th = est_note(f"{cat['label']}  {len(items)}", ts, bold=True)
    els.append(("note", dict(html=f'<b>{esc(cat["label"])}</b>&nbsp;&nbsp;<span style="color:#9a9a9a">{len(items)}</span>',
                             cx=tw / 2, cy=th / 2, scale=ts, bg="#00000000", fg="#f2f2f2", size=(tw, th),
                             name=cat["label"])))
    y = th + G * 2
    right = tw
    subs = {}
    for it in items:
        subs.setdefault((sub_key(it) if sub_key else it.get("subcategory")) or "", []).append(it)
    order = sorted(subs.items(), key=lambda kv: (kv[0] == "", -len(kv[1]), kv[0]))
    show_labels = len(order) > 1 or (order and order[0][0] != "")
    for sub, its in order:
        if show_labels:
            label = sub or "기타"
            ls = L["label_scale"]
            lw, lh = est_note(f"{label} · {len(its)}", ls, bold=True)
            els.append(("note", dict(html=f'<b>{esc(label)}</b>&nbsp;<span style="color:#8a8a8a">· {len(its)}</span>',
                                     cx=lw / 2, cy=y + lh / 2, scale=ls, bg="#00000000", fg="#d6d6d6",
                                     size=(lw, lh), name=label)))
            y += lh + G
            right = max(right, lw)
        imgs = sorted((i for i in its if i["kind"] in ("image", "video")), key=sort_key or color_key)
        for row in justify(imgs, W, RH, G, L["min_aspect"]):
            row_cap = cap_h
            for it, x, w, h, crop, scale in row["tiles"]:
                e = dict(item=it, cx=x + w / 2, cy=y + h / 2, scale=scale, crop=crop)
                if caption_of:
                    parts = caption_of(it)
                    html_, lines = caption_html(parts[0], parts[1], w / cap_scale - 24,
                                                parts[2] if len(parts) > 2 else (), parts[3] if len(parts) > 3 else None)
                    cw, ch = est_note(lines, cap_scale)
                    e["caption"] = dict(html=html_, cx=x + cw / 2, cy=y + h + ch / 2, scale=cap_scale,
                                        size=(cw, ch), name=" ".join(lines))
                    row_cap = max(row_cap, ch)  # colour chips may add a line
                els.append(("image", e))
                right = max(right, x + w)
            y += row["h"] + row_cap + G
        x, row_h = 0.0, 0.0
        for it in (i for i in its if i["kind"] not in ("image", "video")):
            body, (nw, nh), bg, fg = note_for(it, L, caption_of(it)[0] if caption_of else None)
            if x > 0 and x + nw > W:
                y += row_h + G * 2
                x, row_h = 0.0, 0.0
            els.append(("note", dict(html=body, cx=x + nw / 2, cy=y + nh / 2, scale=L["note_scale"], bg=bg, fg=fg,
                                     size=(nw, nh), name=it.get("title") or "memo")))
            right = max(right, x + nw)
            x += nw + G * 2
            row_h = max(row_h, nh)
        if row_h:
            y += row_h + G
        y += G
    return {"w": min(W, right), "h": y, "els": els, "cat": cat}


def skyline_pack(sizes, max_width, gap):
    """Bottom-left packing of (w, h) blocks, in order, inside a canvas max_width wide."""
    sky = [[0.0, float(max_width), 0.0]]  # segments [x0, x1, top]
    out = []
    for w, h in sizes:
        w = min(w, max_width)
        best = None
        for seg in sky:
            x = seg[0]
            if x + w > max_width + 1e-6:
                break
            top = max(s2[2] for s2 in sky if s2[1] > x + 1e-6 and s2[0] < x + w - 1e-6)
            if best is None or top < best[1] - 1e-6:
                best = (x, top)
        x, y = best
        out.append((x, y))
        x1, top = min(max_width, x + w + gap), y + h + gap
        new = []
        for a, b, t in sky:
            if b <= x or a >= x1:
                new.append([a, b, t])
                continue
            if a < x:
                new.append([a, x, t])
            if b > x1:
                new.append([x1, b, t])
        new.append([x, x1, top])
        new.sort()
        sky = []
        for seg in new:  # merge neighbours at the same height
            if sky and abs(sky[-1][2] - seg[2]) < 1e-6 and abs(sky[-1][1] - seg[0]) < 1e-6:
                sky[-1][1] = seg[1]
            else:
                sky.append(seg)
    return out


def protect_board(lib, path):
    """A board PureRef itself saved over (native format, not our SQLite) holds the user's own edits:
    move it to 보드/_백업 instead of overwriting it."""
    if not os.path.exists(path):
        return
    with open(path, "rb") as f:
        if f.read(16) == b"SQLite format 3\x00":
            return
    backup_dir = os.path.join(lib.boards_dir(), "_백업")
    os.makedirs(backup_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0]
    dest = os.path.join(backup_dir, f"{stem}_{dt.datetime.now():%Y%m%d-%H%M%S}.pur")
    shutil.move(path, dest)
    print(f"  ! PureRef에서 직접 저장한 보드라 덮어쓰지 않고 백업했어요: {lib.rel(dest)}")


def caption_fn(lib):
    """(function item -> (lead, title), number of caption lines) for category boards."""
    mode = lib.cfg["boards_options"].get("captions", "date+title")
    if mode == "date":
        return (lambda it: (short_date(item_date(it)), "", color_codes(it), video_link(lib, it))), 1
    if mode == "date+title":
        return (lambda it: (short_date(item_date(it)), it.get("title", ""), color_codes(it), video_link(lib, it))), 2
    return None, 0


def build_board(lib, items, path, heading=None, embed=None, timeline=False):
    """Category board (coloured card per category, small date under each image) or, with timeline=True,
    one card per day (newest first) with the categories as sections."""
    L = lib.cfg["layout"]
    if embed is None:
        embed = lib.cfg["boards_options"].get("images", "link") == "embed"
    protect_board(lib, path)
    board = purfile.Board()
    opts = lib.cfg["boards_options"]
    by_time = opts.get("order", "date") == "date"  # left to right = older to newer
    if timeline:
        labels = {c["id"]: c["label"] for c in lib.cats()}
        with_title = opts.get("captions", "date+title") == "date+title"
        days = sorted({item_date(i) for i in items}, reverse=not by_time)
        blocks = [layout_block({"label": day_label(d), "color": "#2c2c2c" if n % 2 == 0 else "#353535"},
                               [i for i in items if item_date(i) == d], L, sub_key=lambda i: "",
                               caption_of=lambda i: (labels.get(i["category"], i["category"]),
                                                     i.get("title", "") if with_title else "", color_codes(i),
                                                     video_link(lib, i)),
                               caption_lines=2 if with_title else 1, sort_key=time_key)
                  for n, d in enumerate(days)]
    else:
        cap, cap_lines = caption_fn(lib)
        # a category can override the board-wide order, e.g. "order": "color" for 컬러·텍스처
        blocks = [layout_block(c, [i for i in items if i["category"] == c["id"]], L, caption_of=cap,
                               caption_lines=cap_lines,
                               sort_key=None if c.get("order", opts.get("order", "date")) == "color" else time_key)
                  for c in lib.cats() if any(i["category"] == c["id"] for i in items)]
    if heading:
        hw, hh = est_note(heading, 4.0, bold=True)
        board.add_note(f"<b>{esc(heading)}</b>", hw / 2, -hh / 2 - 120, scale=4.0, name=heading,
                       background_color="#00000000", text_color="#f2f2f2", size_hint=(hw, hh))
    if not blocks:
        msg = "아직 레퍼런스가 없어요.<br>인박스 폴더에 이미지를 넣으면 다음 정리 때 여기에 들어와요."
        board.add_note(msg, 600, 200, scale=2.0, name="안내", size_hint=(1800, 300))
        board.save(path)
        return 0
    canvas_w = int(L["columns"]) * L["block_width"] + (int(L["columns"]) - 1) * L["column_gap"]
    spots = skyline_pack([(b["w"], b["h"]) for b in blocks], canvas_w, L["block_gap"])
    count = 0
    for blk, (x0, y0) in zip(blocks, spots):
        g = board.add_group(blk["cat"]["label"], background_color=blk["cat"]["color"])
        for kind, e in blk["els"]:
            if kind == "note":
                board.add_note(e["html"], x0 + e["cx"], y0 + e["cy"], scale=e["scale"], parent=g, name=e["name"],
                               background_color=e["bg"], text_color=e["fg"], size_hint=e["size"])
                continue
            it = e["item"]
            try:
                disp = lib.display_file(it) if not embed else lib.display_file(it, embed=True)
                info = lib.display_info(disp)
            except Exception as ex:
                print(f"  ! 이미지를 보드에 넣지 못했어요 ({it['id']} {it.get('title')}): {ex}")
                continue
            f = info[1] / float(it["w"])  # display copy may be downscaled
            crop = tuple(v * f for v in e["crop"]) if e["crop"] else None
            iid = board.add_image(disp, x0 + e["cx"], y0 + e["cy"], scale=e["scale"] / f, name=it.get("title"),
                                  parent=g, crop=crop, source=disp if not embed else lib.p(it["file"]), embed=embed,
                                  info=info)
            c = e.get("caption")
            if c:  # child of the image, so it moves with the image in PureRef
                board.add_caption(c["html"], x0 + c["cx"], y0 + c["cy"], c["scale"], iid, name=c["name"],
                                  size_hint=c["size"])
            count += 1
    board.save(path)
    lib.save_display_info()
    return count + sum(1 for i in items if i["kind"] not in ("image", "video"))


def build_all(lib, quiet=False, only=None):
    opts = lib.cfg["boards_options"]
    items = list(lib.catalog["items"].values())
    bdir = lib.boards_dir()
    written = []
    path = os.path.join(bdir, opts["master"] + ".pur")
    written.append((path, build_board(lib, items, path)))
    if opts.get("per_category", True):
        for c in lib.cats():
            its = [i for i in items if i["category"] == c["id"]]
            path = os.path.join(bdir, c["folder"] + ".pur")
            if its:
                written.append((path, build_board(lib, its, path)))
            elif os.path.exists(path):  # category became empty: drop our board (user-saved ones are backed up)
                protect_board(lib, path)
                if os.path.exists(path):
                    os.remove(path)
    if opts.get("recent"):
        days = int(opts.get("recent_days", 14))
        cutoff = (dt.datetime.now() - dt.timedelta(days=days)).isoformat()
        its = [i for i in items if i.get("added", "") >= cutoff]
        path = os.path.join(bdir, opts["recent"] + ".pur")
        written.append((path, build_board(lib, its, path, heading=f"최근 {days}일 · {len(its)}개 · 날짜순",
                                          timeline=opts.get("recent_style", "timeline") == "timeline")))
    cur = load_json(lib.cfg_path) or lib.cfg  # merge: another run may have saved settings meanwhile
    cur.setdefault("state", {})["last_build"] = now_iso()
    save_json(lib.cfg_path, cur)
    lib.cfg = cur
    if not quiet:
        print_written(lib, written)
    return written


def print_written(lib, written):
    print("보드 업데이트:")
    for p, n in written:
        print(f"  {os.path.basename(p)} — {n}개")
    print(f"  폴더: {lib.boards_dir()}")


def cmd_build(lib, args):
    with lib.locked():
        build_all(lib)


def cmd_board(lib, args):
    items = list(lib.catalog["items"].values())
    if args.ids:
        want = [x.strip() for x in args.ids.split(",") if x.strip()]
        items = [lib.find_item(w) for w in want]
    else:
        items = filter_items(lib, items, args.query, args.category, args.tag)
    if not items:
        die("조건에 맞는 레퍼런스가 없어요.")
    d = os.path.join(lib.boards_dir(), "모음")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, slug(args.name, 60) + ".pur")
    with lib.locked():
        n = build_board(lib, items, path, heading=args.name, embed=True if args.embed else None)
    print(f"모음 보드 생성: {path} ({n}개{', 이미지 포함 — 다른 사람에게 보내도 열려요' if args.embed else ''})")


def filter_items(lib, items, query=None, category=None, tag=None, by=None):
    out = []
    terms = [t.lower() for t in (query or "").split() if t]
    for it in items:
        if category and it["category"] != category:
            continue
        if by and by not in str(it.get("labeled_by") or "claude"):  # claude · gemini · lite · a model name
            continue
        if tag and tag not in it.get("tags", []) + it.get("mood", []) + it.get("tone_tags", []):
            continue
        hay = " ".join([it.get("title", ""), it.get("subcategory", ""), it.get("note", ""), it.get("project", ""),
                        it.get("hint", ""), it.get("original_name", ""), it.get("hue_name", ""),
                        (lib.cat(it["category"]) or {}).get("label", ""), it.get("text", "")[:2000], it.get("url", ""),
                        it.get("ocr", ""), it.get("link_title", ""), item_date(it), short_date(item_date(it))]
                       + [p.get("hex", "") for p in it.get("palette") or []]
                       + it.get("tags", []) + it.get("mood", []) + it.get("tone_tags", [])).lower()
        squashed = re.sub(r"\s+", "", hay)  # OCR sometimes splits words with spaces
        if all(t in hay or t in squashed for t in terms):
            out.append(it)
    return out


def cmd_find(lib, args):
    items = filter_items(lib, list(lib.catalog["items"].values()), args.query, args.category, args.tag, args.by)
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=1))
        return
    print(f"{len(items)}개")
    for it in sorted(items, key=lambda i: i.get("added", ""), reverse=True)[: args.limit]:
        cat = (lib.cat(it["category"]) or {}).get("label", it["category"])
        print(f"  {it['id']}  [{cat} / {it.get('subcategory') or '-'}] {it.get('title')}  "
              f"#{' #'.join(it.get('tags', []))}  → {lib.p(it['file'])}")


def cmd_relabel(lib, args):
    with lib.locked():
        it = lib.find_item(args.id)
        if args.category:
            if not lib.cat(args.category):
                die(f"알 수 없는 분류: {args.category}")
            it["category"] = args.category
        for field in ("subcategory", "title", "note", "project"):
            v = getattr(args, field)
            if v is not None:
                it[field] = nfc(v).strip()
        if args.subcategory is not None:
            it["subcategory"] = canonical_sub(lib, it["category"], it["subcategory"])
        if args.date:
            try:
                it["date"] = dt.date.fromisoformat(args.date).isoformat()
            except ValueError:
                die("날짜는 YYYY-MM-DD 형식으로 주세요 (예: 2026-11-25)")
        if args.tags is not None:
            it["tags"] = normalize_list(args.tags)
        if args.add_tags:
            it["tags"] = list(dict.fromkeys(it.get("tags", []) + normalize_list(args.add_tags)))
        if args.mood is not None:
            it["mood"] = normalize_list(args.mood)
        old = lib.p(it["file"])
        ext = os.path.splitext(old)[1]
        date = os.path.basename(old)[:10] if re.match(r"\d{4}-\d{2}-\d{2}", os.path.basename(old)) \
            else dt.date.today().isoformat()
        new = lib.p(lib.cfg["library"], lib.cat(it["category"])["folder"], f"{date}_{slug(it['title'])}_{it['id'][:6]}{ext}")
        if (args.category or args.title) and os.path.exists(old) and old != new:  # only rename when needed
            os.makedirs(os.path.dirname(new), exist_ok=True)
            shutil.move(old, new)
            it["file"] = lib.rel(new)
        lib.save()
        print(f"수정됨: {it['id']} [{lib.cat(it['category'])['label']} / {it.get('subcategory') or '-'}] {it['title']}")
        if not args.no_build:
            build_all(lib)


def cmd_remove(lib, args):
    with lib.locked():
        it = lib.find_item(args.id)
        src = lib.p(it["file"])
        if os.path.exists(src):
            if not os.environ.get("REFSORT_NO_SYSTEM_TRASH") and os.path.exists("/usr/bin/trash") and subprocess.run(["/usr/bin/trash", src],
                                                                    capture_output=True).returncode == 0:
                print(f"휴지통으로 이동: {os.path.basename(src)}")
            else:
                dest = os.path.join(lib.home, "_휴지통", os.path.basename(src))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.move(src, dest)
                print(f"_휴지통 폴더로 이동: {dest}")
        for d in ("previews", "display", "sigs"):
            for f in glob.glob(os.path.join(lib.meta, d, it["id"] + "*")):
                os.remove(f)
        del lib.catalog["items"][it["id"]]
        lib.save()
        build_all(lib, quiet=True)
        print(f"목록에서 제거: {it['id']} {it.get('title')}")


def cmd_status(lib, args):
    items = list(lib.catalog["items"].values())
    per = {}
    for it in items:
        per.setdefault(it["category"], {}).setdefault(it.get("subcategory") or "", 0)
        per[it["category"]][it.get("subcategory") or ""] += 1
    srcs = []
    for s in lib.sources():
        ok = os.path.isdir(s["abs"])
        srcs.append({"name": s["name"], "path": s["abs"], "after_import": s.get("after_import"), "exists": ok})
    data = {"home": lib.home, "total": len(items), "pending": len(lib.pending["items"]),
            "categories": [{"id": c["id"], "label": c["label"], "count": sum(per.get(c["id"], {}).values()),
                            "subcategories": per.get(c["id"], {})} for c in lib.cats()],
            "sources": srcs, "boards": lib.boards_dir(),
            "last_build": lib.cfg.get("state", {}).get("last_build"),
            "backup": dict(backup_cfg(lib), last=lib.cfg.get("state", {}).get("last_backup")) if backup_cfg(lib) else None,
            "pureref_installed": os.path.exists(PUREREF_BIN)}
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return
    print(f"레퍼런스 {data['total']}개 · 분류 대기 {data['pending']}개 · 마지막 보드 생성 {data['last_build'] or '-'}")
    for c in data["categories"]:
        if c["count"]:
            subs = ", ".join(f"{k or '기타'} {v}" for k, v in sorted(c["subcategories"].items(), key=lambda kv: -kv[1]))
            print(f"  {c['label']} ({c['id']}): {c['count']}  — {subs}")
    print("소스 폴더:")
    for s in srcs:
        print(f"  {s['name']}: {s['path']} [{s['after_import']}]" + ("" if s["exists"] else "  ← 폴더 없음"))
    for c in (lib.cfg.get("discord") or {}).get("channels", []):
        print(f"  discord: #{c.get('name')} ({c['id']})")
    print(f"보드 폴더: {data['boards']}")
    bk = data["backup"]
    if bk:
        print(f"백업: {bk['path']} · {bk['every_days']:g}일마다 · 최근 {bk['keep']}개 보관 · "
              f"마지막 {bk['last'].replace('T', ' ') if bk['last'] else '-'}")


def cmd_taxonomy(lib, args):
    counts = {}
    for it in lib.catalog["items"].values():
        if it.get("subcategory"):
            c = counts.setdefault(it["category"], {})
            c[it["subcategory"]] = c.get(it["subcategory"], 0) + 1
    guide = lib.guide_path()
    if args.json:
        print(json.dumps({"guide": guide if os.path.exists(guide) else None,
                          "categories": [dict(c, subs=cat_subs(c), existing_subcategories=counts.get(c["id"], {}))
                                         for c in lib.cats()]}, ensure_ascii=False, indent=1))
        return
    print(f"분류지침: {guide}" if os.path.exists(guide) else "분류지침 파일 없음 (SKILL.md의 요약 기준을 따름)")
    for c in lib.cats():
        ex = counts.get(c["id"], {})
        rec = [s for s in cat_subs(c) if s not in ex]
        print(f"\n{c['id']:14} {c['label']} — {c['desc']}")
        if c.get("not"):
            print(f"{'':14} 아님: {c['not']}")
        if ex:
            print(f"{'':14} 쓰는 중: " + ", ".join(f"{k}({v})" for k, v in sorted(ex.items(), key=lambda kv: -kv[1])))
        if rec:
            print(f"{'':14} 권장: " + ", ".join(rec))


def cmd_sources(lib, args):
    srcs = lib.cfg.setdefault("sources", [])
    if args.action == "add":
        if not args.name or not args.path:
            die("사용법: sources add <이름> <폴더경로> [--after move|archive|keep]")
        if any(s["name"] == args.name for s in srcs):
            die(f"이미 있는 소스 이름: {args.name}")
        path = os.path.abspath(os.path.expanduser(args.path))
        if not os.path.isdir(path):
            die(f"폴더가 없어요: {path}")
        if nfc(os.path.basename(path.rstrip("/"))) in ("My Drive", "내 드라이브") and "/CloudStorage/" in path:
            die("드라이브 전체는 소스로 쓸 수 없어요. 그 안의 레퍼런스용 폴더를 지정하세요.")
        b = backup_cfg(lib)
        if b and (inside(path, os.path.expanduser(b["path"])) or inside(os.path.expanduser(b["path"]), path)):
            die(f"백업 폴더와 겹치는 곳은 소스로 쓸 수 없어요: {b['path']}")
        srcs.append({"name": args.name, "path": path, "after_import": args.after})
        lib.save_cfg()
        print(f"소스 추가: {args.name} → {path} [{args.after}]")
    elif args.action == "remove":
        before = len(srcs)
        lib.cfg["sources"] = [s for s in srcs if s["name"] != args.name]
        lib.save_cfg()
        print("삭제됨" if len(lib.cfg["sources"]) < before else "그런 소스가 없어요")
    elif args.action == "detect-drive":
        found = []
        for root in glob.glob(os.path.expanduser("~/Library/CloudStorage/GoogleDrive-*")):
            for mine in ("My Drive", "내 드라이브"):
                if os.path.isdir(os.path.join(root, mine)):
                    found.append(os.path.join(root, mine))
        if not found:
            print("Google Drive 데스크톱 앱의 동기화 폴더를 찾지 못했어요 (~/Library/CloudStorage/GoogleDrive-*).")
        for f in found:
            print(f)
    else:
        for s in lib.sources():
            print(f"{s['name']}: {s['abs']} [{s.get('after_import')}]" + ("" if os.path.isdir(s["abs"]) else "  ← 폴더 없음"))


# ----------------------------------------------------------------------------- backup (e.g. to Google Drive)
# Every `every_days` days the hourly run (ingest) writes the master board with its images embedded -- one file
# that opens on any computer -- into the backup folder as <master>_<YYYY-MM-DD>.pur and keeps the newest `keep`.
BACKUP_DEFAULTS = {"every_days": 3, "keep": 5}


def backup_cfg(lib):
    b = lib.cfg.get("backup") or {}
    return dict(BACKUP_DEFAULTS, **b) if b.get("path") else None


def inside(path, root):
    """True when `path` is `root` itself or somewhere below it."""
    a, b = nfc(os.path.realpath(path)).rstrip("/"), nfc(os.path.realpath(root)).rstrip("/")
    return a == b or a.startswith(b + "/")


def backup_files(lib, dest):
    """Our dated backups in the backup folder, oldest first. Other files there are never touched."""
    pat = re.compile(re.escape(nfc(lib.cfg["boards_options"]["master"])) + r"_\d{4}-\d{2}-\d{2}\.pur")
    try:
        names = os.listdir(dest)
    except OSError:
        return []
    return [n for _, n in sorted((nfc(n), n) for n in names if pat.fullmatch(nfc(n)))]


def backup_due(lib, now=None):
    b = backup_cfg(lib)
    if not b:
        return False
    try:
        last = dt.datetime.fromisoformat((lib.cfg.get("state") or {}).get("last_backup"))
    except (TypeError, ValueError):
        return True  # never backed up
    # 30 min of slack: the hourly run starts a minute early or late, and the backup should stay on its hour
    return (now or dt.datetime.now()) - last >= dt.timedelta(days=float(b["every_days"]), minutes=-30)


BACKUP_ORIGINALS = "원본"  # <backup>/원본/<id><ext>: every original once, by id (renames don't copy again), never deleted
BACKUP_META = "분류정보"  # <backup>/분류정보_YYYY-MM-DD.zip: catalog, settings, 분류지침 — rotated like the boards
META_FILES = ("catalog.json", "config.json", "seen.json", "discord_state.json")


def copy_atomic(src, dst):
    """Copy under a hidden name, then rename: a sync (Google Drive) never picks up a half-written file."""
    part = os.path.join(os.path.dirname(dst), f".{os.path.basename(dst)}.part")
    try:
        shutil.copyfile(src, part)
        os.replace(part, dst)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(part)
        raise


def backup_originals(lib, dest):
    """Copy each reference's original into <backup>/원본/ once. Returns (copied, total, missing titles).
    Only sizes are read there, so online-only files of a Drive folder are never downloaded."""
    odir = os.path.join(dest, BACKUP_ORIGINALS)
    os.makedirs(odir, exist_ok=True)
    have = {}
    for n in os.listdir(odir):
        if not n.startswith("."):
            with contextlib.suppress(OSError):
                have[nfc(n)] = os.path.getsize(os.path.join(odir, n))
    copied, missing = 0, []
    items = list(lib.catalog["items"].values())
    for it in items:
        src = lib.p(it.get("file", ""))
        name = it["id"] + os.path.splitext(src)[1].lower()
        try:
            size = os.path.getsize(src)
        except OSError:
            missing.append(it.get("title") or it["id"])
            continue
        if have.get(name) != size:  # new, or the original changed
            copy_atomic(src, os.path.join(odir, name))
            copied += 1
    return copied, len(items), missing


def backup_meta(lib, dest):
    """Zip the classification data (catalog, settings, 분류지침) into <backup>/분류정보_<date>.zip."""
    name = f"{BACKUP_META}_{dt.date.today().isoformat()}.zip"
    work = tempfile.mkdtemp(prefix="meta-", dir=lib.meta)
    try:
        local = os.path.join(work, name)
        with zipfile.ZipFile(local, "w", zipfile.ZIP_DEFLATED) as z:
            for f in META_FILES:
                if os.path.exists(os.path.join(lib.meta, f)):
                    z.write(os.path.join(lib.meta, f), f)
            if os.path.exists(lib.guide_path()):
                z.write(lib.guide_path(), GUIDE_NAME)
        copy_atomic(local, os.path.join(dest, name))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return name


def meta_files(dest):
    pat = re.compile(re.escape(BACKUP_META) + r"_\d{4}-\d{2}-\d{2}\.zip")
    try:
        names = os.listdir(dest)
    except OSError:
        return []
    return [n for _, n in sorted((nfc(n), n) for n in names if pat.fullmatch(nfc(n)))]  # Drive may hand back NFD


def run_backup(lib):
    """Write the master board, images embedded, into the backup folder — plus the originals and the
    classification data unless `backup.originals` is false. Returns (path, count, bytes, removed, extra)."""
    b = backup_cfg(lib)
    if not b:
        raise RuntimeError("백업 폴더가 설정되지 않았어요 → `backup setup <폴더>`")
    dest = os.path.expanduser(b["path"])
    if not os.path.isdir(dest):
        if not os.path.isdir(os.path.dirname(dest.rstrip("/"))):
            raise RuntimeError(f"백업 폴더에 갈 수 없어요: {dest}{cloud_hint(dest)}")
        os.makedirs(dest)  # the user removed it: make it again
    name = f"{lib.cfg['boards_options']['master']}_{dt.date.today().isoformat()}.pur"
    final, part = os.path.join(dest, name), os.path.join(dest, f".{name}.part")
    work = tempfile.mkdtemp(prefix="backup-", dir=lib.meta)
    try:
        local = os.path.join(work, name)
        count = build_board(lib, list(lib.catalog["items"].values()), local, embed=True)
        try:  # copy under a hidden name, then rename: a sync never picks up a half-written board
            shutil.copyfile(local, part)
            os.replace(part, final)
        except BaseException:
            with contextlib.suppress(OSError):
                os.remove(part)
            raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
    extra = None
    if b.get("originals", True):
        copied, total, missing = backup_originals(lib, dest)
        extra = {"copied": copied, "total": total, "missing": missing, "meta": backup_meta(lib, dest)}
    keep = max(1, int(b["keep"]))
    removed = []
    for old in backup_files(lib, dest)[:-keep] + meta_files(dest)[:-keep]:  # 원본/ is never pruned
        with contextlib.suppress(OSError):
            os.remove(os.path.join(dest, old))  # Google Drive keeps deleted files in its trash for 30 days
            removed.append(old)
    st = lib.cfg.setdefault("state", {})
    st.update(last_backup=now_iso(), last_backup_file=name)
    st.pop("last_backup_error", None)
    lib.save_cfg()
    return final, count, os.path.getsize(final), removed, extra


def backup_line(path, count, size, removed, extra=None):
    line = (f"백업 완료: 전체 보드 {count}개, 이미지 포함 {size / 1e6:.1f}MB → "
            f"{os.path.basename(os.path.dirname(path))}/{os.path.basename(path)}")
    if extra:
        line += (f" · 원본 {extra['total'] - len(extra['missing'])}개 보관(새로 {extra['copied']}개) · {extra['meta']}"
                 + (f" · ! 원본이 없어 못 넣은 것 {len(extra['missing'])}개: {', '.join(extra['missing'][:3])}"
                    if extra["missing"] else ""))
    return line + (f" · 오래된 백업 {len(removed)}개 지움" if removed else "")


def maybe_backup(lib):
    """Called by ingest (so by the hourly run): back up when it is due. Never raises; returns report lines."""
    if not backup_due(lib):
        return []
    try:
        return [backup_line(*run_backup(lib))]
    except Exception as e:  # e.g. the Google Drive app is not running: try again on the next run
        lib.cfg.setdefault("state", {})["last_backup_error"] = f"{now_iso()} {e}"
        lib.save_cfg()
        return [f"! 백업 실패(다음 정리 때 다시 시도): {e}"]


def cmd_backup(lib, args):
    b = backup_cfg(lib)
    if args.action == "setup":
        if not args.path:
            die("사용법: backup setup <백업 폴더> [--every 3] [--keep 5]")
        dest = os.path.abspath(os.path.expanduser(args.path))
        for s in lib.sources():
            if inside(dest, s["abs"]) or inside(s["abs"], dest):
                die(f"소스 폴더 '{s['name']}'와 겹치는 곳에는 백업할 수 없어요: {dest}")
        if inside(dest, lib.p(lib.cfg["library"])):
            die("라이브러리 폴더 안에는 백업할 수 없어요.")
        every = args.every if args.every is not None else (b or BACKUP_DEFAULTS)["every_days"]
        keep = args.keep if args.keep is not None else (b or BACKUP_DEFAULTS)["keep"]
        if every <= 0 or keep < 1:
            die("--every 는 0보다 크게, --keep 은 1 이상으로 정하세요.")
        if not os.path.isdir(dest):
            if not os.path.isdir(os.path.dirname(dest)):
                die(f"상위 폴더가 없어요: {os.path.dirname(dest)}")
            os.makedirs(dest)
        originals = not getattr(args, "boards_only", False)
        with lib.locked():
            lib.cfg["backup"] = {"path": dest, "every_days": every, "keep": keep, "originals": originals}
            lib.save_cfg()
        print(f"자동 백업 설정: {dest}\n  {every:g}일마다(매시간 정리 때 확인) · 최근 {keep}개 보관"
              + ("\n  원본은 원본/ 폴더에 한 번씩(지우지 않음), 분류 정보는 분류정보_날짜.zip 으로 함께 백업해요"
                 if originals else "\n  보드 파일만 백업해요(원본·분류 정보 빼기: --boards-only)"))
        return
    if args.action == "restore":
        return cmd_backup_restore(lib, args)
    if args.action == "off":
        with lib.locked():
            lib.cfg.pop("backup", None)
            lib.save_cfg()
        print("자동 백업을 껐어요. 이미 만든 백업 파일은 그대로 있어요.")
        return
    if not b:
        print("자동 백업: 꺼짐 → `backup setup <백업 폴더> [--every 3] [--keep 5]`")
        return
    if args.action == "now":
        try:
            with lib.locked():
                line = backup_line(*run_backup(lib))
        except (RuntimeError, OSError) as e:
            die(f"백업하지 못했어요: {e}")
        print(line)
        return
    dest = os.path.expanduser(b["path"])
    st = lib.cfg.get("state") or {}
    last = st.get("last_backup")
    print(f"백업 폴더: {dest}" + ("" if os.path.isdir(dest) else "  ← 지금 열 수 없음" + cloud_hint(dest)))
    print(f"주기: {b['every_days']:g}일마다(매시간 정리 때 확인) · 보관: 최근 {b['keep']}개")
    if last:
        nxt = dt.datetime.fromisoformat(last) + dt.timedelta(days=float(b["every_days"]))
        print(f"마지막 백업: {last.replace('T', ' ')} ({st.get('last_backup_file', '')})"
              f" · 다음: {nxt:%Y-%m-%d %H}시쯤 이후 첫 정리 때")
    else:
        print("마지막 백업: 없음 · 다음: 다음 정리 때")
    if st.get("last_backup_error"):
        print(f"! 마지막 실패: {st['last_backup_error']}")
    if b.get("originals", True):
        odir = os.path.join(dest, BACKUP_ORIGINALS)
        n = len([x for x in os.listdir(odir) if not x.startswith(".")]) if os.path.isdir(odir) else 0
        print(f"원본: {BACKUP_ORIGINALS}/ 에 {n}개(지우지 않음) · 분류 정보: " + (", ".join(meta_files(dest)) or "아직 없음"))
    else:
        print("원본·분류 정보: 백업 안 함(--boards-only) → 다시 넣으려면 `backup setup <폴더>`")
    for f in backup_files(lib, dest):
        try:
            print(f"  {f}  {os.path.getsize(os.path.join(dest, f)) / 1e6:.1f}MB")
        except OSError:
            print(f"  {f}")


def cmd_backup_restore(lib, args):
    """Bring a library back from a backup folder: 분류정보_<date>.zip (catalog, settings, 분류지침) + 원본/.
    Only into an empty library (a fresh `init`), and nothing that exists is overwritten."""
    src = os.path.abspath(os.path.expanduser(args.path or (backup_cfg(lib) or {}).get("path") or ""))
    zips = [z for z in meta_files(src) if not args.date or args.date in z]
    if not zips:
        die(f"분류 정보 백업({BACKUP_META}_날짜.zip)이 없어요: {src}")
    if lib.catalog["items"] or lib.pending["items"]:
        die("이 라이브러리에는 이미 레퍼런스가 있어요. 되살리기는 새 빈 라이브러리에서만 해요:\n"
            "  refsort.py --home <새 폴더> init  →  refsort.py --home <새 폴더> backup restore <백업 폴더>")
    zpath = os.path.join(src, zips[-1])
    with lib.locked():
        with zipfile.ZipFile(zpath) as z:
            names = set(z.namelist())
            if "catalog.json" not in names:
                die(f"{zips[-1]} 안에 catalog.json 이 없어요")
            catalog = json.loads(z.read("catalog.json"))
            old = json.loads(z.read("config.json")) if "config.json" in names else {}
            for f in ("seen.json", "discord_state.json"):
                if f in names:
                    with open(os.path.join(lib.meta, f), "wb") as out:
                        out.write(z.read(f))
            if GUIDE_NAME in names:
                g = lib.guide_path()
                if os.path.exists(g):
                    shutil.copy2(g, os.path.join(lib.meta, GUIDE_NAME.replace(".md", "-이전.md")))
                with open(g, "wb") as out:
                    out.write(z.read(GUIDE_NAME))
        # categories, board options, Discord channels and the backup setting come back; sources (absolute paths
        # of the old Mac), Gemini and the run state stay as this library has them
        for k, v in old.items():
            if k not in ("sources", "ai", "state"):
                lib.cfg[k] = v
        lib.save_cfg()
        for d in (lib.cfg["inbox"], lib.cfg["boards"], os.path.join(lib.cfg["boards"], "모음")):
            os.makedirs(lib.p(d), exist_ok=True)
        for c in lib.cats():
            os.makedirs(lib.p(lib.cfg["library"], c["folder"]), exist_ok=True)
        copied, missing = 0, []
        odir = os.path.join(src, BACKUP_ORIGINALS)
        for it in catalog.get("items", {}).values():
            dst = lib.p(it["file"])
            if os.path.exists(dst):
                continue
            orig = os.path.join(odir, it["id"] + os.path.splitext(dst)[1].lower())
            if not os.path.exists(orig):
                missing.append(it.get("title") or it["id"])
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            copy_atomic(orig, dst)  # a Drive online-only file is downloaded here
            copied += 1
        lib.catalog = catalog
        lib.save()
    print(f"되살림: {zips[-1]} · 레퍼런스 {len(catalog.get('items', {}))}개 · 원본 {copied}개 복사")
    if missing:
        print(f"  ! 백업에 원본이 없는 것 {len(missing)}개(목록에는 남김): {', '.join(missing[:5])}")
    if old.get("sources"):
        extra = [s["name"] for s in old["sources"] if s.get("name") != "mac"]
        if extra:
            print(f"  · 예전 소스 폴더({', '.join(extra)})는 다시 연결해 주세요 → `sources add`")
    if (old.get("ai") or {}).get("provider") == "gemini":
        print("  · Gemini 자동 정리를 쓰던 라이브러리예요 → `ai setup` → `schedule install`")
    cmd_reindex(lib, argparse.Namespace(force=False, colors=False))  # duplicate-check signatures
    build_all(lib)


def cmd_render(lib, args):
    """Export a PNG preview of a board with a private, isolated PureRef instance."""
    if not os.path.exists(PUREREF_BIN):
        die("PureRef가 /Applications 에 없어요.")
    board = args.board or os.path.join(lib.boards_dir(), lib.cfg["boards_options"]["master"] + ".pur")
    if not os.path.isabs(board):
        board = os.path.join(lib.boards_dir(), board if board.endswith(".pur") else board + ".pur")
    try:
        rect = purfile.read_scene_rect(board)
    except Exception:
        rect = None  # e.g. a board re-saved by PureRef itself
    width = int(args.width)
    size = f";{width};{max(1, round(width * rect[3] / rect[2]))}" if rect else ""
    out = args.out or os.path.join(lib.meta, "renders", os.path.splitext(os.path.basename(board))[0] + ".png")
    prof_tmp = os.path.join(RENDER_PROFILE, "tmp")
    os.makedirs(os.path.join(RENDER_PROFILE, ".config", "PureRef"), exist_ok=True)
    os.makedirs(prof_tmp, exist_ok=True)
    version = "2.1.4"
    real_ini = os.path.expanduser("~/.config/PureRef/PureRef.ini")
    if os.path.exists(real_ini):
        m = re.search(r"^Version=(.+)$", open(real_ini, encoding="utf-8", errors="replace").read(), re.M)
        version = m.group(1).strip() if m else version
    with open(os.path.join(RENDER_PROFILE, ".config", "PureRef", "PureRef.ini"), "w") as f:
        f.write(f"[Analytics_Settings]\nAllowAnalytics=false\n\n[General_Settings]\nVersion={version}\nOpenFilesIn=NewWindow\n")
    work = tempfile.mkdtemp(dir=prof_tmp)
    try:
        shutil.copy2(board, os.path.join(work, "board.pur"))
        env = dict(os.environ, HOME=RENDER_PROFILE, CFFIXED_USER_HOME=RENDER_PROFILE, TMPDIR=prof_tmp + "/")
        cmd = [PUREREF_BIN, "-c", f"load;{work}/board.pur", "-c", f"exportScene;{work}/out.png{size}",
               "-c", "exit"]
        try:
            subprocess.run(cmd, env=env, capture_output=True, timeout=180)
        except subprocess.TimeoutExpired:
            die("PureRef 미리보기 렌더링이 시간 초과됐어요.")
        if not os.path.exists(os.path.join(work, "out.png")):
            die("PureRef가 미리보기를 만들지 못했어요.")
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        shutil.move(os.path.join(work, "out.png"), out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(out)


# ----------------------------------------------------------------------------- Discord channel source
# A bot (created by the user) reads one or more channels over the REST API; nothing runs in the background.
DISCORD_API = os.environ.get("REFSORT_DISCORD_API", "https://discord.com/api/v10")
DISCORD_KEYCHAIN = "refsort-discord-bot"
DISCORD_UA = "DiscordBot (https://localhost/refsort, 1.0)"
TOKEN_HELP = ("Discord 봇 토큰이 키체인에 없어요. 터미널에서 아래 명령을 실행하고, 물어보면 토큰을 붙여넣으세요(두 번):\n"
              f'  security add-generic-password -U -a "$USER" -s {DISCORD_KEYCHAIN} -w')


class DiscordError(Exception):
    pass


def discord_token():
    if os.environ.get("REFSORT_DISCORD_TOKEN"):  # tests only
        return os.environ["REFSORT_DISCORD_TOKEN"]
    r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", DISCORD_KEYCHAIN, "-w"],
                       capture_output=True, text=True)
    tok = r.stdout.strip()
    return tok if r.returncode == 0 and tok else None


def discord_api(token, method, path, params=None):
    url = DISCORD_API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for _ in range(5):
        req = urllib.request.Request(url, method=method, data=b"" if method == "PUT" else None,
                                     headers={"Authorization": "Bot " + token, "User-Agent": DISCORD_UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
            return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code == 429:
                try:
                    wait = float(json.loads(e.read() or b"{}").get("retry_after", 1))
                except Exception:
                    wait = 1.0
                time.sleep(min(wait, 15) + 0.25)
                continue
            raise DiscordError({401: "봇 토큰이 올바르지 않아요 (키체인의 토큰을 다시 저장하세요)",
                                403: "봇에게 이 채널 권한이 없어요 (채널 보기 · 메시지 기록 보기 · 반응 추가)",
                                404: "채널을 찾을 수 없어요 (채널 링크와 봇 초대를 확인하세요)"}
                               .get(e.code, f"Discord API 오류 HTTP {e.code}"))
        except urllib.error.URLError as e:
            raise DiscordError(f"Discord에 연결하지 못했어요: {e.reason}")
    raise DiscordError("Discord 요청 한도를 넘었어요. 잠시 후 다시 시도하세요")


def parse_channel(ref):
    m = re.search(r"discord(?:app)?\.com/channels/(@me|\d+)/(\d+)", ref or "")
    if m:
        return m.group(2), (None if m.group(1) == "@me" else m.group(1))
    if re.fullmatch(r"\s*\d{15,22}\s*", ref or ""):
        return ref.strip(), None
    die("Discord 채널 링크(https://discord.com/channels/…)나 채널 ID를 알려 주세요.")


def discord_jobs(m, ch, tmpdir, notes):
    """Files to stage for one message: attachments, linked images (or link notes), else a text memo."""
    link = f"https://discord.com/channels/{ch.get('guild_id') or '@me'}/{ch['id']}/{m['id']}"
    content = m.get("content") or ""
    urls = []
    for u in re.findall(r"https?://[^\s<>]+", content):
        u = u.rstrip(").,!?'\"")
        if u not in urls:
            urls.append(u)
    text = re.sub(r"<?https?://[^\s<>]+>?", " ", content)
    text = re.sub(r"<a?:\w+:\d+>|<(?:@[!&]?|#)\d+>", " ", text)  # custom emoji, mentions
    text = "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()).strip()
    hint = re.sub(r"\s+", " ", text)[:200]
    work = os.path.join(tmpdir, str(m["id"]))
    os.makedirs(work, exist_ok=True)
    jobs, retry = [], False
    extra = {"discord_msg": [str(ch["id"]), str(m["id"])]}
    try:  # when it was posted, in local time
        posted = dt.datetime.fromisoformat(m["timestamp"]).astimezone()
        extra["date"], extra["posted"] = posted.date().isoformat(), posted.replace(microsecond=0).isoformat()
    except (KeyError, ValueError, TypeError):
        pass
    for a in m.get("attachments") or []:
        name = a.get("filename") or "file"
        ext = os.path.splitext(name)[1].lower()
        ctype = (a.get("content_type") or "").split(";")[0].strip().lower()
        if not ext and ctype in MIME_EXT:
            ext = MIME_EXT[ctype]
        if not (ext in IMAGE_EXT or ext in VIDEO_EXT or ext in TEXT_EXT or ext in LINK_EXT):
            notes.append(f"Discord: 지원하지 않는 첨부라 건너뛰었어요 ({name})")
            continue
        safe = re.sub(r"[^\w.\-가-힣]+", "_", os.path.splitext(name)[0])[:50] or "file"
        path = os.path.join(work, f"{a.get('id', 'att')}_{safe}{ext}")
        try:
            req = urllib.request.Request(a["url"], headers={"User-Agent": DISCORD_UA})
            with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
                shutil.copyfileobj(r, f)
            jobs.append((path, "discord", link, "temp", hint, extra))
        except Exception as e:
            notes.append(f"Discord: 첨부를 받지 못했어요 ({name}): {e}")
            retry = True  # transient (network): try this message again next time
    for i, u in enumerate(urls):
        try:  # unreachable pages come back as link notes, so a link is never lost
            jobs.append((fetch_url(u, os.path.join(work, f"url{i}")), "discord", u, "temp", hint, extra))
        except Exception as e:
            notes.append(f"Discord: 링크를 처리하지 못했어요 ({u}): {e}")
    if not jobs and text and not m.get("attachments") and not urls:  # captions of attachments are hints, not memos
        path = os.path.join(work, f"discord-memo-{m['id']}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        jobs.append((path, "discord", link, "temp", "", extra))
    return jobs, retry


def discord_sync(lib):
    """Pull new messages from the configured channels into the pending list. Caller holds the lock."""
    dc = lib.cfg.get("discord") or {}
    chans = dc.get("channels") or []
    if not chans:
        return [], []
    token = discord_token()
    if not token:
        return [], [TOKEN_HELP]
    state_path = os.path.join(lib.meta, "discord_state.json")
    state = load_json(state_path, {})
    authors = {str(a) for a in dc.get("authors") or []}
    react = dc.get("react", "📥")
    react_dup = dc.get("react_dup", "🔁")
    added, notes = [], []
    tmpdir = tempfile.mkdtemp(prefix="refsort-discord-")
    try:
        for ch in chans:
            cid, label = ch["id"], "#" + (ch.get("name") or ch["id"])
            try:
                after, msgs = state.get(cid) or ch.get("start_id") or "0", []
                while True:
                    batch = discord_api(token, "GET", f"/channels/{cid}/messages", {"after": after, "limit": 100}) or []
                    batch.sort(key=lambda x: int(x["id"]))
                    msgs += batch
                    if len(batch) < 100:
                        break
                    after = batch[-1]["id"]
                blank = 0
                retries = state.setdefault("_retries", {})
                for m in msgs:
                    au = m.get("author") or {}
                    if (not au.get("bot") and m.get("type", 0) in (0, 19)
                            and (not authors or str(au.get("id")) in authors)):
                        if not (m.get("content") or m.get("attachments") or m.get("embeds")):
                            blank += 1
                        jobs, retry = discord_jobs(m, ch, tmpdir, notes)
                        if retry:
                            retries[m["id"]] = retries.get(m["id"], 0) + 1
                            if retries[m["id"]] < 3:
                                notes.append(f"Discord {label}: 첨부를 받지 못한 메시지가 있어 다음 정리 때 다시 시도해요.")
                                break  # keep the channel position so this message is retried
                            notes.append(f"Discord {label}: 3번 실패한 첨부는 건너뛰어요 (메시지 {m['id']}).")
                        retries.pop(m["id"], None)
                        dup_ids = []
                        got = _stage_jobs(lib, jobs, notes, dups=dup_ids)
                        added += got
                        # 📥 = taken in, 🔁 = (some of it) already in the library, so skipped
                        for emoji in ([react] if got and react else []) + ([react_dup] if dup_ids and react_dup else []):
                            try:
                                discord_api(token, "PUT", f"/channels/{cid}/messages/{m['id']}/reactions/"
                                                          f"{urllib.parse.quote(emoji)}/@me")
                            except DiscordError:
                                pass
                    state[cid] = m["id"]
                if blank:
                    notes.append(f"Discord {label}: 내용이 비어 있는 메시지 {blank}개 — 개발자 포털에서 봇의 "
                                 "Message Content Intent를 켜 주세요.")
            except DiscordError as e:
                notes.append(f"Discord {label}: {e}")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
        save_json(state_path, state)
    return added, notes


def discord_mark_filed(lib, entries):
    """React ✅ on the Discord messages whose references were just filed (best effort)."""
    msgs = {tuple(e["discord_msg"]) for e in entries if e.get("discord_msg")}
    emoji = (lib.cfg.get("discord") or {}).get("react_done", "✅")
    token = discord_token() if msgs and emoji else None
    for cid, mid in sorted(msgs) if token else []:
        try:
            discord_api(token, "PUT", f"/channels/{cid}/messages/{mid}/reactions/{urllib.parse.quote(emoji)}/@me")
        except DiscordError:
            pass


def cmd_discord(lib, args):
    dc = lib.cfg.setdefault("discord", {"channels": [], "authors": [], "react": "📥"})
    state_path = os.path.join(lib.meta, "discord_state.json")
    if args.action == "setup":
        token = discord_token() or die(TOKEN_HELP)
        cid, gid = parse_channel(args.channel)
        try:
            me = discord_api(token, "GET", "/users/@me")
            ch = discord_api(token, "GET", f"/channels/{cid}")
            recent = discord_api(token, "GET", f"/channels/{cid}/messages",
                                 {"limit": max(1, min(int(args.backfill or 1), 100))}) or []
        except DiscordError as e:
            die(f"Discord 연결 실패: {e}")
        ids = sorted(int(m["id"]) for m in recent)
        if args.backfill and ids:
            start = str(ids[0] - 1)
        else:
            start = str(ids[-1]) if ids else str(ch.get("last_message_id") or "0")
        entry = {"id": cid, "guild_id": ch.get("guild_id") or gid, "name": ch.get("name") or "DM", "start_id": start}
        dc["channels"] = [c for c in dc.get("channels", []) if c["id"] != cid] + [entry]
        if args.author:
            dc["authors"] = sorted(set(dc.get("authors") or []) | {a.strip() for a in args.author.split(",") if a.strip()})
        lib.save_cfg()
        state = load_json(state_path, {})
        state[cid] = start
        save_json(state_path, state)
        print(f"Discord 연결됨: 봇 {me.get('username')} → #{entry['name']} ({cid})")
        print("이 채널에 올리는 이미지·링크·메모는 다음 정리(ingest) 때 들어와요."
              + (f" 최근 메시지 {len(ids)}개도 함께 가져와요." if args.backfill else ""))
    elif args.action == "remove":
        cid = parse_channel(args.channel)[0] if args.channel else die("연결을 끊을 채널을 알려 주세요.")
        before = len(dc.get("channels", []))
        dc["channels"] = [c for c in dc.get("channels", []) if c["id"] != cid]
        lib.save_cfg()
        print("연결을 끊었어요" if len(dc["channels"]) < before else "연결된 채널이 아니에요")
    elif args.action == "sync":
        with lib.locked():
            added, notes = discord_sync(lib)
            lib.save()
        print(f"Discord에서 {len(added)}개 가져옴 (분류 대기 {len(lib.pending['items'])}개)")
        for it in added:
            print(describe_pending(lib, it))
        for n in notes:
            print("  ! " + n)
    else:
        token = discord_token()
        print("봇 토큰: " + ("키체인에 저장됨" if token else "없음"))
        if token:
            try:
                print("봇 계정: " + str(discord_api(token, "GET", "/users/@me").get("username")))
            except DiscordError as e:
                print("  ! " + str(e))
        state = load_json(state_path, {})
        for c in dc.get("channels", []):
            print(f"채널 #{c.get('name')} ({c['id']}) · 마지막 확인 메시지 {state.get(c['id'], c.get('start_id'))}")
        if not dc.get("channels"):
            print("연결된 채널 없음 → refsort.py discord setup <채널 링크>")
        print("허용 작성자: " + (", ".join(dc.get("authors") or []) or "모두 (봇 제외)"))


def cmd_check(lib, args):
    """Health check of the whole system: ✓ for fine, ! for things to look at."""
    ok, warn = [], []
    items = list(lib.catalog["items"].values())
    if os.path.exists(PUREREF_BIN):
        ok.append("PureRef 설치됨")
    else:
        warn.append("PureRef가 /Applications 에 없어요")
    try:
        refimg_bin()
        ok.append("이미지 도우미(refimg) 정상")
    except SystemExit:
        warn.append("이미지 도우미(refimg)를 빌드하지 못했어요 — Xcode Command Line Tools 확인")
    missing = [i for i in items if not os.path.exists(lib.p(i["file"]))]
    if missing:
        warn.append(f"원본 파일이 없는 항목 {len(missing)}개: "
                    + ", ".join(f"{i['id']} {i.get('title')}" for i in missing[:5])
                    + " → 파일을 라이브러리 폴더에 되돌리거나 `remove <id>`")
    else:
        ok.append(f"레퍼런스 {len(items)}개 원본 모두 있음")
    known = {os.path.normpath(lib.p(i["file"])) for i in items}
    stray = 0
    for c in lib.cats():
        for dp, dn, fns in os.walk(lib.p(lib.cfg["library"], c["folder"])):
            dn[:] = [d for d in dn if not d.startswith(".")]
            stray += sum(1 for f in fns if not f.startswith(".") and os.path.normpath(os.path.join(dp, f)) not in known)
    if stray:
        warn.append(f"라이브러리 폴더에 아직 등록 안 된 파일 {stray}개 → 다음 정리 때 그 폴더의 분류로 들어가요")
    pend = list(lib.pending["items"].values())
    if pend:
        oldest = min(p.get("found", "") for p in pend)
        todo = ("다음 Claude 정리 때(매시 정각) 정리돼요" if claude_first(lib)
                else "다음 자동 정리 때 정리돼요(바로: `auto`)" if gemini_auto_on(lib) else "'레퍼런스 정리해줘'")
        warn.append(f"분류 대기 {len(pend)}개 (가장 오래된 것 {oldest[:16].replace('T', ' ')}) → {todo}")
    else:
        ok.append("분류 대기 없음")
    no_sub = [i for i in items if not i.get("subcategory") and i["category"] != "etc"]
    review = [i for i in items if "확인필요" in i.get("tags", [])]
    no_ocr = [i for i in items if i["kind"] == "image" and "ocr" not in i]
    if no_sub:
        warn.append(f"세부분류가 빈 항목 {len(no_sub)}개: " + ", ".join(i.get("title", "") for i in no_sub[:5]))
    if review:
        warn.append(f"'확인필요' 태그 {len(review)}개: " + ", ".join(i.get("title", "") for i in review[:5]))
    if no_ocr and lib.cfg.get("ocr", True):
        warn.append(f"글자 인식(OCR)이 안 된 이미지 {len(no_ocr)}개 → `reindex`")
    for c in lib.cats():
        groups = {}
        for i in items:
            if i["category"] == c["id"] and i.get("subcategory"):
                groups.setdefault(_norm_sub(i["subcategory"]), set()).add(i["subcategory"])
        for spellings in groups.values():
            if len(spellings) > 1:
                std = canonical_sub(lib, c["id"], sorted(spellings)[0])
                warn.append(f"{c['label']}: 표기만 다른 세부분류 {', '.join(sorted(spellings))} "
                            f"→ `subrename {c['id']} <옛 이름> {std}` 로 통일")
    foreign = []
    for f in sorted(glob.glob(os.path.join(lib.boards_dir(), "*.pur"))):
        with open(f, "rb") as fh:
            if fh.read(16) != b"SQLite format 3\x00":
                foreign.append(os.path.basename(f))
    if foreign:
        warn.append("PureRef에서 직접 저장된 생성 보드: " + ", ".join(foreign)
                    + " → 다음 생성 때 보드/_백업 으로 옮겨져요 (다듬을 보드는 다른 이름으로 저장 권장)")
    last = lib.cfg.get("state", {}).get("last_build")
    ok.append(f"마지막 보드 생성 {last.replace('T', ' ') if last else '-'}")
    for s in lib.sources():
        if os.path.isdir(s["abs"]):
            ok.append(f"소스 폴더 '{s['name']}' 정상")
        else:
            warn.append(f"소스 폴더 '{s['name']}'가 없어요: {s['abs']}{cloud_hint(s['abs'])}")
    b = backup_cfg(lib)
    if b:
        dest, st = os.path.expanduser(b["path"]), lib.cfg.get("state") or {}
        last = st.get("last_backup")
        if not os.path.isdir(dest):
            warn.append(f"백업 폴더에 갈 수 없어요: {dest}{cloud_hint(dest)}")
        elif not last:
            warn.append("아직 백업이 없어요 → 다음 정리 때 자동으로 해요(바로 하려면 `backup now`)")
        else:
            age = dt.datetime.now() - dt.datetime.fromisoformat(last)
            if age > dt.timedelta(days=float(b["every_days"]) + 1):
                warn.append(f"마지막 백업이 {age.days}일 전이에요({last[:10]}) → 매시간 작업이 도는지 확인, 바로 하려면 `backup now`")
            else:
                ok.append(f"백업: 마지막 {last[:16].replace('T', ' ')} · {b['every_days']:g}일마다 → "
                          f"{os.path.basename(dest.rstrip('/'))}")
        if st.get("last_backup_error"):
            warn.append(f"백업 실패 기록: {st['last_backup_error']}")
    dc = lib.cfg.get("discord") or {}
    if dc.get("channels"):
        token = discord_token()
        if not token:
            warn.append("Discord 봇 토큰이 키체인에 없어요")
        else:
            try:
                me = discord_api(token, "GET", "/users/@me")
                for ch in dc["channels"]:
                    discord_api(token, "GET", f"/channels/{ch['id']}")
                ok.append(f"Discord 봇 '{me.get('username')}' → " + ", ".join("#" + c.get("name", "") for c in dc["channels"]))
            except DiscordError as e:
                warn.append(f"Discord: {e}")
    ai = lib.cfg.get("ai") or {}
    if ai.get("provider") == "gemini":
        if gemini_key():
            ok.append(f"Gemini 자동 분류: 모델 {ai.get('model', '?')} · 마지막 {(ai.get('last_run') or '-')[:16].replace('T', ' ')}")
        else:
            warn.append("Gemini API 키가 키체인에 없어요 → `ai setup`")
        if ai.get("last_error"):
            warn.append(f"최근 자동 분류 오류: {ai['last_error']}")
        if claude_turn(lib):
            ok.append(f"오늘 Gemini 무료 한도를 다 써서 {ai['quota_until'][5:16].replace('T', ' ')}까지 Claude가 이어서 정리 "
                      "(Claude 앱이 켜져 있을 때 매시간)")
        elif (ai.get("quota_until") or "") > now_iso():
            warn.append(f"오늘 Gemini 무료 한도를 다 썼어요 → {ai['quota_until'][5:16].replace('T', ' ')} 이후 자동으로 이어서 정리")
        elif lower_models_on(lib) and daily_resting(lib):
            ok.append(f"오늘 한도를 다 쓴 모델 {len(daily_resting(lib))}개 → 지금은 {ai.get('model', '?')}(으)로 정리, "
                      "한도가 풀리면 다시 좋은 모델로")
        if claude_first(lib):
            seen = (lib.cfg.get("state") or {}).get("claude_seen") or ""
            ok.append("자동 정리 담당: Claude 먼저(매시간 예약 작업) · 한 시간 넘게 못 하면 Gemini가 대신"
                      + (f" · 마지막 Claude 정리 {seen[5:16].replace('T', ' ')}" if seen else ""))
        elif gemini_auto_on(lib):
            ok.append(f"자동 정리 담당: Gemini ({ai.get('schedule_minutes', 60)}분마다, Claude 앱 없이도 돎)"
                      + (" · 한도가 끝나면 Claude가 이어서" if claude_backup_on(lib)
                         else " · 모델 한도가 끝나면 다음 모델로" if lower_models_on(lib) else ""))
    streak = (lib.cfg.get("state") or {}).get("auto_fail_streak")
    if streak:
        st = lib.cfg["state"]
        warn.append(f"자동 정리가 {streak}번 연속 실패 중(처음 {str(st.get('auto_fail_since', ''))[:16].replace('T', ' ')}): "
                    f"{st.get('auto_fail_last', '')[:150]}")
    if os.path.exists(lib.guide_path()):
        ok.append(f"분류지침: {lib.guide_path()}")
    else:
        warn.append("분류지침 파일이 없어요 → `init` 으로 다시 만들 수 있어요")
    for x in ok:
        print("✓ " + x)
    for x in warn:
        print("! " + x)
    print(f"\n점검 결과: 살펴볼 것 {len(warn)}건" if warn else "\n점검 결과: 모두 정상")


def cmd_subrename(lib, args):
    """Rename / merge a sub-category across all references of one category."""
    if not lib.cat(args.category):
        die(f"알 수 없는 분류: {args.category}")
    new = nfc(args.new).strip()
    with lib.locked():
        n = 0
        for it in lib.catalog["items"].values():
            if it["category"] == args.category and it.get("subcategory") == nfc(args.old).strip():
                it["subcategory"] = new
                n += 1
        lib.save()
        if n:
            build_all(lib, quiet=True)
    print(f"세부분류 '{args.old}' → '{new}': {n}개" + (" (보드 다시 만듦)" if n else ""))


def guess_date(it):
    """'올린 날짜' for references from before the date field existed."""
    mid = (it.get("discord_msg") or [None, None])[1]
    if not mid:
        m = re.search(r"discord\.com/channels/[^/]+/\d+/(\d+)", it.get("source_ref", ""))
        mid = m.group(1) if m else None
    if mid:  # Discord snowflake -> posting time
        ms = (int(mid) >> 22) + 1420070400000
        return dt.datetime.fromtimestamp(ms / 1000).date().isoformat()
    if it.get("source") == "pureref":  # imported from an older board: use the date the image was saved
        stem = os.path.splitext(it.get("original_name", ""))[0]
        m = re.search(r"(20\d\d)[-._]?([01]\d)[-._]?([0-3]\d)", stem)
        if m:
            try:
                return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
            except ValueError:
                pass
        if re.fullmatch(r"\d{10}|\d{13}", stem):  # unix timestamp file names
            secs = int(stem) / (1000 if len(stem) == 13 else 1)
            if 1e9 < secs < 2.3e9:
                return dt.datetime.fromtimestamp(secs).date().isoformat()
    return (it.get("added") or it.get("found") or now_iso())[:10]


def cmd_reindex(lib, args):
    """Backfill OCR text, duplicate-check signatures and dates for references added before those features."""
    n_ocr = n_sig = n_date = 0
    with lib.locked():
        for it in lib.catalog["items"].values():
            if "date" not in it:
                it["date"] = guess_date(it)
                n_date += 1
            src = lib.p(it["file"])
            if it["kind"] != "image" or not os.path.exists(src):
                continue
            if lib.cfg.get("ocr", True) and ("ocr" not in it or args.force):
                with decodable(src) as (dec, _info):
                    it["ocr"] = ocr_text(dec)[:2000]
                n_ocr += 1
            if args.colors:  # recompute palette / tone after colour-analysis improvements
                with decodable(src) as (dec, _info):
                    it.update(analyze_colors(dec))
            if not os.path.exists(sig_path(lib, it["id"])) and item_sig(lib, it):
                n_sig += 1
        lib.save()
    print(f"글자 인식(OCR) {n_ocr}개 · 중복 검사 서명 {n_sig}개 · 날짜 {n_date}개 채움"
          + (" · 색 분석 다시 계산" if args.colors else ""))
    if n_date or args.colors:
        build_all(lib, quiet=True)


# ----------------------------------------------------------------------------- without Claude: Gemini API
# `autolabel` asks the Gemini API to label pending items the way the skill would (분류지침 + taxonomy + preview),
# `auto` = ingest + autolabel (run every hour by a launchd agent, see `schedule`), `setup` = the guided installer.
GEMINI_API = os.environ.get("REFSORT_GEMINI_API", "https://generativelanguage.googleapis.com/v1beta")
GEMINI_KEYCHAIN = "refsort-gemini-api"
GEMINI_KEY_PAGE = "https://aistudio.google.com/apikey"
APP_DIR = os.path.expanduser(os.environ.get("REFSORT_APP_DIR") or "~/Library/Application Support/ref-sorter")
AGENT_LABEL = "com.ref-sorter.auto"
LAUNCH_AGENTS = os.path.expanduser(os.environ.get("REFSORT_LAUNCHAGENTS_DIR") or "~/Library/LaunchAgents")
AI_PRIVACY = ("  · 정리할 때마다 레퍼런스 미리보기(최대 1024px)·이미지 속 글자·분류지침이 구글 Gemini로 전송돼요.\n"
              "  · 무료로 쓰면 구글이 보낸 내용을 서비스 개선에 쓸 수 있어요(구글 약관). 민감한 이미지는 넣지 마세요.")
AI_RULES = """너는 디자인·아이디어 레퍼런스를 분류하는 담당자다. 사용자가 모은 레퍼런스 하나를 보고 아래 [분류지침]을 그대로 따라
라벨을 붙인다. 답은 지정된 JSON 하나로만 한다.
- category: [분류 목록]의 id 중 하나.
- subcategory: 그 분류의 '쓰는 중' 목록에서 먼저 고르고, 없으면 '권장' 목록에서, 그래도 맞는 게 없을 때만 새로 2~8자 명사구로.
- title(20자 안팎), tags(3~6개), mood(1~3개, 맞는 게 없으면 빈 배열), note(한 줄)는 한국어로 쓴다.
- 이미지 속 글(시·글)을 길게 옮겨 적지 않는다. 직접 인용은 10자 이내.
- confidence: 이 분류가 맞다는 확신(0~1).
"""


class AIError(Exception):
    def __init__(self, msg, kind="error", retry_after=None):
        super().__init__(msg)
        self.kind, self.retry_after = kind, retry_after  # kind: key | quota | model | retry | blocked | error


def gemini_key():
    if os.environ.get("REFSORT_GEMINI_KEY"):  # tests only
        return os.environ["REFSORT_GEMINI_KEY"]
    r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", GEMINI_KEYCHAIN, "-w"],
                       capture_output=True, text=True)
    key = r.stdout.strip()
    return key if r.returncode == 0 and key else None


def store_gemini_key(key):
    r = subprocess.run(["/usr/bin/security", "add-generic-password", "-U", "-a", os.environ.get("USER") or "refsort",
                        "-s", GEMINI_KEYCHAIN, "-w", key], capture_output=True, text=True)
    if r.returncode != 0:
        raise AIError("키체인에 저장하지 못했어요: " + (r.stderr.strip() or f"코드 {r.returncode}"))


def gemini_call(key, method, path, body=None, timeout=120):
    req = urllib.request.Request(GEMINI_API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        try:
            return json.loads(raw or b"{}")
        except ValueError:
            raise AIError("Gemini 응답을 읽지 못했어요", "retry")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            err = json.loads(raw).get("error") or {}
        except ValueError:
            err = {}
        msg = str(err.get("message") or raw[:300] or e)
        if e.code in (401, 403) or (e.code == 400 and "api key" in msg.lower()):
            raise AIError("Gemini API 키가 올바르지 않거나 권한이 없어요 → `ai setup` 으로 다시 넣어 주세요", "key")
        if e.code == 404:
            raise AIError(f"Gemini 모델을 찾지 못했어요: {msg[:200]}", "model")
        if e.code == 429 and re.search(r"limit:\s*0\b", msg):
            raise AIError(f"이 모델은 무료로 쓸 수 없어요: {msg[:150]}", "model")
        if e.code == 429:  # per-minute limit (wait a bit) or the daily free quota (wait for tomorrow)
            delay, daily = 30.0, "per day" in msg.lower() or "perday" in msg.lower()
            for d in err.get("details") or []:
                m = re.match(r"(\d+(?:\.\d+)?)s$", str(d.get("retryDelay", "")))
                if m:
                    delay = float(m.group(1))
                daily = daily or any("perday" in str(v.get("quotaId", "")).lower() for v in d.get("violations") or [])
            raise AIError(f"Gemini 사용 한도에 걸렸어요: {msg[:200]}", "daily" if daily else "quota", delay)
        raise AIError(f"Gemini 오류 {e.code}: {msg[:300]}", "retry" if e.code >= 500 else "error")
    except (urllib.error.URLError, OSError) as e:
        raise AIError(f"Gemini에 연결하지 못했어요: {e}", "retry")


MODEL_SKIP_WORDS = ("image", "tts", "audio", "live", "embedding", "thinking", "8b", "exp", "learnlm", "nano", "omni",
                    "transcribe", "robotics", "computer-use", "customtools")


def list_gemini_models(key):
    names, token = [], None
    for _ in range(5):
        res = gemini_call(key, "GET", "/models?pageSize=1000" + (f"&pageToken={urllib.parse.quote(token)}" if token else ""))
        names += [m["name"].split("/", 1)[-1] for m in res.get("models") or []
                  if "generateContent" in (m.get("supportedGenerationMethods") or [])]
        token = res.get("nextPageToken")
        if not token:
            break
    return names


def model_candidates(names):
    """Flash models, best first: the latest-Flash alias, the newest stable Flash, previews — then the Lite ones."""
    def ver(n):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        return float(m.group(1)) if m else 0.0

    def order(group):
        return ([n for n in group if n.endswith("-latest")]
                + sorted((n for n in group if not n.endswith("-latest") and "preview" not in n), key=ver, reverse=True)
                + sorted((n for n in group if "preview" in n), key=ver, reverse=True))
    flash = [n for n in names if "flash" in n and not any(w in n for w in MODEL_SKIP_WORDS)]
    return order([n for n in flash if "lite" not in n]) + order([n for n in flash if "lite" in n])


def skip_until(e):
    hours = 24 * 30 if e.kind == "model" else 6  # gone for this account vs. busy for now
    return (dt.datetime.now() + dt.timedelta(hours=hours)).replace(microsecond=0).isoformat()


def mark_model_bad(lib, model, e):
    skip = dict((lib.cfg.get("ai") or {}).get("model_skip") or {})
    skip[model] = skip_until(e)
    ai_save(lib, model_skip=skip)


def lower_models_on(lib):
    """Each Gemini model has its own daily free quota: when one is used up, carry on with the next model down
    (Flash → older Flash → Flash-Lite) instead of waiting for the reset. Off with `ai.lower_models: false`, and while
    the Claude hand-off is on (then Claude, not a weaker model, takes the rest)."""
    return ((lib.cfg.get("ai") or {}).get("lower_models", True) is not False and not claude_backup_on(lib)
            and not claude_first(lib))  # Claude comes back within hours: no weaker model meanwhile


def daily_resting(lib):
    """Models whose daily free quota is used up today: {model: reset time} (only those not reset yet)."""
    now = now_iso()
    return {m: t for m, t in ((lib.cfg.get("ai") or {}).get("model_daily") or {}).items() if t > now}


def rest_until_reset(lib, model):
    ai_save(lib, model_daily=dict(daily_resting(lib), **{model: next_quota_reset()}))


def choose_model(lib, key, exclude=()):
    """The best Flash model that answers right now (one tiny request each, best first). Models that failed lately
    are skipped for a while: gone for this account (404, no free quota) 30 days, overloaded or silent 6 hours,
    daily free quota used up (only when `lower_models_on`) until the reset."""
    now, lower = now_iso(), lower_models_on(lib)
    skip = {m: t for m, t in ((lib.cfg.get("ai") or {}).get("model_skip") or {}).items() if t > now}
    daily = daily_resting(lib) if lower else {}
    reset, back_soon = next_quota_reset(), False  # back_soon: a busy model may answer again before the reset
    for m in model_candidates(list_gemini_models(key)):
        if m in exclude or m in daily:
            continue
        if m in skip:
            back_soon = back_soon or skip[m] < reset
            continue
        try:
            gemini_call(key, "POST", f"/models/{m}:generateContent",
                        {"contents": [{"role": "user", "parts": [{"text": "한 단어로 답해: 확인"}]}]}, timeout=25)
        except AIError as e:
            if e.kind == "daily" and lower:
                daily[m] = reset
                continue
            if e.kind in ("key", "daily"):
                raise
            skip[m] = skip_until(e)
            back_soon = back_soon or skip[m] < reset
            continue
        ai_save(lib, model=m, model_checked=now_iso(), model_skip=skip, model_daily=daily or None)
        return m
    ai_save(lib, model_skip=skip, model_daily=daily or None)
    if daily and not back_soon:  # every model left has used up its daily quota: wait for the reset
        raise AIError("오늘 Gemini 무료 한도를 모든 모델에서 다 썼어요", "daily")
    if daily:  # the rest are only busy: try again next run instead of waiting for the reset
        raise AIError(f"오늘 한도를 다 쓴 모델 {len(daily)}개 말고는 지금 응답하는 Gemini 모델이 없어요 — 다음 정리 때 다시 시도해요", "retry")
    raise AIError("지금 응답하는 Gemini 모델이 없어요(구글 쪽 사용량이 많아요) — 다음 정리 때 다시 시도해요", "retry")


def ai_taxonomy_text(lib):
    counts = {}
    for it in lib.catalog["items"].values():
        if it.get("subcategory"):
            c = counts.setdefault(it["category"], {})
            c[it["subcategory"]] = c.get(it["subcategory"], 0) + 1
    lines = []
    for c in lib.cats():
        ex = counts.get(c["id"], {})
        rec = [s for s in cat_subs(c) if s not in ex]
        line = f"- {c['id']}: {c['label']} — {c.get('desc', '')}"
        if c.get("not"):
            line += f" / 아님: {c['not']}"
        if ex:
            line += " / 쓰는 중: " + ", ".join(k for k, _ in sorted(ex.items(), key=lambda kv: -kv[1]))
        if rec:
            line += " / 권장: " + ", ".join(rec)
        lines.append(line)
    return "\n".join(lines)


def ai_system_prompt(lib):
    guide = lib.guide_path()
    text = open(guide, encoding="utf-8").read() if os.path.exists(guide) else ""
    return AI_RULES + "\n[분류 목록]\n" + ai_taxonomy_text(lib) + ("\n\n[분류지침]\n" + text if text else "")


def ai_item_parts(lib, it):
    kind = {"image": "이미지", "video": "영상(첨부한 그림은 대표 장면)", "link": "링크", "text": "메모"}.get(it["kind"], it["kind"])
    lines = ["[레퍼런스]", f"종류: {kind}", f"파일 이름: {it.get('original_name', '')}", f"들어온 곳: {it.get('source', '')}"]
    if it.get("hint"):
        lines.append(f"힌트(사용자가 함께 쓴 글이나 폴더 이름): {it['hint']}")
    cat = lib.cat(it.get("adopt_category")) if it.get("adopt_category") else None
    if cat:
        lines.append(f"사용자가 '{cat['label']}' 폴더에 직접 넣었다 → category 는 반드시 {cat['id']}")
    if it["kind"] in ("image", "video"):
        if it["kind"] == "video":
            lines.append(f"길이: {fmt_duration(it.get('duration')) or '알 수 없음'}")
        lines.append(f"크기: {it.get('w')}x{it.get('h')} · 색: {', '.join(it.get('tone_tags', []))} {it.get('hue_name', '')}".rstrip())
        if it.get("ocr"):
            lines.append("이미지 속 글자(OCR): " + re.sub(r"\s+", " ", it["ocr"])[:600])
    elif it["kind"] == "link":
        lines.append(f"주소: {it.get('url', '')}" + (f" · 제목: {it['link_title']}" if it.get("link_title") else ""))
    else:
        lines.append("내용: " + it.get("text", "")[:1500])
    parts = [{"text": "\n".join(lines)}]
    preview = lib.p(it["preview"]) if it["kind"] in ("image", "video") and it.get("preview") else ""
    if preview and os.path.exists(preview):
        mime = "image/png" if preview.lower().endswith(".png") else "image/jpeg"
        with open(preview, "rb") as f:
            parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(f.read()).decode()}})
    return parts


def ai_schema(lib):
    s = {"type": "STRING"}
    keys = ["category", "subcategory", "title", "tags", "mood", "note", "confidence"]
    return {"type": "OBJECT", "required": keys, "propertyOrdering": keys, "properties": {
        "category": {"type": "STRING", "enum": [c["id"] for c in lib.cats()]}, "subcategory": s, "title": s,
        "tags": {"type": "ARRAY", "items": s}, "mood": {"type": "ARRAY", "items": s}, "note": s,
        "confidence": {"type": "NUMBER"}}}


def ai_label_item(lib, key, model, system, it):
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": ai_item_parts(lib, it)}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": ai_schema(lib),
                                 "temperature": 0.2}}
    res = gemini_call(key, "POST", f"/models/{model}:generateContent", body, timeout=60)
    cands = res.get("candidates") or []
    text = "".join(p.get("text", "") for p in ((cands[0].get("content") or {}).get("parts") or [] if cands else [])
                   if not p.get("thought"))
    if not text.strip():
        why = (cands[0].get("finishReason") if cands else None) or (res.get("promptFeedback") or {}).get("blockReason")
        raise AIError(f"Gemini가 답하지 않았어요({why or '빈 응답'})", "blocked")
    try:
        lab = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        try:
            lab = json.loads(m.group(0)) if m else None
        except ValueError:
            lab = None
    if not isinstance(lab, dict):
        raise AIError("Gemini 답을 읽지 못했어요", "blocked")
    tags = normalize_list(lab.get("tags"))
    try:
        conf = float(lab.get("confidence", 1))
    except (TypeError, ValueError):
        conf = 1.0
    if conf < 0.6 and "확인필요" not in tags:
        tags.append("확인필요")
    return {"id": it["id"], "category": lab.get("category"), "subcategory": nfc(str(lab.get("subcategory") or "")).strip(),
            "title": nfc(str(lab.get("title") or "")).strip()[:40], "tags": tags,
            "mood": normalize_list(lab.get("mood"))[:3], "note": nfc(str(lab.get("note") or "")).strip()[:200], "project": "",
            "by": f"gemini:{model}"}


def ai_fallback_label(it, why):
    """When Gemini will not label an item (blocked, unreadable answer): file it under 기타 to look at later."""
    return {"id": it["id"], "category": "etc" if it["kind"] in ("image", "video") else "idea", "subcategory": "",
            "title": os.path.splitext(it.get("original_name", ""))[0][:30] or "레퍼런스", "tags": ["확인필요"],
            "mood": [], "note": f"AI가 분류하지 못함({why})"[:200], "project": "", "by": "gemini"}


def ai_save(lib, **fields):
    with lib.locked():
        cur = load_json(lib.cfg_path)  # re-read: another run may have changed the config meanwhile
        cur.setdefault("ai", {}).update(fields)
        for k in [k for k, v in cur["ai"].items() if v is None]:
            del cur["ai"][k]
        save_json(lib.cfg_path, cur)
        lib.cfg = cur


def next_quota_reset():
    """Gemini's daily free quota resets at midnight Pacific time: that moment (+5 min) in local time."""
    try:
        from zoneinfo import ZoneInfo
        now = dt.datetime.now(ZoneInfo("America/Los_Angeles"))
        reset = (now + dt.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
        return reset.astimezone().replace(tzinfo=None).isoformat(timespec="seconds")
    except Exception:
        return (dt.datetime.now() + dt.timedelta(hours=6)).replace(microsecond=0).isoformat()


def quota_note(lib, until, left, done=0):
    """What happens to the waiting items once Gemini's daily free quota is used up."""
    at = until[5:16].replace("T", " ")
    head = (f"오늘 Gemini 무료 한도를 {'쓸 수 있는 모든 모델에서 ' if lower_models_on(lib) else ''}다 썼어요. "
            + (f"{done}개까지 정리하고, 나머지 " if done else "대기 "))
    if claude_first(lib):
        return head + f"{left}개는 Claude가 정리하거나, {at} 이후에 Gemini가 대신 정리해요"
    if claude_backup_on(lib):
        return head + f"{left}개는 Claude가 이어서 정리해요(Claude 앱이 켜져 있으면 매시간). 앱이 꺼져 있으면 {at} 이후에 Gemini가 이어서 정리해요"
    return head + f"{left}개는 {at} 이후에 이어서 정리해요"


def run_autolabel(lib, limit=40, older_than=None):
    """Label up to `limit` pending items with Gemini and file them (apply).
    Returns (filed, notes, stop, alerts); alerts = [(kind, message)] worth a notification."""
    ai = lib.cfg.get("ai") or {}
    key = gemini_key()
    if not key:
        return 0, ["Gemini API 키가 없어요 → `ai setup`"], True, [("key", "Gemini API 키가 없어요. 설치를 다시 실행해 주세요.")]
    pend = sorted((i for i in lib.pending["items"].values() if not older_than or (i.get("found") or "") < older_than),
                  key=lambda i: i.get("found", ""))[:limit]
    if not pend:
        return 0, [], False, []
    until = ai.get("quota_until")
    if until and until > now_iso():  # daily quota used up: wait for the reset instead of knocking every hour
        return 0, [quota_note(lib, until, len(lib.pending["items"]))], True, []
    notes, labels, stop, alerts, daily = [], [], False, [], False
    try:
        model = ai.get("model")
        day_ago = (dt.datetime.now() - dt.timedelta(days=1)).replace(microsecond=0).isoformat()
        rested = ai.get("model_daily") or {}  # a model we stepped down from: its quota reset → go back up
        back_up = lower_models_on(lib) and (model in daily_resting(lib) or any(t <= now_iso() for t in rested.values()))
        if not model or back_up or (ai.get("model_checked") or "") < day_ago:  # once a day: a better model may answer again
            try:
                model = choose_model(lib, key)
            except AIError as e:
                if not model or e.kind in ("key", "daily") or model in daily_resting(lib):  # don't knock on a used-up one
                    raise
    except AIError as e:
        if e.kind == "daily":
            until = next_quota_reset()
            ai_save(lib, quota_until=until)
            msg = quota_note(lib, until, len(lib.pending["items"]))
            return 0, [msg], True, [("daily", msg)]
        ai_save(lib, last_error=f"{now_iso()} {e}")
        return 0, [str(e)], True, ([("key", str(e))] if e.kind == "key" else [])
    system, delay = ai_system_prompt(lib), float(ai.get("delay", 6))
    for n, it in enumerate(pend):
        if n:
            time.sleep(delay)  # free tier: about 10 requests a minute
        switched = lowered = 0
        for attempt in range(8):
            try:
                labels.append(ai_label_item(lib, key, model, system, it))
                break
            except AIError as e:
                if e.kind == "daily" and lower_models_on(lib) and lowered < 4:  # this model's quota only: step down
                    rest_until_reset(lib, model)
                    try:
                        new = choose_model(lib, key, exclude={model})
                        notes.append(f"{model} 오늘 무료 한도가 끝나 {new}(으)로 이어서 정리해요")
                        model, lowered = new, lowered + 1
                        continue
                    except AIError as e2:
                        e, switched = e2, 2  # nothing else answers right now: don't mark this model busy and ask again
                if e.kind in ("model", "retry") and switched < 2:  # gone, overloaded or silent: the next model
                    mark_model_bad(lib, model, e)
                    try:
                        model = choose_model(lib, key, exclude={model})
                        switched += 1
                        continue
                    except AIError as e2:
                        e = e2
                if e.kind == "quota" and attempt < 3:
                    delay = max(delay * 1.5, 10)  # per-minute limit: slow down for the rest of this run
                    time.sleep(min(e.retry_after or 15 * (attempt + 1), 90))
                    continue
                if e.kind == "blocked":
                    labels.append(ai_fallback_label(it, str(e)))
                    notes.append(f"{it.get('original_name')}: {e} → 기타·확인필요로 넣었어요")
                    break
                stop = True
                if e.kind == "daily":  # no retries: nothing changes until the reset
                    daily, until = True, next_quota_reset()
                    msg = quota_note(lib, until, len(lib.pending["items"]) - len(labels), len(labels))
                    ai_save(lib, quota_until=until)
                    notes.append(msg)
                    alerts.append(("daily", msg))
                else:
                    notes.append(str(e))
                    if e.kind == "key":
                        alerts.append(("key", str(e)))
                break
        if stop:
            break
    filed = 0
    if labels:  # whatever was labelled before a stop is filed and drawn on the boards right away
        fd, path = tempfile.mkstemp(prefix="autolabel-", suffix=".json", dir=lib.meta)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(labels, f, ensure_ascii=False)
        try:
            filed = cmd_apply(lib, argparse.Namespace(labels=path, no_build=False, auto=True)) or 0
        finally:
            os.remove(path)
    done = dict(model=model, last_run=now_iso(), last_error=(f"{now_iso()} {notes[-1]}" if stop and not daily else None))
    if not daily:
        done["quota_until"] = None
    ai_save(lib, **done)
    return filed, notes, stop, alerts


def notify(title, message):
    """macOS notification (best effort)."""
    if os.environ.get("REFSORT_NOTIFY_LOG"):  # tests: write it down instead of showing it
        with open(os.environ["REFSORT_NOTIFY_LOG"], "a", encoding="utf-8") as f:
            f.write(f"{title} | {message}\n")
        return
    with contextlib.suppress(Exception):
        subprocess.run(["/usr/bin/osascript", "-e", "on run argv", "-e",
                        "display notification (item 2 of argv) with title (item 1 of argv)", "-e", "end run",
                        title, message], capture_output=True, timeout=15)


def alert_once(lib, kind, message):
    """A problem notification at most once a day per kind (the hourly run would otherwise repeat it)."""
    sent = dict((lib.cfg.get("ai") or {}).get("alerted") or {})
    today = dt.date.today().isoformat()
    if sent.get(kind) == today:
        return
    notify("레퍼런스 정리 — 확인 필요", message[:180])
    sent[kind] = today
    ai_save(lib, alerted=sent)


def cmd_autolabel(lib, args):
    filed, notes, _stop, _alerts = run_autolabel(lib, args.limit)
    for n in notes:
        print("  ! " + n)
    if not filed and not notes:
        print("분류 대기 없음")


def cmd_auto(lib, args):
    """ingest + autolabel in one go — what the hourly launchd agent runs (no Claude needed)."""
    if args.log:
        log = os.path.join(lib.meta, "auto.log")
        if os.path.exists(log) and os.path.getsize(log) > 1_000_000:
            os.replace(log, log + ".1")
        sys.stdout = sys.stderr = open(log, "a", encoding="utf-8", buffering=1)
    start = now_iso()
    print(f"\n=== {start.replace('T', ' ')} 자동 정리")
    problem = None
    try:
        cmd_ingest(lib, argparse.Namespace(json=False, auto=True))
        total, notes, alerts = 0, [], []
        cutoff, backup = None, claude_first(lib)
        if backup and lib.pending["items"]:
            cutoff, why = gemini_cutoff(lib)
            left = [i for i in lib.pending["items"].values() if cutoff and (i.get("found") or "") < cutoff]
            if why:
                print("  · " + why)
            elif left:
                print(f"  · Claude가 {len(left)}개를 {CLAUDE_GRACE_MIN}분 넘게 정리하지 못해서(Claude 한도·앱 꺼짐) Gemini가 대신 정리해요")
            else:
                print(f"  · 대기 {len(lib.pending['items'])}개는 Claude 차례예요(한 시간 넘게 남으면 Gemini가 대신)")
        for _ in range(5 if not backup or cutoff else 0):  # 40 at a time, at most 200 per run
            if not lib.pending["items"]:
                break
            filed, more, stop, more_alerts = run_autolabel(lib, args.limit, older_than=cutoff)
            total += filed
            notes += more
            alerts += more_alerts
            if stop or not filed:
                break
        for n in notes:
            print("  ! " + n)
        print(f"자동 정리 끝: {total}개 정리 · 대기 {len(lib.pending['items'])}개")
        if args.notify and total:
            notify("레퍼런스 정리", f"Claude가 정리하지 못한 레퍼런스 {total}개를 Gemini가 대신 정리했어요." if backup
                   else f"새 레퍼런스 {total}개를 보드에 정리했어요.")
        if args.notify:
            for kind, message in alerts:
                alert_once(lib, kind, message)
    except Exception as e:  # keep the trace in the log, and count it below
        traceback.print_exc()
        problem = f"오류로 멈췄어요({type(e).__name__}: {e})"
    if problem is None:  # errors this run left behind (the daily free quota is not one: that is expected)
        ai_err = (lib.cfg.get("ai") or {}).get("last_error") or ""
        bk_err = (lib.cfg.get("state") or {}).get("last_backup_error") or ""
        if ai_err[:19] >= start[:19]:
            problem = "Gemini: " + ai_err[20:]
        elif bk_err[:19] >= start[:19]:
            problem = "백업: " + bk_err[20:]
    try:
        run_health(lib, problem, args.notify)
    except Exception:
        traceback.print_exc()
    if problem and problem.startswith("오류로"):
        sys.exit(1)


FAIL_ALERT_AFTER = 3  # hourly runs in a row that went wrong before a notification (then at most once a day)


def state_save(lib, **fields):
    """Like ai_save, for the run state (re-read under the lock: another run may have changed the config)."""
    with lib.locked():
        cur = load_json(lib.cfg_path)
        cur.setdefault("state", {}).update(fields)
        for k in [k for k, v in cur["state"].items() if v is None]:
            del cur["state"][k]
        save_json(lib.cfg_path, cur)
        lib.cfg = cur


def run_health(lib, problem, notify_on):
    """Count hourly runs in a row that went wrong (a crash, a Gemini error, a failed backup) and say so after a few:
    otherwise a broken run only shows in the log and nobody notices for days."""
    st = lib.cfg.get("state") or {}
    if not problem:
        if st.get("auto_fail_streak"):
            print(f"  · 연속 실패 {st['auto_fail_streak']}번 끝 — 다시 정상이에요")
            state_save(lib, auto_fail_streak=None, auto_fail_since=None, auto_fail_last=None)
        return
    n = int(st.get("auto_fail_streak") or 0) + 1
    state_save(lib, auto_fail_streak=n, auto_fail_since=st.get("auto_fail_since") or now_iso(), auto_fail_last=problem[:300])
    print(f"  ! 자동 정리 {n}번 연속 문제: {problem[:200]}")
    if notify_on and n >= FAIL_ALERT_AFTER:
        alert_once(lib, "streak", f"자동 정리가 {n}번 연속 제대로 되지 않았어요: {problem[:70]} — check 로 확인해 주세요")


def ask(prompt, default=""):
    try:
        ans = input(f"{prompt}" + (f" [{default}]" if default else "") + ": ").strip()
    except EOFError:
        return default
    return ans or default


def ask_yes(prompt, default=True):
    ans = ask(prompt + (" (Enter = 예 / n = 아니요)" if default else " (y = 예 / Enter = 아니요)"))
    return default if not ans else ans.lower().startswith(("y", "ㅛ", "예", "네", "응"))


def ai_setup(lib, open_browser=True, assume_yes=False, header="[Gemini 연결]"):
    """Ask for a Gemini API key (hidden input), check it, keep it in the keychain, pick a model."""
    print(f"\n{header}\n" + AI_PRIVACY)
    key = gemini_key()
    if key and not (assume_yes or ask_yes("이미 저장된 Gemini API 키가 있어요. 그대로 쓸까요?", True)):
        key = None
    if key:
        list_gemini_models(key)  # still valid?
    else:
        print("\n1) 브라우저에서 구글 계정으로 로그인한 뒤 'API 키 만들기(Create API key)'를 누르세요.\n"
              "2) 만들어진 키를 복사(Copy)해서 여기에 붙여 넣으세요.")
        if open_browser:
            subprocess.run(["/usr/bin/open", GEMINI_KEY_PAGE], capture_output=True)
        for _ in range(3):
            try:
                key = getpass.getpass("API 키 붙여 넣고 Enter(화면에는 안 보여요): ").strip()
            except EOFError:
                key = ""
            if not (key and key.isascii() and re.fullmatch(r"\S{20,}", key)):  # AIza…·AQ.… — the API decides
                print("  키 모양이 아니에요. 복사한 키 전체를 다시 붙여 넣어 주세요.")
                key = None
                continue
            try:
                list_gemini_models(key)
                break
            except AIError as e:
                print("  " + str(e))
                key = None
        if not key:
            die("Gemini 연결을 끝내지 못했어요. 나중에 `refsort.py ai setup` 으로 다시 할 수 있어요.")
        store_gemini_key(key)
    ai_save(lib, provider="gemini")
    print("  모델 고르는 중… (1~2분 걸릴 수 있어요)")
    try:
        model = choose_model(lib, key)
        print(f"  ✓ Gemini 연결됨 · 모델 {model} · 키는 맥 키체인({GEMINI_KEYCHAIN})에 저장")
    except AIError as e:
        if e.kind == "key":
            die(str(e))
        model = None
        print(f"  ✓ 키 저장됨 · {e}")
    return model


def cmd_ai(lib, args):
    ai = lib.cfg.get("ai") or {}
    if args.action == "setup":
        try:
            ai_setup(lib, open_browser=not args.no_open)
        except AIError as e:
            die(str(e))
    elif args.action == "test":
        key = gemini_key() or die("Gemini API 키가 없어요 → `ai setup`")
        try:
            model = ai.get("model") or choose_model(lib, key)
            try:
                res = gemini_call(key, "POST", f"/models/{model}:generateContent",
                                  {"contents": [{"role": "user", "parts": [{"text": "한 단어로 답해: 확인"}]}]}, timeout=30)
            except AIError as e:
                if e.kind not in ("model", "retry"):
                    raise
                print(f"  {model}: {e} → 다른 모델을 찾아요")
                mark_model_bad(lib, model, e)
                model = choose_model(lib, key, exclude={model})
                res = {"candidates": [1]}
        except AIError as e:
            die(str(e))
        print(f"✓ Gemini 응답 정상 · 모델 {model}" + (" (빈 응답)" if not res.get("candidates") else ""))
    elif args.action == "compare":
        ai_compare(lib, args.limit)
    elif args.action == "first":
        if not ai:
            die("Gemini 자동 분류가 꺼져 있어요 → 먼저 `ai setup`")
        if args.value in ("claude", "gemini"):
            ai_save(lib, first="claude" if args.value == "claude" else None)
        if claude_first(lib):
            print("정리 순서: Claude 먼저 → Claude가 한 시간 넘게 못 한 것만 Gemini가 대신\n"
                  "  매시간 Claude 예약 작업을 켜 두어야 해요(`ingest` 에 `자동 정리 담당: Claude` 줄이 나와요).")
        else:
            print("정리 순서: Gemini 먼저" + (" (이 라이브러리의 Gemini 매시간 실행이 없어요 → `schedule install`)"
                                         if (lib.cfg.get("ai") or {}).get("first") == "claude" else ""))
    elif args.action == "lower":
        if not ai:
            die("Gemini 자동 분류가 꺼져 있어요 → 먼저 `ai setup`")
        if args.value in ("on", "off"):
            ai_save(lib, lower_models=None if args.value == "on" else False)  # on is the default
        print("모델 하나의 하루 한도가 끝나면 다음 모델(Flash-Lite 등)로 이어서 정리: "
              + ("켜짐" if lower_models_on(lib) else "꺼짐 — 한도가 풀릴 때까지 기다려요"))
        if claude_backup_on(lib):
            print("  (Claude 이어 받기가 켜져 있어 그쪽이 먼저예요 → `ai claude off` 면 이 설정을 따라요)")
    elif args.action == "claude":
        if not ai:
            die("Gemini 자동 분류가 꺼져 있어요 → 먼저 `ai setup`")
        if args.value in ("on", "off"):
            ai_save(lib, claude_backup=True if args.value == "on" else None)
        on = bool(lib.cfg["ai"].get("claude_backup"))
        print(f"Gemini 한도가 끝나면 Claude가 이어서 정리: {'켜짐' if on else '꺼짐'}")
        if on:
            print("  매시간 Claude 예약 작업(templates/hourly-task.md)을 켜 두어야 해요. 평소에는 그 작업이 분류하지 않고 끝나고,\n"
                  "  한도가 끝난 동안만 `ingest` 에 `자동 정리 담당: Claude` 줄이 나와 Claude가 분류해요.")
            if not gemini_auto_on(lib):
                print("  ! 이 라이브러리의 Gemini 매시간 실행이 없어요 → `schedule install`")
    elif args.action == "off":
        with lib.locked():
            lib.cfg.pop("ai", None)
            lib.save_cfg()
        print("Gemini 자동 분류를 껐어요. 키체인의 키도 지우려면:\n"
              f"  security delete-generic-password -s {GEMINI_KEYCHAIN}")
    else:
        if not ai:
            print("Gemini 자동 분류: 꺼짐 → `ai setup` (Claude가 분류할 때는 필요 없어요)")
            return
        print(f"Gemini 자동 분류: 모델 {ai.get('model', '?')} · 키 {'있음' if gemini_key() else '없음 → ai setup'}")
        print(f"마지막 실행: {(ai.get('last_run') or '-').replace('T', ' ')}")
        if claude_first(lib):
            print("정리 순서: Claude 먼저, Gemini는 Claude가 한 시간 넘게 못 한 것만 대신 (`ai first gemini` 로 되돌리기)")
        print("모델 하나의 하루 한도가 끝나면: " + (
            "기다림 — Claude가 먼저라 낮은 모델로 내려가지 않아요" if claude_first(lib) else
            "Claude가 이어서 정리 (`ai claude off` 로 끄기)" if claude_backup_on(lib) else
            "다음 모델(Flash-Lite 등)로 내려가 이어서 정리 (`ai lower off` 로 끄기)" if lower_models_on(lib) else
            "한도가 풀릴 때까지 기다림 (`ai lower on` 이면 다음 모델로 이어서)"))
        used = daily_resting(lib)
        if used:
            print("오늘 한도를 다 쓴 모델: " + ", ".join(f"{m}({t[5:16].replace('T', ' ')}에 풀림)" for m, t in sorted(used.items())))
        if (ai.get("quota_until") or "") > now_iso():
            print(f"하루 무료 한도 소진 → {ai['quota_until'][5:16].replace('T', ' ')}에 다시 정리"
                  + (" (그때까지 Claude가 이어서)" if claude_turn(lib) else ""))
        resting = {m: t for m, t in (ai.get("model_skip") or {}).items() if t > now_iso()}
        if resting:
            print("잠시 쉬는 모델(응답 없음·사용 불가): " + ", ".join(f"{m}({t[5:16].replace('T', ' ')}까지)" for m, t in sorted(resting.items())))
        if ai.get("last_error"):
            print(f"! 최근 오류: {ai['last_error']}")


def agent_plist():
    return os.path.join(LAUNCH_AGENTS, AGENT_LABEL + ".plist")


def agent_home():
    """The library the hourly Gemini agent works on (None: no agent)."""
    try:
        with open(agent_plist(), "rb") as f:
            argv = plistlib.load(f).get("ProgramArguments") or []
        return os.path.realpath(argv[argv.index("--home") + 1])
    except (OSError, ValueError, IndexError, plistlib.InvalidFileException):
        return None


def gemini_auto_on(lib):
    """True when Gemini does this library's hourly sorting (then the unattended Claude run need not)."""
    return (lib.cfg.get("ai") or {}).get("provider") == "gemini" and agent_home() == os.path.realpath(lib.home)


def claude_first(lib):
    """Claude-first library (`ai first claude`): the hourly Claude run sorts; the Gemini agent only takes items Claude
    left for over an hour (Claude's usage limit, the app closed) — see `gemini_cutoff`."""
    return gemini_auto_on(lib) and (lib.cfg.get("ai") or {}).get("first") == "claude"


CLAUDE_GRACE_MIN = 70  # Claude-first: an item waits this long (one hourly Claude run + slack) before Gemini takes it
CLAUDE_BUSY_MIN = 20   # ... and Gemini stays out while Claude touched the library this recently (it may be sorting)


def note_claude(lib):
    """Claude (the scheduled run or a chat) is working on this library now: Gemini leaves it alone for a while."""
    state_save(lib, claude_seen=now_iso())


def gemini_cutoff(lib):
    """Claude-first: (cutoff, why). Gemini labels only items found before `cutoff`; None = leave everything to Claude."""
    now = dt.datetime.now()
    seen = (lib.cfg.get("state") or {}).get("claude_seen") or ""
    with contextlib.suppress(ValueError):
        if seen and now - dt.datetime.fromisoformat(seen) < dt.timedelta(minutes=CLAUDE_BUSY_MIN):
            return None, f"Claude가 방금 정리했거나 정리 중이라({seen[11:16]}) Gemini는 쉬어요"
    return (now - dt.timedelta(minutes=CLAUDE_GRACE_MIN)).replace(microsecond=0).isoformat(), None


def claude_backup_on(lib):
    """Gemini sorts, and the hourly Claude run (scheduled task) takes over while Gemini's daily free quota is used up."""
    return (gemini_auto_on(lib) and bool((lib.cfg.get("ai") or {}).get("claude_backup"))
            and (lib.cfg.get("ai") or {}).get("first") != "claude")


def claude_turn(lib):
    """True while the hourly Claude run should sort the waiting items: Gemini rests until its quota resets."""
    return claude_backup_on(lib) and ((lib.cfg.get("ai") or {}).get("quota_until") or "") > now_iso()


def engine_version(path):
    try:
        m = re.search(r'^ENGINE_VERSION = "([\d.]+)"', open(path, encoding="utf-8").read(), re.M)
        return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)
    except OSError:
        return (0,)


def sync_app_copy(lib):
    """Claude runs the plugin's (or skill folder's) engine, the hourly Gemini agent runs APP_DIR's copy:
    when this one is newer, refresh the agent's copy so both work the same way on the shared library."""
    here = os.path.abspath(__file__)
    app_engine = os.path.join(APP_DIR, "scripts", "refsort.py")
    if (os.path.realpath(SKILL_DIR) == os.path.realpath(APP_DIR) or not os.path.exists(app_engine)
            or agent_home() != os.path.realpath(lib.home)):
        return
    mine, theirs = engine_version(here), engine_version(app_engine)
    if mine > theirs or (mine == theirs and file_md5(here) != file_md5(app_engine)):
        with contextlib.suppress(OSError):
            install_app(SKILL_DIR)


def ai_compare(lib, limit=8):
    """Ask Gemini to label references Claude already labelled (nothing is changed) and show both side by side."""
    key = gemini_key() or die("Gemini API 키가 없어요 → `ai setup`")
    ai = lib.cfg.get("ai") or {}
    pool = [it for it in lib.catalog["items"].values() if it["kind"] == "image" and it.get("preview")
            and os.path.exists(lib.p(it["preview"])) and not str(it.get("labeled_by") or "").startswith("gemini")]
    if not pool:
        die("비교할 레퍼런스가 없어요(Claude가 분류한 이미지가 필요해요).")
    sample = random.Random(len(pool)).sample(pool, min(limit, len(pool)))
    try:
        model = ai.get("model") or choose_model(lib, key)
    except AIError as e:
        die(str(e))
    system, delay = ai_system_prompt(lib), float(ai.get("delay", 6))
    print(f"Claude 분류 {len(sample)}개를 Gemini({model})에게 다시 맡겨 봐요. 라이브러리는 바뀌지 않아요.\n")
    same_cat = same_sub = n = 0
    for i, it in enumerate(sample):
        if i:
            time.sleep(delay)
        try:
            lab = ai_label_item(lib, key, model, system, it)
        except AIError as e:
            print(f"  ! {e}")
            if e.kind in ("key", "daily", "quota"):
                break
            continue
        n += 1
        cat_ok, sub_ok = lab["category"] == it["category"], _norm_sub(lab["subcategory"]) == _norm_sub(it.get("subcategory", ""))
        same_cat += cat_ok
        same_sub += cat_ok and sub_ok
        label = lambda cid: (lib.cat(cid) or {}).get("label", cid)
        print(f"{'✓' if cat_ok else '✗'} {it.get('title')}\n"
              f"    Claude: {label(it['category'])} / {it.get('subcategory') or '-'} · #{' #'.join(it.get('tags', []))}\n"
              f"    Gemini: {label(lab['category'])} / {lab['subcategory'] or '-'} · {lab['title']} · #{' #'.join(lab['tags'])}")
    if n:
        print(f"\n분류 일치 {same_cat}/{n} · 세부분류까지 일치 {same_sub}/{n}")


def install_agent(lib, minutes=60, engine=None):
    engine = engine or os.path.abspath(__file__)
    data = {"Label": AGENT_LABEL,
            "ProgramArguments": ["/usr/bin/python3", engine, "--home", lib.home, "auto", "--log", "--notify"],
            "StartInterval": int(minutes) * 60, "RunAtLoad": True, "ProcessType": "Background",
            "EnvironmentVariables": {"LANG": "en_US.UTF-8", "PYTHONIOENCODING": "utf-8",
                                     "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
            "StandardOutPath": os.path.join(lib.meta, "auto-launchd.log"),
            "StandardErrorPath": os.path.join(lib.meta, "auto-launchd.log")}
    os.makedirs(LAUNCH_AGENTS, exist_ok=True)
    with open(agent_plist(), "wb") as f:
        plistlib.dump(data, f)
    if not os.environ.get("REFSORT_NO_LAUNCHCTL"):  # tests write the plist only
        uid = os.getuid()
        subprocess.run(["/bin/launchctl", "bootout", f"gui/{uid}/{AGENT_LABEL}"], capture_output=True)
        r = subprocess.run(["/bin/launchctl", "bootstrap", f"gui/{uid}", agent_plist()], capture_output=True, text=True)
        if r.returncode != 0:
            raise AIError("자동 실행을 등록하지 못했어요: " + (r.stderr.strip() or f"코드 {r.returncode}"))
    ai_save(lib, schedule_minutes=int(minutes))


def cmd_schedule(lib, args):
    uid = os.getuid()
    if args.action == "install":
        minutes = max(10, int(args.every or (lib.cfg.get("ai") or {}).get("schedule_minutes") or 60))
        if not gemini_key():
            die("Gemini API 키가 없어요. 먼저 맥의 '터미널' 앱에서 `ai setup` 으로 키를 넣어 주세요.")
        engine = install_app(SKILL_DIR)  # launchd needs a path that a plugin update will not move
        try:
            install_agent(lib, minutes, engine)
        except AIError as e:
            die(str(e))
        print(f"자동 정리 담당: Gemini — {minutes}분마다 + 로그인할 때 (`{AGENT_LABEL}`)\n로그: {os.path.join(lib.meta, 'auto.log')}\n"
              + ("Gemini 한도가 끝나면 Claude가 이어서 정리해요(`ai claude on`): Claude 매시간 예약 작업은 켜 두세요."
                 if (lib.cfg.get("ai") or {}).get("claude_backup") else
                 "모델 하나의 하루 무료 한도가 끝나면 다음 모델(Flash-Lite 등)로 이어서 정리해요(`ai lower off` 면 기다림).\n"
                 "Claude 매시간 예약 작업을 쓰고 있었다면 꺼 주세요(둘 다 켜 두면 같은 사진을 두 번 분류하려 해요)."))
    elif args.action == "remove":
        if not os.environ.get("REFSORT_NO_LAUNCHCTL"):
            subprocess.run(["/bin/launchctl", "bootout", f"gui/{uid}/{AGENT_LABEL}"], capture_output=True)
        with contextlib.suppress(FileNotFoundError):
            os.remove(agent_plist())
        print("Gemini 자동 정리를 껐어요. (Claude를 쓴다면: 자동 정리를 Claude에게 맡기려면 Claude 매시간 예약 작업을 켜 주세요)")
    else:
        loaded = (not os.environ.get("REFSORT_NO_LAUNCHCTL")
                  and subprocess.run(["/bin/launchctl", "print", f"gui/{uid}/{AGENT_LABEL}"],
                                     capture_output=True).returncode == 0)
        if not os.path.exists(agent_plist()):
            print("자동 실행: 꺼짐 → `schedule install` (Claude 예약 작업을 쓰면 필요 없어요)")
            return
        mins = (lib.cfg.get("ai") or {}).get("schedule_minutes", 60)
        print(f"자동 실행: {mins}분마다 · {'실행 중' if loaded else '등록 파일만 있음(로그인하면 시작)'} · {agent_plist()}")
        log = os.path.join(lib.meta, "auto.log")
        if os.path.exists(log):
            keep = ("===", "자동 정리 끝", "  ! ", "정리 완료")
            tail = [ln.strip() for ln in open(log, encoding="utf-8", errors="replace").read().splitlines()
                    if ln.startswith(keep)][-4:]
            print("최근 기록:\n  " + "\n  ".join(tail))


def install_app(src):
    """Copy the engine to APP_DIR so the downloaded folder can go (launchd runs this copy)."""
    if os.path.realpath(src) == os.path.realpath(APP_DIR):
        return os.path.join(APP_DIR, "scripts", "refsort.py")
    os.makedirs(APP_DIR, exist_ok=True)
    for d in ("scripts", "templates"):
        tmp, dst = os.path.join(APP_DIR, d + ".new"), os.path.join(APP_DIR, d)
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(os.path.join(src, d), tmp, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.build*"))
        shutil.rmtree(dst, ignore_errors=True)
        os.replace(tmp, dst)
    for f in ("README.md", "LICENSE"):
        if os.path.exists(os.path.join(src, f)):
            shutil.copy2(os.path.join(src, f), os.path.join(APP_DIR, f))
    return os.path.join(APP_DIR, "scripts", "refsort.py")


def cmd_setup(args):
    """Guided install for people without Claude: engine copy, library, Gemini key, hourly run, (Google Drive)."""
    print("\n레퍼런스 자동 정리(ref-sorter) 설치 — Claude 없이 Gemini로 정리하는 방식이에요.\n"
          "(PureRef 개발사와 관련 없는 비공식 도구예요.)")
    engine = install_app(os.path.abspath(args.from_dir or SKILL_DIR))
    print(f"\n[1/5] 프로그램 설치: {os.path.dirname(os.path.dirname(engine))}")
    if os.path.exists(PUREREF_BIN):
        print("[2/5] PureRef 확인 ✓")
    else:
        print("[2/5] ! PureRef가 아직 없어요. https://www.pureref.com 에서 받아 응용 프로그램 폴더에 넣어 주세요.\n"
              "      (보드는 지금도 만들어지고, PureRef를 설치하면 바로 열 수 있어요)")
    default = resolve_home(None)
    home = os.path.abspath(os.path.expanduser(args.library or (default if args.yes else ask("\n[3/5] 레퍼런스 폴더 (그냥 Enter = 아래 기본 위치)", default))))
    r = subprocess.run([sys.executable, engine, "--home", home, "init"], text=True, capture_output=True)
    if r.returncode != 0:
        die("라이브러리를 만들지 못했어요:\n" + (r.stderr or r.stdout))
    print(f"[3/5] 레퍼런스 폴더 준비 ✓ {home}")
    lib = Lib(home)
    write_gemini_guide(lib, engine)  # 사용법.md without Claude: terminal commands, the daily quota
    if not args.no_ai:
        try:
            ai_setup(lib, open_browser=not args.no_open, assume_yes=args.yes, header="[4/5] Gemini 연결")
        except AIError as e:
            die(str(e))
    if args.no_schedule:
        print("[5/5] 매시간 자동 정리: 건너뜀")
    elif args.yes or ask_yes("\n[5/5] 매시간 자동으로 정리할까요?", True):
        try:
            install_agent(lib, 60, engine)
            print("[5/5] 매시간 자동 정리 등록 ✓ (맥이 켜져 있으면 한 시간마다, 로그인할 때도 한 번)")
        except AIError as e:
            print("  ! " + str(e))
    drives = [] if args.no_drive else [os.path.join(r, m) for r in glob.glob(os.path.expanduser("~/Library/CloudStorage/GoogleDrive-*"))
                                       for m in ("My Drive", "내 드라이브") if os.path.isdir(os.path.join(r, m))]
    if drives and not args.yes and ask_yes("\n구글 드라이브 폴더도 연결할까요? 휴대폰에서 올린 사진도 정리돼요", False):
        inbox = os.path.join(drives[0], "레퍼런스 인박스")
        os.makedirs(inbox, exist_ok=True)
        if not any(s["name"] == "drive" for s in lib.cfg.get("sources", [])):
            cmd_sources(lib, argparse.Namespace(action="add", name="drive", path=inbox, after="archive"))
        if ask_yes("3일마다 전체 보드를 드라이브 '레퍼런스 백업' 폴더에 백업할까요?", True):
            cmd_backup(lib, argparse.Namespace(action="setup", path=os.path.join(drives[0], "레퍼런스 백업"), every=3, keep=5, boards_only=False))
    inbox = lib.p(lib.cfg["inbox"])
    print(f"\n✓ 설치 끝!\n  · 여기에 이미지를 넣으세요: {inbox}\n  · 정리된 보드: {lib.boards_dir()}/00_전체.pur (PureRef로 열기)\n"
          f"  · 한 시간마다 알아서 정리하고 알림으로 알려 줘요. 바로 정리: python3 \"{engine}\" auto\n"
          f"  · Gemini 무료 한도는 모델마다 따로라, 한 모델 한도가 끝나면 다음 모델(Flash-Lite 등)로 이어서 정리해요\n"
          f"  · 쓰는 법: {os.path.join(lib.home, '사용법.md')}\n"
          f"  · 문제가 생기거나 지우고 싶을 때: https://github.com/21ier/ref-sorter 의 '문제가 생겼을 때'")
    if not args.no_open:
        subprocess.run(["/usr/bin/open", inbox], capture_output=True)


def write_gemini_guide(lib, engine):
    """사용법.md for people without Claude: replaces a guide this tool wrote (init writes the Claude one),
    never one the user wrote; a changed copy is kept in .refsort/사용법-이전.md first."""
    path = os.path.join(lib.home, "사용법.md")
    text = GUIDE_TEXT_GEMINI.format(inbox=lib.cfg["inbox"], boards=lib.cfg["boards"], engine=engine)
    try:
        with open(path, encoding="utf-8") as f:
            cur = f.read()
    except OSError:
        cur = None
    if cur == text:
        return
    claude_head = GUIDE_TEXT.split("\n", 1)[0] + "\n"
    ours = (cur is None or cur.startswith(GUIDE_TEXT_GEMINI.split("\n", 1)[0])
            or (cur.startswith(claude_head) and "(Claude 앱이 켜져 있을 때)" in cur))  # every Claude version had it
    if not ours:
        return
    if cur is not None and cur != GUIDE_TEXT.format(inbox=lib.cfg["inbox"], boards=lib.cfg["boards"]):
        with open(os.path.join(lib.meta, "사용법-이전.md"), "w", encoding="utf-8") as f:
            f.write(cur)  # an older or edited copy: keep it
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


GUIDE_TEXT = """# 레퍼런스 라이브러리 사용법

## 넣는 곳
- 맥: `{inbox}/` 에 이미지(png·jpg·webp·heic·gif·pdf …), 영상(mp4·mov), 메모(.txt·.md), 링크(.webloc)를 넣으세요.
  영상은 대표 장면이 ▶ 표시와 함께 보드에 들어가고, 캡션의 '▶ 영상 열기'를 누르면 원본이 재생돼요.
  하위 폴더 이름(예: `{inbox}/브랜딩/`)은 분류 힌트로 쓰여요.
- 라이브러리에 직접: `라이브러리/<분류>/` 폴더에 넣으면 **그 분류로** 들어가요(제목·태그는 Claude가 채움).
- Discord: 연결한 채널에 이미지·링크·글을 올리면 📥(받음) → ✅(정리됨) 반응이 달려요.
  이미 라이브러리에 있는 것과 같은 사진이면 다시 넣지 않고 🔁(이미 있음) 반응만 달아요.
- 채팅: Claude에게 이미지 파일·이미지 링크·아이디어 메모를 주면서 “레퍼런스에 추가해줘”라고 하세요.
- 구글 드라이브: 소스로 연결한 드라이브 폴더(예: `내 드라이브/PureRef Inbox`)에 올리면 — 휴대폰 Google Drive 앱에서도 —
  다음 정리 때 들어와요. 원본은 지우지 않고 그 폴더의 `_정리됨/` 으로 옮겨요. 하위 폴더 이름은 분류 힌트예요.

## 정리하기
- 매시간 자동으로 정리돼요(Claude 앱이 켜져 있을 때). 바로 하려면 “레퍼런스 정리해줘”.
- 분류 기준은 `분류지침.md` 에 있어요. 고치면 다음 정리부터 반영돼요.
- 분류를 바꾸려면 “○○를 ○○로 옮겨줘”라고 하거나, Finder에서 파일을 다른 분류 폴더로 옮기세요.

## 찾기 · 모으기
- “동그라미 나오는 시 찾아줘”처럼 말하면 제목·태그·메모와 **이미지 속 글자**까지 찾아요.
- “블루톤 UI만 모아서 보드 만들어줘” → `{boards}/모음/` 에 생겨요. 남에게 보낼 거면 “이미지 포함해서”.

## 보드
- `{boards}/00_전체.pur` 전체 · `00_최근 추가.pur` 최근 14일 · `<분류>.pur` 분류별 · `모음/` 요청한 모음
- 분류 → 세부분류로 묶고, 그 안에서는 **왼쪽에서 오른쪽(그리고 위에서 아래)으로 갈수록 최신**이에요.
  이미지 아래 작은 글씨는 `올린 날짜  제목` (예: `26.11.25  윤동주 '서시'`).
- 한 가지 색이 대부분인 이미지는 캡션에 색 칩과 코드(`■ #3B5BFD`)가, 컬러·텍스처 분류는 주요 색 코드가 붙어요.
  “#3B5BFD 들어간 레퍼런스 찾아줘”처럼 색 코드로도 찾을 수 있어요.
- `00_최근 추가.pur` 는 날짜별 타임라인이에요 — 하루에 한 묶음, 왼쪽이 오래된 날·오른쪽이 최신.
- 보드는 정리할 때마다 새로 만들어져요. 직접 다듬을 보드는 PureRef에서 **다른 이름으로 저장**하세요.
  생성 보드에 그대로 저장했다면 덮어쓰지 않고 `{boards}/_백업/` 으로 옮겨 둬요.

## 백업
- 백업을 켜 두면 며칠마다(기본 3일) 전체 보드를 **이미지까지 넣은 파일 하나**(`00_전체_날짜.pur`)로
  백업 폴더(예: 구글 드라이브 `PureRef Backup`)에 저장해요. 다른 컴퓨터의 PureRef에서도 그대로 열려요.
- 최근 몇 개(기본 5개)만 남기고 오래된 백업은 지워요(구글 드라이브에서는 휴지통에 30일 보관).
- 원본 파일은 백업 폴더의 `원본/` 에 한 번씩 넣고(지우지 않아요), 분류 정보는 `분류정보_날짜.zip` 으로 함께 백업해요.
- 바로 백업하려면 “지금 백업해줘”. 맥이 고장 나면 “백업에서 되살려줘”.

## 점검
- “레퍼런스 시스템 점검해줘” → 원본 누락, 분류 대기, Discord 연결, 백업 상태 등을 확인해요.
"""

GUIDE_TEXT_GEMINI = """# 레퍼런스 라이브러리 사용법 (Claude 없이 · Gemini 자동 정리)

구글 Gemini가 한 시간마다 알아서 정리해요. 아래 회색 글자 명령은 **⌘ + 스페이스 → `터미널`** 을 열고
한 줄씩 붙여 넣은 뒤 Enter 하면 돼요.

## 넣는 곳
- `{inbox}/` 에 이미지(png·jpg·webp·heic·gif·pdf …), 영상(mp4·mov), 메모(.txt·.md), 링크(.webloc)를 넣으세요.
  하위 폴더 이름(예: `{inbox}/브랜딩/`)은 분류 힌트로 쓰여요.
- `라이브러리/<분류>/` 폴더에 직접 넣으면 **그 분류로** 들어가요(제목·태그는 Gemini가 채워요).
- 구글 드라이브 폴더를 연결했다면 거기에 올려도 돼요(휴대폰 Google Drive 앱에서도). 원본은 그 폴더의 `_정리됨/` 으로 옮겨요.

## 정리하기
- 맥이 켜져 있으면 한 시간마다(그리고 로그인할 때) 알아서 정리하고 알림으로 알려 줘요. 잠자기 중이었다면 깨어난 뒤에 정리해요.
- 바로 정리: `python3 "{engine}" auto`
- 분류 기준은 `분류지침.md` 에 있어요. 고치면 다음 정리부터 반영돼요.
- 분류가 마음에 안 들면 Finder에서 원본 파일을 `라이브러리/` 안의 다른 분류 폴더로 옮기세요. 다음 정리 때 보드도 바뀌어요.

## 하루 무료 한도
- Gemini 무료 한도는 **모델마다 따로**예요. 쓰던 모델의 한도가 끝나면 다음 모델(Flash-Lite 등)로 내려가 이어서 정리하고,
  한도가 풀리면(한국 시간 오후 4~5시쯤) 다시 가장 좋은 모델로 돌아가요.
- 쓸 수 있는 모델의 한도를 모두 쓴 날에만 "오늘 Gemini 무료 한도를 다 썼어요" 알림이 와요. 나머지는 한도가 풀린 뒤 이어서 정리해요.
- 낮은 모델이 정리한 것은 제목·태그가 조금 단순할 수 있어요. 그것만 보기: `python3 "{engine}" find --by lite`
- 낮은 모델로 내려가지 않고 기다리게 하기: `python3 "{engine}" ai lower off` (다시 켜기: `ai lower on`)
- 지금 쓰는 모델과 오늘 한도를 다 쓴 모델: `python3 "{engine}" ai`

## 찾기
- 제목·태그·메모와 **이미지 속 글자**까지 찾아요: `python3 "{engine}" find 동그라미`
- 색 코드로도 찾아요: `python3 "{engine}" find "#3B5BFD"`

## 보드
- `{boards}/00_전체.pur` 전체 · `00_최근 추가.pur` 최근 14일 · `<분류>.pur` 분류별. 더블클릭하면 PureRef로 열려요.
- 분류 → 세부분류로 묶고, 그 안에서는 **왼쪽에서 오른쪽(그리고 위에서 아래)으로 갈수록 최신**이에요.
  이미지 아래 작은 글씨는 `올린 날짜  제목` (예: `26.11.25  윤동주 '서시'`).
- 한 가지 색이 대부분인 이미지는 캡션에 색 칩과 코드(`■ #3B5BFD`)가, 컬러·텍스처 분류는 주요 색 코드가 붙어요.
- `00_최근 추가.pur` 는 날짜별 타임라인이에요 — 하루에 한 묶음, 왼쪽이 오래된 날·오른쪽이 최신.
- 보드는 정리할 때마다 새로 만들어져요. 직접 다듬을 보드는 PureRef에서 **다른 이름으로 저장**하세요.
  생성 보드에 그대로 저장했다면 덮어쓰지 않고 `{boards}/_백업/` 으로 옮겨 둬요.

## 백업
- 설치할 때 백업을 켰다면 3일마다 전체 보드를 **이미지까지 넣은 파일 하나**로 구글 드라이브 백업 폴더에 저장해요.
  다른 컴퓨터의 PureRef에서도 그대로 열려요. 최근 5개만 남겨요.
- 원본 파일은 백업 폴더의 `원본/` 에 한 번씩 넣고(지우지 않아요), 분류 정보는 `분류정보_날짜.zip` 으로 함께 백업해요.
- 바로 백업: `python3 "{engine}" backup now`
- 맥이 고장 나면 새 맥에서 설치한 뒤: `python3 "{engine}" backup restore "<백업 폴더>"`

## 점검
- 정리가 안 되면: `python3 "{engine}" check` — `!` 로 시작하는 줄이 원인이에요.
- 업데이트·문제 해결·지우기: https://github.com/21ier/ref-sorter
"""


def main():
    ap = argparse.ArgumentParser(prog="refsort", description="디자인·아이디어 레퍼런스를 PureRef 보드로 정리")
    ap.add_argument("--home", help="라이브러리 폴더 (기본: ~/.config/refsort/home 또는 ~/Pictures/레퍼런스)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("--reset-config", action="store_true")
    sub.add_parser("where")
    s = sub.add_parser("ingest"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("pending"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("add"); s.add_argument("targets", nargs="*"); s.add_argument("--clipboard", action="store_true")
    s.add_argument("--text"); s.add_argument("--source", default="chat"); s.add_argument("--hint")
    s = sub.add_parser("apply"); s.add_argument("labels"); s.add_argument("--no-build", action="store_true")
    sub.add_parser("build")
    s = sub.add_parser("board"); s.add_argument("--name", required=True); s.add_argument("--ids")
    s.add_argument("--query"); s.add_argument("--category"); s.add_argument("--tag")
    s.add_argument("--embed", action="store_true", help="이미지를 보드 안에 넣기(공유용)")
    sub.add_parser("check")
    s = sub.add_parser("reindex"); s.add_argument("--force", action="store_true")
    s.add_argument("--colors", action="store_true", help="색 분석(팔레트) 다시 계산")
    s = sub.add_parser("subrename"); s.add_argument("category"); s.add_argument("old"); s.add_argument("new")
    s = sub.add_parser("find"); s.add_argument("query", nargs="?", default=""); s.add_argument("--category")
    s.add_argument("--tag"); s.add_argument("--json", action="store_true"); s.add_argument("--limit", type=int, default=50)
    s.add_argument("--by", help="분류한 쪽: claude · gemini · lite(낮은 모델) · 모델 이름")
    s = sub.add_parser("relabel"); s.add_argument("id")
    for f in ("category", "subcategory", "title", "note", "project", "tags", "mood", "date"):
        s.add_argument("--" + f)
    s.add_argument("--add-tags"); s.add_argument("--no-build", action="store_true")
    s = sub.add_parser("remove"); s.add_argument("id")
    s = sub.add_parser("status"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("taxonomy"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("sources"); s.add_argument("action", nargs="?", default="list",
                                                  choices=["list", "add", "remove", "detect-drive"])
    s.add_argument("name", nargs="?"); s.add_argument("path", nargs="?")
    s.add_argument("--after", default="archive", choices=["move", "archive", "keep"])
    s = sub.add_parser("discord"); s.add_argument("action", nargs="?", default="status",
                                                  choices=["status", "setup", "sync", "remove"])
    s.add_argument("channel", nargs="?"); s.add_argument("--author"); s.add_argument("--backfill", type=int, default=0)
    s = sub.add_parser("render"); s.add_argument("board", nargs="?"); s.add_argument("--width", default=2400)
    s.add_argument("--out")
    s = sub.add_parser("backup"); s.add_argument("action", nargs="?", default="status",
                                                 choices=["status", "now", "setup", "off", "restore"])
    s.add_argument("path", nargs="?"); s.add_argument("--every", type=float, help="며칠마다 (기본 3)")
    s.add_argument("--keep", type=int, help="남길 백업 개수 (기본 5)")
    s.add_argument("--boards-only", action="store_true", help="보드 파일만 백업(원본·분류 정보 빼기)")
    s.add_argument("--date", help="restore: 이 날짜(YYYY-MM-DD)의 분류 정보로")
    s = sub.add_parser("autolabel", help="대기 항목을 Gemini로 분류해 반영 (Claude 없이)")
    s.add_argument("--limit", type=int, default=40)
    s = sub.add_parser("auto", help="가져오기 + Gemini 분류 (매시간 자동 실행이 부르는 명령)")
    s.add_argument("--limit", type=int, default=40); s.add_argument("--log", action="store_true")
    s.add_argument("--notify", action="store_true")
    s = sub.add_parser("ai"); s.add_argument("action", nargs="?", default="status",
                                             choices=["status", "setup", "test", "compare", "first", "lower", "claude", "off"])
    s.add_argument("value", nargs="?", choices=["on", "off", "claude", "gemini"], help="ai lower on|off: 한도가 끝나면 다음 모델로 · ai claude on|off: Claude가 이어서")
    s.add_argument("--no-open", action="store_true"); s.add_argument("--limit", type=int, default=8)
    s = sub.add_parser("schedule"); s.add_argument("action", nargs="?", default="status", choices=["status", "install", "remove"])
    s.add_argument("--every", type=int, help="몇 분마다 (기본 60)")
    s = sub.add_parser("setup", help="Claude 없이 쓰는 설치 도우미")
    s.add_argument("--from", dest="from_dir"); s.add_argument("--library"); s.add_argument("--yes", action="store_true")
    for f in ("--no-ai", "--no-schedule", "--no-drive", "--no-open"):
        s.add_argument(f, action="store_true")
    args = ap.parse_args()
    if args.cmd == "init":
        return cmd_init(args)
    if args.cmd == "setup":
        return cmd_setup(args)
    lib = Lib(resolve_home(args.home))
    sync_app_copy(lib)
    {"where": cmd_where, "ingest": cmd_ingest, "pending": cmd_pending, "add": cmd_add, "apply": cmd_apply,
     "build": cmd_build, "board": cmd_board, "find": cmd_find, "relabel": cmd_relabel, "remove": cmd_remove,
     "status": cmd_status, "taxonomy": cmd_taxonomy, "sources": cmd_sources, "render": cmd_render,
     "discord": cmd_discord, "check": cmd_check, "reindex": cmd_reindex,
     "subrename": cmd_subrename, "backup": cmd_backup, "autolabel": cmd_autolabel, "auto": cmd_auto,
     "ai": cmd_ai, "schedule": cmd_schedule}[args.cmd](lib, args)


if __name__ == "__main__":
    main()
