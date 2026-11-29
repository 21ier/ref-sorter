# ref-sorter — PureRef 레퍼런스 자동 정리 (비공식)

> **비공식 도구예요.** PureRef 개발사 Idyllic Pixel AB와 관련이 없고, 그 회사가 만들거나 보증한 것이 아니에요.
> PureRef는 Idyllic Pixel AB의 상표예요. 이 저장소에는 PureRef 프로그램이 들어 있지 않아서 PureRef는 직접 설치해야 해요.

폴더에 이미지를 넣어 두기만 하면, **AI가 한 장씩 보고 분류해서 PureRef 보드로 정리**해 주는 맥용 도구예요.

- UI·브랜딩·타이포·사진·문구 같은 분류와 세부분류로 묶고, 이미지 아래에 `날짜  제목`을 달아요.
- 한 시간마다 알아서 정리하고, 정리가 끝나면 맥 알림으로 알려 줘요.
- 같은 사진은 두 번 들어가지 않아요.
- 원하면 휴대폰에서 구글 드라이브에 올린 사진도 정리하고, 보드·원본·분류 정보를 구글 드라이브에 백업해요.

![정리된 보드 예시 — 타이포그래피·그래픽(포스터)·컬러·문구 분류별 카드](docs/images/example-board.png)

| 이미지 아래 `날짜 제목` 캡션 | 색이 중요한 이미지엔 색 코드까지 |
|---|---|
| ![포스터 확대](docs/images/example-posters.png) | ![컬러 확대](docs/images/example-colors.png) |

<sub>예시 이미지는 이 도구의 결과를 보여 주려고 직접 만든 것이에요. 문구는 저작권이 끝난 윤동주 「서시」, 김소월 「진달래꽃」과 새로 쓴 문장이에요.</sub>

> 💡 **PureRef가 처음이라면** → [PureRef 기본 기능](docs/PureRef-기능.md) — GIF·영상, 정리·배치, 자르기·흑백, 색 뽑기, 항상 위에 띄우기, 메모·그리기

### AI는 Gemini와 Claude 중에서 골라 쓸 수 있어요

