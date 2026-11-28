---
name: ref-sorter
description: 디자인·아이디어 레퍼런스를 특징별로 분류해 PureRef 보드(.pur)로 정리하는 시스템. 사용자가 "레퍼런스 정리해줘", "이거 레퍼런스에 추가해줘", "PureRef 보드 업데이트", "무드보드/모음 보드 만들어줘", "레퍼런스 찾아줘", "레퍼런스 시스템 점검해줘", "레퍼런스(보드) 백업해줘", "레퍼런스 시스템 설정해줘/설치했어", "자동 정리를 Gemini(Claude)로 바꿔줘", "Gemini가 정리한 거 봐줘"라고 하거나, 채팅에 이미지·이미지 링크·아이디어 메모를 올리며 레퍼런스로 넣어 달라고 할 때, 맥 인박스·구글 드라이브 폴더·Discord 채널의 새 레퍼런스를 정리하라고 할 때, 예약 작업이 레퍼런스 정리를 요청할 때 사용한다. Use for sorting design/idea references into PureRef boards.
---

# 레퍼런스 정리 시스템 (PureRef 보드용 · 비공식)

레퍼런스가 들어오는 곳(맥 인박스 · 구글 드라이브 동기화 폴더 · Discord 채널 · 채팅 · 라이브러리 폴더에 직접 넣은 파일)에서
새 항목을 모으고, Claude가 하나씩 보고 분류한 뒤, 분류별 색 그룹으로 정리된 PureRef 보드를 다시 만든다. macOS 전용.

```bash
RS="<이 스킬의 Base directory>/scripts/refsort.py"   # 스킬을 불러올 때 맨 위에 나오는 'Base directory for this skill' 경로로 바꿔 쓴다.
$RS where                                           # Bash 호출마다 RS 줄을 먼저 넣는다(셸 변수는 호출 사이에 유지되지 않음)
```

- `$RS where` 가 "레퍼런스 라이브러리가 아직 없어요"라고 하면 → 아래 **처음 설정**.
- 라이브러리 기본 위치 `~/Pictures/레퍼런스` (`~/.config/refsort/home` 에 기록).
  `00_인박스/` 넣는 곳 · `라이브러리/<분류>/` 원본 · `보드/` 생성 보드 · `분류지침.md` 분류 기준 · `.refsort/` 카탈로그·설정
- 보드: `보드/00_전체.pur` · `보드/<분류폴더>.pur` · `보드/모음/`(요청한 모음) — 분류 → 세부분류로 묶고, 그 안에서
  **왼쪽→오른쪽(그리고 위→아래)으로 갈수록 최신**. 이미지 아래에 작게 `26.11.25  제목` (올린 날짜 + 제목)
  · 단색 위주 이미지(유채색 한 계열이 60% 이상)는 캡션에 `■ #3B5BFD` 색 칩·코드, 컬러·텍스처 분류는 주요 색 최대 5개(어두운→밝은).
    무채색(흰 종이·회색 배경)은 표시하지 않음. 색 코드로도 검색됨(`$RS find "#3B5BFD"`)
  · `보드/00_최근 추가.pur` — 최근 14일 **날짜별 타임라인**(하루에 한 카드, 왼쪽이 오래된 날·오른쪽이 최신, 이미지 아래 작게 `분류  제목`)
- 올린 날짜: Discord는 메시지를 올린 날, 인박스·채팅은 들어온 날, 예전 보드에서 가져온 것은 원래 저장된 날. 고치려면 `$RS relabel <id> --date 2026-11-25`.
- 백업을 켜 두었다면 며칠마다 `00_전체` 를 이미지까지 넣은 파일 하나로 백업 폴더에 저장한다(아래 "백업").

## 처음 설정 (설치하고 한 번)

사용자가 "레퍼런스 시스템 설정해줘", "설치했어"라고 하거나 라이브러리가 아직 없을 때. 단계마다 무엇을 할지 짧게 말하고 진행한다.

1. **확인** — `sw_vers`(macOS 14 이상), `ls /Applications/PureRef.app`(없으면 pureref.com 에서 PureRef 2.1 이상 설치 안내),
   `python3 --version`(없거나 설치 창이 뜨면 `xcode-select --install` 로 Command Line Tools 설치 안내).
2. **라이브러리 만들기** — 위치를 묻는다(기본 `~/Pictures/레퍼런스`). `$RS init` 또는 `$RS --home "<경로>" init` → `$RS check`.
   인박스·보드 폴더, `분류지침.md`(사용자가 고칠 수 있는 분류 기준), `사용법.md` 가 생긴다.
