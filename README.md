# ref-sorter — PureRef 레퍼런스 자동 정리 (비공식)

> **비공식 도구예요.** PureRef 개발사 Idyllic Pixel AB와 관련이 없고, 그 회사가 만들거나 보증한 것이 아니에요.
> PureRef는 Idyllic Pixel AB의 상표예요. 이 저장소에는 PureRef 프로그램이 들어 있지 않아서 PureRef는 직접 설치해야 해요.

폴더에 이미지를 넣어 두기만 하면, **AI가 한 장씩 보고 분류해서 PureRef 보드로 정리**해 주는 맥용 도구예요.

- UI·브랜딩·타이포·사진·문구 같은 분류와 세부분류로 묶고, 이미지 아래에 `날짜  제목`을 달아요.
- Claude 데스크톱 앱이 한 시간마다 알아서 정리해요. 말로 찾고, 모음 보드도 만들어 줘요.
- 같은 사진은 두 번 들어가지 않아요.
- 원하면 휴대폰에서 구글 드라이브에 올린 사진도 정리하고, 보드·원본·분류 정보를 구글 드라이브에 백업해요.

![정리된 보드 예시 — 타이포그래피·그래픽(포스터)·컬러·문구 분류별 카드](docs/images/example-board.png)

| 이미지 아래 `날짜 제목` 캡션 | 색이 중요한 이미지엔 색 코드까지 |
|---|---|
| ![포스터 확대](docs/images/example-posters.png) | ![컬러 확대](docs/images/example-colors.png) |

<sub>예시 이미지는 이 도구의 결과를 보여 주려고 직접 만든 것이에요. 문구는 저작권이 끝난 윤동주 「서시」, 김소월 「진달래꽃」과 새로 쓴 문장이에요.</sub>

> 💡 **PureRef가 처음이라면** → [PureRef 기본 기능](docs/PureRef-기능.md) — GIF·영상, 정리·배치, 자르기·흑백, 색 뽑기, 항상 위에 띄우기, 메모·그리기

### Claude로 써요

Claude 데스크톱 앱의 플러그인이에요. Claude가 레퍼런스를 한 장씩 보고 분류하고, 말로 "동그라미 나오는 시 찾아줘", "블루톤만 모음 보드 만들어줘"처럼 찾고 모을 수 있어요. Claude 유료 요금제가 필요해요.

---

## 설치하기 — 10분이면 돼요

### 준비물

