# ref-sorter — PureRef 보드용 레퍼런스 정리 (비공식)

> **비공식 도구예요.** 이 프로젝트는 PureRef 개발사 Idyllic Pixel AB와 관련이 없고, 그 회사가 만들거나 보증한 것이 아니에요.
> PureRef는 Idyllic Pixel AB의 상표예요. 이 저장소에는 PureRef 프로그램이나 그 파일이 들어 있지 않으며, PureRef는 직접 설치해야 해요.

디자인·아이디어 레퍼런스를 **AI가 직접 보고 분류해서 PureRef 보드(.pur)로 정리**해 주는 macOS용 도구예요.
인박스 폴더(또는 구글 드라이브·Discord)에 이미지나 메모를 넣어 두면, 매시간 하나씩 보고
분류(UI, 브랜딩, 타이포, 사진, 문구·카피 …)·제목·태그를 붙인 뒤 분류별 색 카드로 묶은 보드를 다시 만들어요.

- 보드는 분류 → 세부분류로 묶이고, 왼쪽→오른쪽으로 갈수록 최신. 이미지 아래에 `올린 날짜  제목`
- 같은 사진은 두 번 들어가지 않아요(픽셀 비교)
- 원하면 며칠마다 전체 보드를 이미지까지 넣은 파일 하나로 구글 드라이브에 백업

## 쓰는 방법 세 가지

| | A. Claude 앱으로 | B. Claude 없이 (Gemini) | C. Claude 앱 + Gemini 자동 정리 |
|---|---|---|---|
| 누구에게 | Claude 유료 요금제를 쓰는 사람 | Claude가 없는 사람, AI가 낯선 사람 | Claude를 쓰지만 사용량을 아끼고 싶은 사람 |
| 매시간 정리 | Claude(앱이 켜져 있을 때) | Gemini(맥이 알아서) | Gemini(맥이 알아서) |
| 대화로 찾기·모음 보드·고치기 | 됨 | 안 됨 | 됨 |
| 필요한 것 | Claude 데스크톱 앱 | Gemini API 키(무료 한도 있음) | 둘 다 |

자동 정리 담당은 **하나만** 켜요(둘 다 켜면 같은 사진을 두 번 분류하려 해요). 레퍼런스 폴더와 설정은 같아서 언제든 담당만 바꾸면 돼요.

**분류 품질**: 둘 다 같은 분류지침을 따라서 분명한 것(책 페이지 사진 → 문구·카피 같은)은 거의 같게 나와요.
애매한 경우의 판단, 제목·태그의 섬세함은 Claude가 조금 낫다고 보면 돼요. C 방식이면 Claude에게
"Gemini가 정리한 거 봐줘"라고 해서 고칠 수 있고, "분류 품질 비교해줘"라고 하면 내 레퍼런스로 직접 비교해 보여 줘요.