3. **매시간 자동 정리 담당 고르기** — 하나만 고른다(둘 다 켜면 같은 사진을 두 번 분류하려 한다). 차이를 짧게 설명하고 묻는다.
   - **Claude**: 앱의 예약 작업. 앱이 켜져 있고 맥이 깨어 있을 때만 돌고, 실행마다 Claude 사용량을 쓴다. 분류가 가장 꼼꼼하다.
     예약 작업 도구(`create_scheduled_task`)로 이 스킬 폴더의 `templates/hourly-task.md` 본문(맨 위 주석 아래)을 prompt로,
     이름 `ref-inbox-hourly`, 제목 `[매시간] 레퍼런스 인박스 정리`, cron `0 * * * *`. 도구가 없으면 데스크톱 앱에서 하도록 안내한다.
   - **Gemini**: 맥이 알아서(launchd) 돌아 앱이 꺼져 있어도 되고 Claude 사용량을 쓰지 않는다. Gemini API 키가 필요하다(무료 한도 있음).
     키는 채팅으로 받지 않는다 → 사용자가 맥의 '터미널' 앱에서 `python3 "<SKILL_DIR>/scripts/refsort.py" ai setup` 을 실행해
     키를 붙여 넣게 한다(브라우저가 열려 키 만드는 곳으로 안내함). 끝났다고 하면 `$RS ai test` → `$RS schedule install`.
   - **Gemini + Claude 이어 받기**: 평소엔 Gemini, Gemini 하루 무료 한도가 끝난 동안만 Claude 예약 작업이 분류한다.
     Gemini 설정을 마친 뒤 `$RS ai claude on` → Claude 예약 작업도 위처럼 만들어 켜 둔다(평소 실행은 분류 없이 바로 끝남).
   - **없음**: 사용자가 "정리해줘"라고 할 때만 정리한다.
   어느 쪽이든 Claude와의 대화(찾기·모음 보드·분류 고치기·점검)는 그대로 쓴다.
4. **선택** — 하나씩 원하는지 묻는다: Discord 채널(아래 "Discord 채널"), 구글 드라이브 받는 폴더·백업(아래 두 절).
5. **마무리** — 인박스 경로, 보드 경로(`보드/00_전체.pur`), "이미지를 인박스에 넣고 '레퍼런스 정리해줘'"를 알려 준다.

## 기본 흐름 (매번 이 순서)

1. **모으기** — `$RS ingest`. Discord 채널, 소스 폴더, 라이브러리 폴더에 직접 넣은 파일까지 대기 목록에 올린다.
   `!` 로 시작하는 줄(경고)은 보고에 포함한다. (채팅으로 받은 것은 아래 "채팅으로 들어온 레퍼런스"대로 먼저 `$RS add`)
2. **기준 읽기** — `$RS taxonomy` 를 실행하고, 첫 줄의 **`분류지침.md` 를 Read로 읽는다**(이번 세션에서 이미 읽었으면 생략).
   taxonomy에는 분류별 설명·경계(아님)·**쓰는 중인 세부분류**·권장 세부분류가 나온다.
3. **보기** — 이미지 항목은 `preview=` 를 Read로 직접 본다. 추측으로 분류하지 않는다.
   - `ocr="…"` 은 이미지 속 글자(Apple Vision). 글 레퍼런스의 내용·제목 파악에 쓰되, 분류 판단은 이미지를 보고 한다.
   - `kind=video` 는 영상(mp4·mov·m4v). `preview=` 는 영상의 대표 장면(10% 지점, 최대 3초)이고 길이가 함께 나온다.
     대표 장면·파일 이름·hint 로 분류한다(모션이 포인트면 `3d-motion` 의 '모션 스틸'). 보드에는 ▶ 표시된 장면 + 캡션의 '▶ 영상 열기' 링크.
   - `category=… (사용자가 폴더로 지정)` 이 있으면 그 분류를 그대로 쓴다(라이브러리 폴더에 직접 넣은 파일).
   - `hint`(인박스 하위 폴더, Discord에 함께 쓴 글)와 사용자가 채팅에서 한 말은 강한 단서다.
4. **라벨** — 지침대로 JSON 배열을 임시 파일(스크래치패드 등)에 쓴다:
   ```json
   [{"id": "ab12cd34ef56", "category": "ui", "subcategory": "모바일 앱", "title": "핀테크 앱 홈 화면",
     "tags": ["카드형", "그라디언트", "리스트"], "mood": ["깔끔한", "친근한"],
     "note": "자산 요약 카드와 거래 리스트의 위계", "project": ""}]
   ```