| | **Gemini** — 무료로 시작 | **Claude** — 유료 요금제 사용자 |
|---|---|---|
| 필요한 것 | 구글 계정 | Claude 데스크톱 앱 |
| 할 수 있는 것 | 폴더에 넣으면 자동 정리 | 자동 정리 + Claude에게 말로 "동그라미 나오는 시 찾아줘", "블루톤만 모음 보드 만들어줘" |
| 시작하기 | [설치하기 ↓](#설치하기--15분이면-돼요) | [Claude로 쓰기 ↓](#claude로-쓰기-claude-code-플러그인) |

Claude를 쓰면서 자동 정리만 Gemini에게 맡길 수도 있어요(Claude 사용량 절약).

---

## 설치하기 — 15분이면 돼요

개발을 몰라도 괜찮아요. 아래 4단계를 순서대로 따라 하세요. **복사해서 붙여 넣을 명령은 한 줄뿐**이에요.

> Claude 유료 요금제를 쓰고 있다면 [Claude로 쓰기](#claude로-쓰기-claude-code-플러그인)도 있어요. 대화로 찾기·모음 보드 만들기까지 돼요.

### 준비물

| 준비물 | 확인하는 법 |
|---|---|
| **맥 (macOS 14 소노마 이상)** | 화면 왼쪽 위 Apple 메뉴  → **이 Mac에 관하여** |
| **PureRef** | [pureref.com](https://www.pureref.com)에서 받아 **응용 프로그램** 폴더로 옮기기 |
| **구글 계정** | Gmail 계정이면 돼요 |

### 1단계. Gemini API 키 만들기 (2분)

분류는 구글의 AI(Gemini)가 해요. 이걸 쓰기 위한 '열쇠'를 만드는 단계예요. 무료로 만들 수 있어요.

1. [Google AI Studio의 API 키 페이지](https://aistudio.google.com/apikey)에 들어가 구글 계정으로 로그인하세요.
2. **API 키 만들기(Create API key)** 버튼을 누르세요. 프로젝트를 고르라고 하면 아무거나(또는 새로 만들기) 고르면 돼요.
3. 만들어진 키 옆의 **복사** 버튼을 누르세요. 키는 `AQ.` 또는 `AIza`로 시작하는 긴 글자예요.

> ⚠️ **키는 비밀번호 같은 거예요.** 채팅·메일·메신저에 붙여 넣지 말고, 2단계의 터미널에만 넣으세요.
> 실수로 다른 곳에 붙여 넣었다면, AI Studio에서 그 키를 지우고 새로 만드세요.

### 2단계. 터미널에 한 줄 붙여 넣기 (1분)

**터미널**은 맥에 원래 들어 있는, 글자로 명령하는 앱이에요. 겁먹지 않아도 돼요.

1. 키보드에서 **⌘(command) + 스페이스** → `터미널` 입력 → **Enter**
2. 아래 회색 상자의 오른쪽 위 **복사 버튼**(📋)을 눌러 한 줄을 복사하세요.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/21ier/ref-sorter/main/install.sh | bash
   ```

3. 터미널 창을 한 번 클릭하고 **⌘V**로 붙여 넣은 뒤 **Enter**.

### 3단계. 질문에 답하기 (5분)

설치 도우미가 한국어로 하나씩 물어봐요. **대부분 Enter만 누르면 돼요.**

| 화면에 나오는 것 | 할 일 |
|---|---|
| `먼저 애플의 '명령어 도구(Command Line Tools)'가 필요해요` + 설치 창 | 창에서 **설치**를 누르고 기다리세요(10분 안팎). 끝나면 **알아서 이어져요.** 비밀번호를 물으면 맥 로그인 비밀번호예요. (이미 있으면 이 단계는 없어요) |
| `[3/5] 레퍼런스 폴더` | **Enter** — `사진` 폴더 안에 `레퍼런스` 폴더가 만들어져요 |
| 브라우저가 열리고 `API 키 붙여 넣고 Enter` | 1단계에서 복사한 키를 **⌘V → Enter**. **붙여 넣어도 화면에 아무것도 안 보이는 게 정상**이에요 |
| `모델 고르는 중…` | 기다리세요(1~2분 걸릴 수 있어요) |
| `매시간 자동으로 정리할까요?` | **Enter**(예) |
| `구글 드라이브 폴더도 연결할까요?` | 구글 드라이브 앱을 쓰는 경우에만 나와요. 휴대폰 사진도 정리하려면 `y` → Enter, 아니면 그냥 Enter |
| `✓ 설치 끝!` | 끝이에요. 사진을 넣을 폴더가 Finder로 열려요 |

<details>
<summary>잘 되고 있을 때 터미널 화면 (예시)</summary>

```
[1/5] 프로그램 설치: /Users/나/Library/Application Support/ref-sorter
[2/5] PureRef 확인 ✓
[3/5] 레퍼런스 폴더 준비 ✓ /Users/나/Pictures/레퍼런스

[4/5] Gemini 연결
  모델 고르는 중… (1~2분 걸릴 수 있어요)
  ✓ Gemini 연결됨 · 모델 gemini-3-flash-preview · 키는 맥 키체인(refsort-gemini-api)에 저장
[5/5] 매시간 자동 정리 등록 ✓ (맥이 켜져 있으면 한 시간마다, 로그인할 때도 한 번)

✓ 설치 끝!
```

</details>

### 4단계. 써 보기

1. 열린 **00_인박스** 폴더(`사진` → `레퍼런스` → `00_인박스`)에 이미지 몇 장을 끌어다 놓으세요.
   png·jpg·heic·webp·pdf 이미지, 영상(mp4·mov), 메모(.txt), 링크(.webloc) 다 돼요.
2. 한 시간 안에 정리되고 **"새 레퍼런스 N개를 보드에 정리했어요"** 알림이 와요.
   기다리기 싫으면 터미널에 아래 한 줄을 붙여 넣으세요(바로 정리).

   ```bash
   python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py auto
   ```

3. `사진` → `레퍼런스` → `보드` → **00_전체.pur** 를 더블클릭하면 PureRef로 열려요.
   PureRef에서 보드를 다루는 법은 [PureRef 기본 기능](docs/PureRef-기능.md)에 정리해 뒀어요.

이제부터는 인박스에 넣기만 하면 돼요. 맥이 켜져 있으면 한 시간마다 알아서 정리하고, 잠자기 중이었다면 깨어난 뒤에 정리해요.

**알아 두면 좋은 것**
- 인박스 안에 `브랜딩` 같은 하위 폴더를 만들어 넣으면 그 이름이 분류 힌트가 돼요.
- 분류 기준은 `레퍼런스/분류지침.md` 에 있어요. 고치면 다음 정리부터 반영돼요.
- 분류가 마음에 안 들면 Finder에서 원본 파일을 `레퍼런스/라이브러리/` 안의 다른 분류 폴더로 옮기세요. 다음 정리 때 보드도 바뀌어요.
- 보드는 정리할 때마다 새로 만들어져요. 직접 다듬을 보드는 PureRef에서 **다른 이름으로 저장**하세요.
- 찾기·백업·점검 같은 터미널 명령은 `레퍼런스/사용법.md` 에 모아 뒀어요.

---

## 문제가 생겼을 때

<details>
<summary><b>"키 모양이 아니에요"라고 나와요</b></summary>

키가 일부만 복사됐어요. AI Studio에서 키 옆의 **복사** 버튼으로 다시 복사해서 붙여 넣으세요.

</details>

<details>
<summary><b>"Gemini API 키가 올바르지 않거나 권한이 없어요"</b></summary>

키를 지웠거나 잘못된 키예요. AI Studio에서 새 키를 만들고, 터미널에 아래 한 줄을 붙여 넣은 뒤 새 키를 넣으세요.

```bash
python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py ai setup
```

</details>

<details>
<summary><b>"지금 응답하는 Gemini 모델이 없어요"</b></summary>

구글 쪽에 사용자가 몰려 잠깐 응답이 없는 거예요. 따로 할 일은 없어요. 다음 정리 때(한 시간 뒤) 자동으로 다시 시도하고, 응답하는 모델을 알아서 골라요.

</details>

<details>
<summary><b>"오늘 Gemini 무료 한도를 다 썼어요"</b></summary>

하루 무료 한도는 모델마다 따로예요. 쓰던 모델의 한도가 끝나면 다음 모델(Flash-Lite 등)로 내려가 이어서 정리하고, 한도가 풀리면(한국 시간 오후 4~5시쯤) 다시 가장 좋은 모델로 돌아가요. 이 메시지는 **쓸 수 있는 모델의 한도를 모두** 쓴 날에만 나와요. 그때까지 정리된 것은 보드에 이미 들어가 있고, 나머지는 한도가 풀린 뒤 자동으로 이어서 정리해요.

낮은 모델이 정리한 것은 제목·태그가 조금 단순할 수 있어요. 분류가 어색하면 Finder에서 원본 파일을 다른 분류 폴더로 옮기세요(다음 정리 때 보드도 바뀌어요). 낮은 모델이 정리한 것만 보려면:

```bash
python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py find --by lite
```

낮은 모델로 내려가지 않고 한도가 풀릴 때까지 기다리게 하려면:

```bash
python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py ai lower off
```

Claude를 쓴다면 "Gemini가 정리한 거 봐줘"라고 해도 돼요.

</details>

<details>
<summary><b>"자동 정리가 N번 연속 제대로 되지 않았어요" 알림이 왔어요</b></summary>

한 시간마다 하는 정리가 세 번 이상 연달아 실패했다는 뜻이에요(구글 쪽 문제, 인터넷 끊김, 구글 드라이브 로그아웃 등). 터미널에 아래 한 줄을 붙여 넣고 `!` 로 시작하는 줄을 확인하세요. 원인이 사라지면 다음 정리 때 저절로 정상으로 돌아와요.

```bash
python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py check
```

</details>

<details>
<summary><b>알림이 안 와요</b></summary>

**시스템 설정 → 알림 → 스크립트 편집기**에서 알림을 허용하세요. 정리 자체는 알림과 상관없이 돼요.

</details>

<details>
<summary><b>한 시간이 지나도 정리가 안 돼요</b></summary>

맥이 잠자기 중이었다면 깨어난 뒤에 정리돼요. 그래도 안 되면 터미널에 아래 한 줄을 붙여 넣어 상태를 확인하세요. `!` 로 시작하는 줄이 원인이에요.

```bash
python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py check
```

</details>

<details>
<summary><b>"python3이(가) Google Drive의 파일에 접근하려고 합니다"라고 물어요</b></summary>

구글 드라이브를 연결한 경우예요. **허용**을 누르세요. 휴대폰에서 올린 사진을 읽으려면 필요해요.

</details>

<details>
<summary><b>명령어 도구 설치 창을 닫았거나 취소했어요</b></summary>

터미널에서 **Control + C** 를 눌러 멈추고, 2단계의 한 줄을 다시 붙여 넣으세요.

</details>

<details>
<summary><b>터미널 대신 더블클릭으로 설치하고 싶어요</b></summary>

이 페이지 위쪽의 초록색 **Code** 버튼 → **Download ZIP** → 압축을 풀고 `설치.command` 를 더블클릭하세요.
맥이 "확인되지 않은 개발자"라며 막으면 **시스템 설정 → 개인정보 보호 및 보안** 맨 아래의 **그래도 열기**를 누르고 다시 더블클릭하세요.
(그래서 터미널 한 줄이 더 간단해요.)

</details>

---

## 업데이트 · 지우기

- **업데이트**: 2단계의 한 줄을 다시 실행하면 돼요. 레퍼런스·설정·API 키는 그대로예요.
- **지우기**: 터미널에 아래 두 줄을 차례로 붙여 넣으세요(자동 정리 끄기, 키 지우기).

  ```bash
  python3 ~/Library/Application\ Support/ref-sorter/scripts/refsort.py schedule remove
  ```

  ```bash
  security delete-generic-password -s refsort-gemini-api
  ```

  그다음 Finder에서 **⌘ + Shift + G** → `~/Library/Application Support/ref-sorter` 입력 → 그 폴더를 휴지통으로 옮기세요.
  레퍼런스 폴더(`사진/레퍼런스`)는 그대로 남아요.

## 개인정보 · 비용

- 정리할 때마다 레퍼런스 **미리보기(최대 1024px)와 이미지 속 글자, 분류지침이 구글 Gemini로 전송**돼요.
- Gemini API에는 하루 무료 사용 한도가 있어요(모델마다 따로라, 한 모델 한도가 끝나면 다음 모델로 이어서 정리해요). 무료로 쓰면 구글이 보낸 내용을 서비스 개선에 쓸 수 있어요(구글 약관). 민감한 이미지는 넣지 마세요.
- 사진을 한꺼번에 많이 넣어도 한 장에 몇 초씩 쉬어 가며 보내서 분당 한도에 걸리지 않게 해요.
- 원본 사진·분류 정보·보드는 모두 내 맥(그리고 내가 연결한 구글 드라이브 폴더)에만 있어요. API 키는 맥 키체인에만 저장돼요.
- 한도와 약관은 구글 정책에 따라 바뀔 수 있어요.
- **회사·단체에서 쓰려면 PureRef 상용 라이선스가 필요해요**(PureRef 라이선스 3.4항).

---

## Claude로 쓰기 (Claude Code 플러그인)

Claude 유료 요금제를 쓰고 있다면, Claude에게 말로 "정리해줘", "동그라미 나오는 시 찾아줘", "블루톤만 모음 보드 만들어줘"라고 할 수 있어요.

| | A. Claude가 다 함 | C. Claude + Gemini 자동 정리 |
|---|---|---|
| 매시간 정리 | Claude(앱이 켜져 있을 때) | Gemini(맥이 알아서, Claude 사용량 절약) |
| 대화로 찾기·모음 보드·고치기 | 됨 | 됨 |

자동 정리 담당은 **하나만** 켜요. 둘 다 같은 기준(분류지침)을 따라서 분명한 것은 거의 같게 나와요. 애매한 판단과 태그의 섬세함은 Claude가 조금 나아요.

**설치**: 필요한 것 — Claude 데스크톱 앱, 명령어 도구(`xcode-select --install`). 터미널에서:

```bash
claude plugin marketplace add 21ier/ref-sorter
```

```bash
claude plugin install ref-sorter@ref-sorter
```

(Claude Code 안에서는 `/plugin marketplace add 21ier/ref-sorter` → `/plugin install ref-sorter@ref-sorter`)

**처음 설정**: Claude 데스크톱 앱에서 새 세션을 열고 **"레퍼런스 시스템 설정해줘"**. 자동 정리 담당(Claude / Gemini)도 이때 골라요.
나중에 바꾸려면 "자동 정리를 Gemini로 바꿔줘" / "자동 정리를 Claude로 바꿔줘".

**자주 쓰는 말**
- "레퍼런스 정리해줘" · 이미지를 끌어 놓고 "레퍼런스에 추가해줘"
- "#3B5BFD 들어간 것 모아줘" — 이미지 속 글자와 색 코드까지 검색
- "Gemini가 정리한 거 봐줘" · "분류 품질 비교해줘" · "레퍼런스 시스템 점검해줘"
- Discord를 연결했다면 반응으로 알려 줘요: 📥 받음 → ✅ 정리됨 · 🔁 이미 있는 사진이라 건너뜀

**업데이트 · 지우기**: `claude plugin update ref-sorter@ref-sorter` · `claude plugin uninstall ref-sorter@ref-sorter`
(Claude 매시간 예약 작업은 앱의 예약 작업 목록에서 따로 끄거나 지우세요.)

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