| 준비물 | 확인하는 법 |
|---|---|
| **맥 (macOS 14 소노마 이상)** | 화면 왼쪽 위 Apple 메뉴  → **이 Mac에 관하여** |
| **PureRef** | [pureref.com](https://www.pureref.com)에서 받아 **응용 프로그램** 폴더로 옮기기 |
| **Claude 유료 요금제 + Claude 데스크톱 앱** | [claude.ai/download](https://claude.ai/download) |
| **애플 명령어 도구** | 터미널에 `xcode-select --install` (이미 있으면 그렇다고 나와요) |

### 1단계. 플러그인 설치 (1분)

터미널(⌘ + 스페이스 → `터미널`)에 한 줄씩 붙여 넣으세요.

```bash
claude plugin marketplace add 21ier/ref-sorter
```

```bash
claude plugin install ref-sorter@ref-sorter
```

(Claude Code 안에서는 `/plugin marketplace add 21ier/ref-sorter` → `/plugin install ref-sorter@ref-sorter`)

### 2단계. 처음 설정 (5분)

Claude 데스크톱 앱에서 새 세션을 열고 **"레퍼런스 시스템 설정해줘"** 라고 하세요. Claude가 하나씩 물어보며 진행해요.

- 레퍼런스 폴더 만들기(기본: `사진/레퍼런스`)
- 한 시간마다 자동 정리(Claude 예약 작업) 켜기
- 원하면 Discord 채널, 구글 드라이브 받는 폴더와 백업 연결

### 3단계. 써 보기

1. `사진` → `레퍼런스` → `00_인박스` 에 이미지 몇 장을 넣고 Claude에게 **"레퍼런스 정리해줘"**.
   png·jpg·heic·webp·pdf 이미지, 영상(mp4·mov), 메모(.txt), 링크(.webloc) 다 돼요.
2. `사진` → `레퍼런스` → `보드` → **00_전체.pur** 를 더블클릭하면 PureRef로 열려요.
   PureRef에서 보드를 다루는 법은 [PureRef 기본 기능](docs/PureRef-기능.md)에 정리해 뒀어요.
3. 자동 정리를 켰다면 그다음부터는 인박스에 넣기만 하면 돼요. Claude 앱이 켜져 있고 맥이 깨어 있으면 한 시간마다 정리해요.

**자주 쓰는 말**
- "레퍼런스 정리해줘" · 이미지를 끌어 놓고 "레퍼런스에 추가해줘"
- "동그라미 나오는 시 찾아줘" · "#3B5BFD 들어간 것 모아줘" — 이미지 속 글자와 색 코드까지 검색
- "블루톤 UI만 모아서 보드 만들어줘" · "○○를 브랜딩으로 옮겨줘" · "레퍼런스 시스템 점검해줘" · "지금 백업해줘"
- Discord를 연결했다면 반응으로 알려 줘요: 📥 받음 → ✅ 정리됨 · 🔁 이미 있는 사진이라 건너뜀

**알아 두면 좋은 것**
- 인박스 안에 `브랜딩` 같은 하위 폴더를 만들어 넣으면 그 이름이 분류 힌트가 돼요.
- 분류 기준은 `레퍼런스/분류지침.md` 에 있어요. 고치면 다음 정리부터 반영돼요.
- 분류가 마음에 안 들면 Claude에게 말하거나, Finder에서 원본 파일을 `레퍼런스/라이브러리/` 안의 다른 분류 폴더로 옮기세요. 다음 정리 때 보드도 바뀌어요.
- 보드는 정리할 때마다 새로 만들어져요. 직접 다듬을 보드는 PureRef에서 **다른 이름으로 저장**하세요.

---

## 문제가 생겼을 때

<details>
<summary><b>한 시간이 지나도 정리가 안 돼요</b></summary>

자동 정리는 Claude 데스크톱 앱이 켜져 있고 맥이 깨어 있을 때 돌아요. 앱의 예약 작업 목록에서 `[매시간] 레퍼런스 인박스 정리`가 켜져 있는지 확인하고, Claude에게 **"레퍼런스 시스템 점검해줘"** 라고 하세요.

</details>

<details>
<summary><b>Claude 사용 한도에 걸렸어요</b></summary>

한도에 걸린 동안의 자동 정리는 건너뛰고, 넣어 둔 레퍼런스는 그대로 기다려요. 한도가 풀린 뒤 다음 정리 때 이어서 정리해요. 잃는 건 없어요.

</details>

<details>
<summary><b>"python3이(가) Google Drive의 파일에 접근하려고 합니다"라고 물어요</b></summary>

구글 드라이브를 연결한 경우예요. **허용**을 누르세요. 휴대폰에서 올린 사진을 읽으려면 필요해요.

</details>

<details>
<summary><b>명령어 도구 설치 창을 닫았거나 취소했어요</b></summary>

터미널에 `xcode-select --install` 을 다시 실행하고 설치 창에서 **설치**를 누르세요(10분 안팎).

</details>

<details>
<summary><b>예전에 Gemini 방식(터미널 한 줄 설치)으로 설치했어요</b></summary>

지금은 Claude 플러그인으로만 안내해요. 이미 설치한 것은 그대로 계속 돌아가요. 그만 쓰려면 터미널에 아래 두 줄을 차례로 붙여 넣고, Finder에서 **⌘ + Shift + G** → `~/Library/Application Support/ref-sorter` 폴더를 휴지통으로 옮기세요. 레퍼런스 폴더(`사진/레퍼런스`)는 그대로 남아요.

```bash
python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py schedule remove
```

```bash
security delete-generic-password -s refsort-gemini-api
```

</details>

해결이 안 되면 [Issues](https://github.com/21ier/ref-sorter/issues)에 남겨 주세요.

---

## 업데이트 · 지우기

- **업데이트**: `claude plugin update ref-sorter@ref-sorter`
- **지우기**: `claude plugin uninstall ref-sorter@ref-sorter` — Claude 매시간 예약 작업은 앱의 예약 작업 목록에서 따로 끄거나 지우세요. 레퍼런스 폴더(`사진/레퍼런스`)는 그대로 남아요.

## 개인정보 · 비용

- 정리할 때 Claude가 레퍼런스 미리보기와 이미지 속 글자를 봐요. 그 데이터는 내 Claude 계정의 설정과 Anthropic 약관에 따라 처리돼요.
- 자동 정리는 한 시간마다 Claude 사용량을 조금 써요(새 레퍼런스가 없으면 짧게 끝나요).
- 원본 사진·분류 정보·보드는 모두 내 맥(그리고 내가 연결한 구글 드라이브 폴더)에만 있어요.
- **회사·단체에서 쓰려면 PureRef 상용 라이선스가 필요해요**(PureRef 라이선스 3.4항).

---

## 보드

- `보드/00_전체.pur`(전체) · `보드/00_최근 추가.pur`(최근 14일, 날짜별) · `보드/<분류>.pur` · `보드/모음/`(Claude에게 요청한 모음)
- 분류 → 세부분류로 묶고, 그 안에서는 왼쪽→오른쪽으로 갈수록 최신이에요.
- 한 가지 색이 대부분인 이미지는 캡션에 색 칩과 코드(`■ #3B5BFD`)가 붙어요.
- **영상(mp4·mov·m4v)**은 대표 장면에 ▶ 표시를 얹어 보드에 넣고, 캡션의 **▶ 영상 열기**를 누르면 원본이 재생돼요. 분류는 대표 장면을 보고 해요.
- GIF는 분류되지만 자동 보드에는 첫 장면이 멈춘 이미지로 들어가요(움직이는 건 원본 GIF를 PureRef로 끌어다 놓으면 재생돼요).
- PureRef에서 보드를 다루는 법: [PureRef 기본 기능](docs/PureRef-기능.md)

## PureRef와의 관계

- 보드는 PureRef가 여는 보드 파일 형식에 맞춰 직접 써요. PureRef 프로그램 자체를 분석하거나 고치지 않아요.
- 미리보기 이미지는 PureRef가 제공하는 명령줄 기능으로 만들어요(사용자 설정과 분리된 별도 실행).
- PureRef 업데이트로 보드 형식이 바뀌면 동작이 달라질 수 있어요.

## 라이선스

이 저장소의 코드는 MIT 라이선스예요([LICENSE](LICENSE)). PureRef 자체는 PureRef의 라이선스를 따라요.
개발·수정은 [DEVELOPMENT.md](DEVELOPMENT.md)를 보세요.