5. **반영** — `$RS apply <라벨파일>`. 원본을 `라이브러리/<분류>/`로 옮기고 보드를 다시 만든다.
   `! 지침 확인 · …` 경고가 나오면 판단해서 고친다: 특히 "새 세부분류 — 비슷한 기존 것: X"면 `$RS relabel <id> --subcategory X`.
6. **보고** — 분류별로 들어간 제목, `확인필요` 항목과 이유, 보드 경로 `보드/00_전체.pur`.

대기 항목이 40개를 넘으면 40개씩 나눠 처리한다(나머지는 다음 차례에 그대로 남는다).

## 채팅으로 들어온 레퍼런스

- **파일 경로가 보이는 첨부/드래그**: `$RS add "<경로1>" "<경로2>" ...` (원본은 그대로 두고 복사)
- **경로 없이 붙여넣은 이미지**: 사용자에게 파일을 인박스에 넣거나 채팅에 파일로 끌어 달라고 하거나,
  방금 복사한 이미지라면 동의를 받고 `$RS add --clipboard`. 저장 뒤 미리보기를 보고 채팅의 이미지와 같은지 확인한다.
- **URL**: 사용자가 준 URL만 `$RS add "<url>"`. 이미지 주소는 그대로, 웹페이지는 대표 이미지(og:image)를,
  둘 다 안 되면(로그인 필요·차단) 링크 노트로 들어온다.
- **텍스트 아이디어**: `$RS add --text "<사용자가 쓴 내용 그대로>"`
- 사용자가 분류를 지정하면("이건 브랜딩으로") 그 말이 우선한다. 그다음 기본 흐름 2~6단계.

## Discord 채널 (선택)

사용자가 만든 봇이 지정 채널의 새 메시지를 REST API로 읽는다. 연결돼 있으면 `ingest` 가 매번 먼저 확인한다.
- 첨부 이미지 → 이미지 / 이미지 링크·대표 이미지가 있는 페이지 → 이미지 / 그 밖의 링크 → 링크 노트 / 글만 → 아이디어 메모
- 함께 쓴 글은 `hint`. 가져오면 📥, `apply` 로 정리되면 ✅ 반응. 첨부를 받다 실패하면 다음 정리 때 다시 시도(3번까지).
- 이미 있는 레퍼런스와 같은 파일·같은 이미지면 넣지 않고 🔁 반응(`! … 건너뛰었어요 ('제목', id=…)` 경고). 보고에 그 제목을 적는다.
  사용자가 "왜 정리 안 됐어?"라고 하면 먼저 이 경우인지 본다.
- 봇 메시지는 무시. `authors` 가 설정돼 있으면 그 사용자의 메시지만.
- 연결(봇은 사용자마다 직접 만든다. 토큰은 사용자가 직접 다룬다 — **채팅으로 토큰을 받지 말 것**):
  1. 사용자가 Developer Portal에서 앱·봇 생성, **Message Content Intent** 켜기, 봇 초대
     (`https://discord.com/oauth2/authorize?client_id=<애플리케이션 ID>&scope=bot&permissions=66624`)
  2. 토큰을 클립보드에 복사한 상태에서 `security add-generic-password -U -a "$USER" -s refsort-discord-bot -w "$(pbpaste | tr -d '[:space:]')"`
  3. `$RS discord setup "<채널 링크>" [--author <사용자 ID>] [--backfill 20]` (사용자 ID: Discord 개발자 모드 켜고 프로필 → ID 복사)
- 확인 `$RS discord status` · 즉시 가져오기 `$RS discord sync` · 끊기 `$RS discord remove "<채널 링크>"`
- 오류: "토큰이 올바르지 않아요"(401) → 토큰 재저장, "권한이 없어요"(403) → 채널 권한, "내용이 비어 있는 메시지" → Message Content Intent.

## 구글 드라이브 (선택)

- **Google Drive 데스크톱 앱**(설치·로그인 필요)이 동기화하는 폴더를 소스로 연결한다:
  `$RS sources detect-drive` → 사용자가 드라이브에 받는 폴더를 만든다(예: `PureRef Inbox`) →
  `$RS sources add drive "<내 드라이브 경로>/PureRef Inbox" --after archive`