공통으로 필요한 것: **macOS 14 이상**, [PureRef](https://www.pureref.com) 2.1 이상(직접 설치).
**회사·단체에서 쓰려면 PureRef 상용 라이선스가 필요해요**(PureRef 라이선스 3.4항).

---

## B. Claude 없이 쓰기 (Gemini)

### 설치 — 터미널에 한 줄 (추천)
1. **터미널**을 여세요(⌘+스페이스 → "터미널" 입력 → Enter).
2. 아래 한 줄을 복사해 붙여 넣고 Enter:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/21ier/ref-sorter/main/install.sh | bash
   ```
3. 화면 안내를 따라가세요.
   - "명령어 도구(Command Line Tools)" 설치 창이 뜨면 **[설치]**만 누르세요. 설치가 끝날 때까지 기다렸다가 자동으로 이어져요.
   - **Gemini API 키**: 브라우저가 열리면 구글 계정으로 로그인 → **API 키 만들기(Create API key)** → **복사** →
     터미널에 붙여 넣고 Enter(화면에는 안 보여요). 키는 맥 키체인에만 저장돼요.
   - 레퍼런스 폴더(기본 `~/Pictures/레퍼런스`)와 매시간 자동 정리는 Enter만 누르면 기본값으로 돼요.
   - 구글 드라이브를 쓰고 있으면 휴대폰에서 올린 사진도 정리되게 연결할지 물어봐요.

### 설치 — 더블클릭
GitHub 페이지의 **Code → Download ZIP** → 압축 풀기 → `설치.command` 더블클릭.
macOS가 "확인되지 않은 개발자"라며 막으면: **시스템 설정 → 개인정보 보호 및 보안** 맨 아래의 **그래도 열기**를 누르고 다시 더블클릭하세요.

### 쓰는 법
- `~/Pictures/레퍼런스/00_인박스/` 에 이미지(png·jpg·heic·webp·pdf …), 메모(.txt·.md), 링크(.webloc)를 넣으세요.
  하위 폴더 이름(예: `00_인박스/브랜딩/`)은 분류 힌트가 돼요.
- 한 시간 안에 정리되고, 새로 정리되면 맥 알림이 와요. 보드: `~/Pictures/레퍼런스/보드/00_전체.pur` 를 PureRef로 여세요.
- 분류 기준은 `~/Pictures/레퍼런스/분류지침.md` — 고치면 다음 정리부터 반영돼요.
- 바로 정리하고 싶을 때(터미널):
  ```bash
  python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py auto
  ```
- 상태 확인: 위 명령의 `auto` 대신 `check`

### 개인정보 · 비용
- 정리할 때마다 레퍼런스 **미리보기(최대 1024px)와 이미지 속 글자, 분류지침이 구글 Gemini로 전송**돼요.
- Gemini API에는 무료 사용 한도가 있어요. 무료로 쓰면 구글이 보낸 내용을 서비스 개선에 쓸 수 있어요(구글 약관) — 민감한 이미지는 넣지 마세요.
  한도·약관은 구글 정책에 따라 바뀔 수 있어요.
- 사진을 한꺼번에 많이 넣어도 한 장에 몇 초씩 쉬어 가며 보내서 분당 한도에 걸리지 않게 해요.
- 하루 무료 한도를 다 쓰면 그때까지 정리된 것만 보드에 저장하고, 나머지는 한도가 풀린 뒤(한국 시간 오후 4~5시쯤) 자동으로 이어서 정리해요.
  이때 알림은 하루에 한 번만 와요.

### 업데이트 · 제거
- 업데이트: 설치 한 줄을 다시 실행하면 돼요. 레퍼런스·설정·API 키는 그대로예요.
- 제거(터미널):
  ```bash
  python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py schedule remove
  ```
  ```bash
  security delete-generic-password -s refsort-gemini-api
  ```
  그다음 `~/Library/Application Support/ref-sorter` 폴더를 지우면 끝이에요. 레퍼런스 폴더는 남아 있어요.

---

## A. Claude 앱으로 쓰기 (Claude Code 플러그인)

필요한 것: Claude 데스크톱 앱(Claude Code를 쓸 수 있는 요금제), Xcode Command Line Tools(`xcode-select --install`).

### 설치
터미널에서:
```bash
claude plugin marketplace add 21ier/ref-sorter
```
```bash
claude plugin install ref-sorter@ref-sorter
```
(Claude Code 안에서는 `/plugin marketplace add 21ier/ref-sorter` → `/plugin install ref-sorter@ref-sorter`)

### 처음 설정
Claude 데스크톱 앱에서 새 세션을 열고 **"레퍼런스 시스템 설정해줘"**라고 하세요. Claude가 PureRef 확인, 라이브러리 만들기,
매시간 자동 정리 예약, (원하면) Discord·구글 드라이브·백업 연결까지 물어보며 진행해요.

### 자동 정리를 Gemini에게 맡기기 (C 방식)
Claude에게 **"자동 정리를 Gemini로 바꿔줘"**라고 하세요. Claude가 안내하는 대로 맥의 '터미널' 앱에서 한 줄을 실행해
Gemini API 키를 붙여 넣으면, Claude가 매시간 Gemini 실행을 등록하고 Claude 예약 작업을 꺼요.
되돌릴 때는 "자동 정리를 Claude로 바꿔줘".

### 쓰는 법
- 인박스에 넣고 "레퍼런스 정리해줘" · 채팅에 이미지를 끌어 놓고 "레퍼런스에 추가해줘"
- "동그라미 나오는 시 찾아줘", "#3B5BFD 들어간 것 모아줘" — 이미지 속 글자(OCR)와 색 코드까지 검색
- "블루톤 UI만 모음 보드 만들어줘" → `보드/모음/`
- "레퍼런스 시스템 점검해줘" → 원본 누락, 분류 대기, Discord·드라이브·백업 상태 확인
- Discord 반응: 📥 받음 → ✅ 정리됨 · 🔁 이미 있는 것과 같은 사진이라 건너뜀

### 업데이트 · 제거
```bash
claude plugin update ref-sorter@ref-sorter
```
```bash
claude plugin uninstall ref-sorter@ref-sorter
```
매시간 예약 작업은 앱의 예약 작업 목록에서 따로 끄거나 지우세요.

---

## 보드
- `보드/00_전체.pur`(전체), `보드/00_최근 추가.pur`(최근 14일 타임라인), `보드/<분류>.pur`, `보드/모음/`
- 보드는 정리할 때마다 새로 만들어져요. 직접 다듬을 보드는 PureRef에서 **다른 이름으로 저장**하세요.

## 데이터
- 레퍼런스 원본·분류 정보·보드는 내 맥(그리고 내가 연결한 구글 드라이브 폴더)에 있어요. 업데이트·제거해도 그대로예요.
- API 키·봇 토큰은 맥 키체인에만 저장해요. 채팅이나 파일에 붙여 넣지 마세요.
- 인박스의 원본은 라이브러리에 같은 파일이 저장된 뒤에만 옮겨지고, 지우지 않아요.

## PureRef와의 관계
- 보드는 PureRef가 여는 보드 파일 형식에 맞춰 직접 써요. PureRef 프로그램 자체를 분석하거나 고치지 않아요.
- 미리보기 이미지는 PureRef가 제공하는 명령줄 기능으로 만들어요(사용자 설정과 분리된 별도 실행).
- PureRef 업데이트로 보드 형식이 바뀌면 동작이 달라질 수 있어요.

## 라이선스
이 저장소의 코드는 MIT 라이선스예요([LICENSE](LICENSE)). PureRef 자체는 PureRef의 라이선스를 따라요.

개발·수정은 [DEVELOPMENT.md](DEVELOPMENT.md)를 보세요.