- 연결되면 휴대폰 Google Drive 앱이나 drive.google.com 에서 그 폴더에 올린 것이 다음 `ingest` 때 들어온다(`source=drive`).
  처리한 원본은 지우지 않고 같은 폴더의 `_정리됨/` 으로 옮긴다. 하위 폴더 이름은 `hint`.
- 드라이브 파일은 맥에서 '온라인 전용'으로 있다가 읽을 때 내려받아진다. 못 받으면 `! 아직 읽지 못한 파일` → 다음 정리 때 다시 시도.
  `! 소스 폴더가 없어요 → drive` 는 보통 드라이브 앱이 꺼졌거나 로그아웃된 것.
- 드라이브 전체·백업 폴더와 겹치는 곳은 소스로 쓸 수 없다(거부됨).
- 드라이브 커넥터(MCP) 다운로드는 파일을 base64로 대화에 넣으므로 이미지에는 쓰지 않는다.

## 백업 (선택, 구글 드라이브 권장)

- 켜기: `$RS backup setup "<내 드라이브 경로>/PureRef Backup" --every 3 --keep 5` → `$RS backup now` 로 첫 백업.
- 켜 두면 `ingest`(매시간 작업 포함)가 기한이 지났을 때 자동으로 전체 보드를 **이미지까지 넣은 파일 하나**
  (`00_전체_YYYY-MM-DD.pur`)로 저장하고, 보관 개수를 넘는 오래된 백업을 지운다(드라이브 휴지통에 30일). 이 이름 형식이 아닌 파일은 건드리지 않는다.
- `$RS backup` 상태 · `$RS backup now` 지금 백업 · `$RS backup setup …` 바꾸기 · `$RS backup off` 끄기
- `ingest` 출력의 `백업 완료: …` 줄은 보고에 한 줄로 넣고, `! 백업 실패` 는 경고로 보고한다(다음 정리 때 다시 시도).
- 백업은 보드만이다. 원본 파일(`라이브러리/`)과 분류 정보(`.refsort/catalog.json`)는 맥에만 있다.

## 자동 정리 담당 (Claude / Gemini)

- `$RS ingest` 출력에 `자동 정리 담당: Gemini` 줄이 있으면 Gemini(launchd `com.ref-sorter.auto`)가 매시간 정리 중이다.
  그때 예약된(무인) Claude 실행은 분류하지 않고 끝낸다. 사용자가 대화에서 "정리해줘"라고 하면 Claude가 바로 분류해도 된다
  (같은 폴더를 함께 써도 안전하다: 먼저 끝난 쪽 결과가 들어가고 다른 쪽은 그 항목을 건너뛴다).
- Gemini로 바꾸기: (키가 없으면) 사용자가 터미널 앱에서 `ai setup` → `$RS schedule install` → Claude 매시간 예약 작업 끄기
  (`update_scheduled_task` enabled=false, 안 되면 앱의 예약 작업 목록에서 끄도록 안내).
- Claude로 바꾸기: `$RS schedule remove` → Claude 매시간 예약 작업 켜기(없으면 처음 설정 3번처럼 만든다).
- Gemini 한도가 끝나면 Claude가 이어서("한도 다 쓰면 Claude로 넘겨줘"): `$RS ai claude on` + Claude 매시간 예약 작업 켜기.
  한도가 끝난 동안(`ai.quota_until` 까지)만 `ingest` 가 `자동 정리 담당: Claude` 줄을 찍고, 예약 작업은 그때만 분류한다.
  앱이 꺼져 있으면 한도가 풀린 뒤 Gemini가 이어서 한다. 끄기: `$RS ai claude off`(예약 작업도 끄면 Claude 사용량 0).
- Gemini가 정리한 것 점검("Gemini가 정리한 거 봐줘"): `$RS find --by gemini --json` 을 읽고 어색한 것을 `relabel`.
- 분류 품질 비교: `$RS ai compare --limit 8` — Claude가 분류한 이미지 몇 개를 Gemini에게 다시 맡겨 나란히 보여 준다
  (라이브러리는 바뀌지 않고, 무료 한도를 그만큼 쓴다).
- 상태: `$RS ai`, `$RS schedule`, `$RS check`. Gemini 쪽 기록은 `<라이브러리>/.refsort/auto.log`.
- Claude 없이 쓰는 사람에게는 README 의 "B. Claude 없이 쓰기"(설치 한 줄)를 안내한다.

## 수정 · 검색 · 모음 · 점검

```bash
$RS find "동그라미"                     # 제목·태그·세부분류·메모 + 이미지 속 글자(OCR)까지 검색
$RS find --category ui --tag 미니멀
$RS relabel <id> --category branding --subcategory 로고 --title "..." --add-tags "a,b"
$RS board --name "프로젝트 A 무드" --ids id1,id2   # 또는 --query / --category / --tag, 공유용은 --embed
$RS remove <id>                         # 원본은 휴지통으로 (사용자 확인 후)
$RS status                              # 분류별 개수
$RS check                               # 시스템 점검: 원본 누락, 대기, 확인필요, Discord, 소스 폴더, 백업, 보드 상태
$RS reindex                             # 예전 항목의 OCR·중복 서명 채우기
$RS render                              # 보드 미리보기 PNG (아래 주의)
```
- "OO 느낌만 모아줘"는 `find --json` 결과를 읽고 의미가 맞는 id를 골라 `board --ids` 로 만든다.
- 사용자가 Finder에서 파일을 다른 분류 폴더로 옮기면 다음 `ingest` 때 분류가 그 폴더로 바뀐다(보드도 다시 생성).

## 예약 실행(무인)일 때

1. `$RS ingest` 결과에 "분류 대기 0개"가 있으면 한 줄로 보고하고 끝낸다(`!` 경고나 `백업 완료` 줄이 있었다면 그것만 덧붙임).
2. 있으면 질문하지 않고 기본 흐름대로 모두 분류·반영한다. 애매하면 `확인필요` 태그.
3. `render` 는 하지 않는다(PureRef 창이 뜰 수 있음). 결과를 짧게 요약한다.

## 지켜야 할 것

- **보드를 사용자 PureRef에서 자동으로 열지 않는다**(`open` 금지). 경로만 알려 주고 사용자가 더블클릭하게 한다.
  Finder에서 보여 주기만 할 때는 `open -R <보드 경로>`.
- `보드/` 의 보드는 매번 새로 생성된다. PureRef가 그 위에 직접 저장한 보드는 덮어쓰지 않고 `보드/_백업/` 으로 옮겨진다.
  손으로 다듬을 보드는 PureRef에서 "다른 이름으로 저장"하도록 안내한다.
- `render` 는 사용자 설정과 분리된 별도 PureRef 인스턴스로 PNG를 만든다. 미리보기가 필요하거나 검증할 때만.
- 사용자 파일을 지우지 않는다. 인박스 원본은 라이브러리에 같은 파일이 저장된 뒤에만 옮겨지고, 중복(같은 파일이나 픽셀이 같은 이미지)은 `_중복/` 으로 옮겨진다.
- 다운로드는 사용자가 채팅에 준 URL과 사용자가 연결한 Discord 채널에 올라온 것만. 클립보드는 동의했을 때만.
- Discord 봇 토큰은 키체인(`refsort-discord-bot`)에만 있다. 출력하거나 파일·채팅에 옮기지 않는다.
- 레퍼런스 원문(시·글)을 보고나 메모에 길게 옮기지 않는다. 제목과 짧은 요약만.

## 설정 바꾸기

- 분류 기준 문서: `<라이브러리>/분류지침.md` (사용자가 고칠 수 있음. 없으면 `$RS init` 이 기본값으로 만듦)
- 설정 파일: `<라이브러리>/.refsort/config.json`
  - `categories`: id·label·folder·color(`#rrggbb`)·desc·subs(권장 세부분류)·not(경계)·order(이 분류만 `"color"`/`"date"`, 기본은 컬러·텍스처만 색 순).
    새 분류는 항목 추가 후 `$RS init` → `$RS build`.
    기존 분류의 `folder` 를 바꿀 때는 폴더를 함께 옮기고 catalog.json 의 `file` 경로도 고쳐야 하므로 신중히.
  - `boards_options.images`: `"link"`(기본, 가벼움) / `"embed"`(이미지를 보드 안에 넣음)
  - `boards_options.captions`: `"date+title"`(기본) / `"date"` / `"none"` · `order`: `"date"`(기본, 왼쪽→오른쪽 = 오래된→최신) / `"color"`(색 순)
    · `recent_style`: `"timeline"`(기본) / `"category"` · `layout.caption_scale`(캡션 글자 크기, 기본 1.3)
  - `discord.react` 📥 · `react_done` ✅ · `react_dup` 🔁 (빈 문자열이면 그 반응을 달지 않음)
  - `ocr`: 이미지 속 글자 인식 끄기/켜기 · `layout`: block_width, row_height, columns …
- 라이브러리를 옮기려면 폴더째 옮긴 뒤 `$RS --home "<새 경로>" init` → `$RS build`.
