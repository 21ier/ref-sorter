# ref-sorter — 개발 문서

이 플러그인을 **고치거나 기능을 더할 때** 먼저 읽는 문서. (쓰는 법은 SKILL.md, 설치는 README.md)
저장소: https://github.com/21ier/ref-sorter

## 배포 방침 (2026-11-30 결정, 1.8.0~)
- 공개 제품, 맥 먼저(윈도우는 반응을 본 뒤). 배포·안내는 **Claude 플러그인 전용**: README·SKILL·소개글에서 Gemini를 뺐고,
  Claude 없이 쓰는 설치(`install.sh`·`설치.command`)는 저장소에서 지웠다. Gemini 코드(`ai`·`auto`·`schedule`·`setup`)는 엔진에
  남아 있다 — 관리자 개인 맥이 쓰고(아래 'Claude 먼저'), 예전에 Gemini로 설치한 사용자의 것도 그대로 돈다. 새로 권하지 않는다.
- 릴리스 단위 배포(태그 `vX.Y.Z` + GitHub 릴리스 노트). 문의는 GitHub Issues 하나. 저장소에 자동 시험(Actions)은 두지 않는다.
- **main = 배포**: 플러그인 마켓플레이스는 main 을 받으므로, 개발 중 커밋은 main 에 올리지 않는다(로컬에서 고치고 시험).
  릴리스할 때만 main 에 올리고 바로 태그·릴리스 노트(`gh release create vX.Y.Z --target <커밋> --notes-file …`).
  예약 작업 템플릿을 바꾼 릴리스는 노트에 "예약 작업 다시 만들기" 안내를 넣는다.

## 구성
| 무엇 | 위치 |
|---|---|
| 플러그인·마켓플레이스 매니페스트 | `.claude-plugin/plugin.json` (`"skills": ["./"]` — 이 폴더 자체가 스킬), `.claude-plugin/marketplace.json` (`source: "./"`) |
| 스킬 지침 | `SKILL.md` — 스킬 이름 `ref-sorter:ref-sorter`. 엔진 경로는 스킬의 Base directory 기준(설치 위치가 사람마다 다름) |
| 엔진 | `scripts/refsort.py` (CLI 전부), `scripts/purfile.py` (.pur 쓰기), `scripts/refimg.swift` → `scripts/refimg` (ImageIO·Vision 도우미) |
| 도우미 바이너리 | `scripts/refimg` 유니버설(arm64+x86_64, macOS 14+), `scripts/refimg.sha256` = 소스 도장. `bin/` 에 두지 않는다(플러그인은 `bin/` 을 PATH에 올림). 도장이 소스와 같으면 그대로 쓰고, 다르면 `swiftc` 로 다시 빌드(실패해도 기존 바이너리가 있으면 계속 씀) |
| 템플릿 | `templates/분류지침.md` (init 때 라이브러리에 복사 — 사용자가 고치는 사본), `templates/hourly-task.md` (매시간 예약 작업 prompt) |
| 개발 도구 | `dev/build_refimg.sh` (유니버설 빌드+도장), `dev/mock_discord.py` (가짜 Discord API), `dev/mock_gemini.py` (가짜 Gemini API) |
| (지움, 1.8.0) Claude 없이 쓰는 설치 | `install.sh` (터미널 한 줄 `curl …` 을 bash 로 파이프, 받은 폴더에서도 동작), `설치.command` (더블클릭 → install.sh) |

라이브러리(사용자 데이터)는 플러그인 밖에 있다: 기본 `~/Pictures/레퍼런스` (포인터 `~/.config/refsort/home`) —
`00_인박스/`, `라이브러리/<분류>/`, `보드/`, `분류지침.md`, `사용법.md`(GUIDE_TEXT로 생성), `.refsort/`(config.json, catalog.json,
pending.json, seen.json, discord_state.json, display_info.json, previews/, staging/, display/, sigs/, renders/).
설정·상태는 전부 라이브러리 쪽이라 플러그인을 업데이트해도 사용자 데이터는 그대로다.

## .pur 형식 메모 (PureRef 2.1.x 가 저장한 보드와 호환되도록 맞춘 내용)
- PureRef가 **읽는** 보드는 SQLite(autosave 형식): `PRAGMA application_id=940753918`, `user_version=200101`, `auto_vacuum=1`.
  PureRef가 **저장한** 보드는 다른 컨테이너(헤더 "2.1" + 페이지) → 우리는 쓰지 않고, 생성 보드에 덮여 있으면 `protect_board`가 `보드/_백업`으로 옮김.
- 복합 값(QTransform, QRectF, QPainterPath, BigRational)은 Qt5 타입 ID의 QVariant를 QDataStream(big endian)으로 직렬화해 **Latin-1 TEXT**로 저장.
- 이미지 아이템은 원점 중심(image_transform = translate(-w/2,-h/2)), image_bounds = 크롭 경로. data가 NULL이면 source 경로에서 읽음(링크 모드).
- 노트 text = HTML(Qt rich text), 색은 `"#rrggbb"`/`"#aarrggbb"` 문자열. 그룹 background_color도 같은 형식. 자식 아이템 transform은 부모 기준 좌표(캡션 노트를 이미지의 자식으로 붙임 → 함께 움직임).

## 흐름
`ingest` (discord_sync → 소스 폴더 → scan_library: 라이브러리 폴더 직접 넣기/Finder 이동 → maybe_backup) → pending(+preview, OCR, 색 분석, 픽셀 서명)
→ Claude가 분류지침대로 라벨 JSON → `apply`(canonical_sub, check_label 경고, 원본 이동, Discord ✅) → `build_all`
보드: 분류 카드(skyline 배치) 안에 세부분류 줄, 줄은 justified rows. 정렬: 기본 날짜순(왼→오 = 오래된→최신), 분류별 `order:"color"` 가능(컬러·텍스처).
캡션(이미지의 자식 노트): `올린 날짜  제목` + 단색 위주/컬러 분류면 `■ #HEX`. `00_최근 추가`는 날짜별 타임라인(왼쪽 오래된 날).

### 여러 실행이 한 라이브러리를 함께 쓸 때
- `Lib.locked()` 는 잠금을 얻은 뒤 config·catalog·pending·seen 을 디스크에서 다시 읽는다(`reload`). 프로세스가 시작할 때 읽은 값은
  몇 분 묵었을 수 있어서(Gemini 는 분류에 몇 분 걸림), 그대로 저장하면 다른 실행의 결과를 덮어쓴다. 잠금 안에서만 상태를 바꾼다.
- `apply` 는 보드도 잠금 안에서 만든다. 다른 실행이 먼저 정리한 항목은 `대기 목록에 없는 id` 로 건너뛴다.
- `build_all` 의 `state.last_build` 저장은 디스크 값에 합쳐서 쓴다(잠금 밖에서도 불릴 수 있음).

### 영상 (1.3)
- `VIDEO_EXT` = mp4·mov·m4v → kind `video`. `refimg frame <영상> <frame.jpg> <poster.jpg>`(AVFoundation)이 10% 지점(최대 3초)의 장면과
  ▶ 배지를 얹은 포스터를 만든다. 장면으로 미리보기·OCR·색 분석, 포스터는 `.refsort/posters/<id>.jpg`.
  item 의 `file` 은 원본 영상(라이브러리로 옮김), `w/h` 는 장면 크기, `duration`(초), `format` JPG.
- 보드: `display_file` 이 영상이면 포스터를 쓴다(없으면 다시 만듦). 캡션에 `<a href="file://…">▶ 영상 열기 · m:ss</a>`(`video_link`).
  픽셀 중복 검사는 하지 않는다(같은 파일은 md5 로 걸러짐). Discord 첨부도 받는다.
- 시험: `swiftc -O -o mtv dev/make_test_video.swift && ./mtv out.mp4 3` 로 3초 영상을 만들어 인박스에 넣는다.

### 중복
- 같은 파일(md5 앞 12자리 = id)이나 64×64 픽셀 서명이 같은 이미지(크기 같고 최대 차이 ≤ 12)는 넣지 않는다.
- Discord 메시지는 📥 받음 · ✅ 정리됨 · 🔁 중복이라 건너뜀(config `discord.react`/`react_done`/`react_dup`). 경고에 기존 레퍼런스 제목을 붙인다.

### 백업 (`maybe_backup` ← `ingest` 끝, 잠금 안에서)
- 기한: `state.last_backup` + `every_days` − 30분(매시간 실행의 1~2분 지터 때문에 한 시간씩 밀리지 않게). 실패하면
  `last_backup_error` 를 남기고 `! 백업 실패` 줄 → 다음 정리 때 다시 시도. 성공하면 지움.
- 만들기: `build_board(embed=True)` 로 `.refsort/backup-*/` 에 먼저 쓰고 → 백업 폴더에 `.<이름>.part` 로 복사 → `os.replace`.
- 정리: `backup_files` 가 `<master>_YYYY-MM-DD.pur` 만 고른다. 드라이브가 파일 이름을 NFD로 돌려줄 수 있어 NFC로 맞춰 비교.
  `os.remove` 는 드라이브 휴지통으로 간다. 그 밖의 파일은 절대 건드리지 않음.
- 원본·분류 정보(1.6.0, `backup.originals` 기본 true): `backup_originals` 가 `원본/<id><ext>` 로 복사(크기만 비교 — 드라이브의
  온라인 전용 파일을 내려받지 않음, 이름이 id 라 relabel·Finder 이동에도 다시 복사 안 함, 지우지 않음). `backup_meta` 가
  catalog·config·seen·discord_state·분류지침을 `분류정보_<날짜>.zip` 으로 — 보드와 같은 개수만 남김(`meta_files`, NFC 정렬).
  `backup restore` 는 빈 라이브러리에만: zip 의 catalog·상태·분류지침을 넣고, 설정은 sources·ai·state 빼고 되돌리고, 원본을 catalog 경로로
  복사(있는 파일은 그대로) → `reindex`(중복 검사 서명) → `build_all`. 시험: 가짜 드라이브에 백업 → 새 라이브러리에 restore → catalog·md5 비교.
- 연속 실패 알림(1.7.0): `auto` 가 끝날 때 `run_health` — 이번 실행이 멈췄거나(예외, 로그에 Traceback, 종료 코드 1) Gemini 오류
  (`ai.last_error` 가 이번 실행 시각 이후)나 백업 실패를 남겼으면 `state.auto_fail_streak` +1, 아니면 지움. 하루 한도로 멈춘 건 셈하지 않는다.
  3번 연속이면 `alert_once("streak")`(하루 한 번). `check` 에 연속 실패 경고. 시험: 가짜 Gemini 의 `busy` 로 모든 모델 503.
- 막아 둔 것: 백업 폴더가 소스 폴더·라이브러리와 겹치면 `backup setup` 거부, 소스가 백업 폴더와 겹치거나 드라이브 전체면 `sources add` 거부.

### 구글 드라이브 폴더의 특성
- 맥의 드라이브 파일은 대부분 '온라인 전용'(`stat -f %Sf` → `compressed,dataless`). Python `open`/`shutil.copy2` 로 읽으면
  자동으로 내려받아진다. 읽기 실패(OSError)는 `unreadable` 로 모아 `! 아직 읽지 못한 파일` 로 보고하고 다음에 다시.
- `apply` 뒤 원본을 `_정리됨/` 으로 옮기다 실패해도 멈추지 않는다(다음 `ingest` 가 중복으로 찾아 옮김).
- 경로에 `/Library/CloudStorage/` 가 있으면 경고에 "드라이브 앱 실행·로그인 확인" 안내가 붙는다(`cloud_hint`).

## Claude 없이: Gemini API 모드 (1.8.0부터 배포 안내에서 뺌 — 관리용)
- Claude 먼저(1.8.0, `ai first claude`): Claude 예약 작업이 정리하고, launchd 의 `auto` 는 `gemini_cutoff` 로
  `CLAUDE_GRACE_MIN`(70분) 넘게 대기한 항목만 맡는다. Claude 의 `ingest`·`apply`(auto 가 아닌 호출)는 `state.claude_seen` 을 남기고,
  그게 `CLAUDE_BUSY_MIN`(20분) 안이면 Gemini 는 쉰다. 이 모드에선 `claude_backup`·`lower_models` 가 꺼진 것처럼 동작한다.
  `ingest` 는 `자동 정리 담당: Claude` 줄, 알림은 'Claude가 정리하지 못한 … Gemini가 대신'.
- `setup` (install.sh 가 부름): 엔진을 `~/Library/Application Support/ref-sorter/{scripts,templates}` 에 복사 → PureRef 확인 → `init`
  → `ai_setup`(키 숨김 입력, `pick_gemini_model` 로 키 검증, 키체인 `refsort-gemini-api`) → `install_agent`(launchd) → (선택) 드라이브 `레퍼런스 인박스`·`레퍼런스 백업`.
  다시 실행하면 프로그램만 바뀌고 라이브러리·설정·키는 그대로.
- `auto --log --notify` = `ingest` + `run_autolabel`(40개씩 최대 5번). launchd `com.ref-sorter.auto`: 60분마다 + 로그인할 때,
  `/usr/bin/python3 <APP_DIR>/scripts/refsort.py --home <라이브러리> auto --log --notify`. 로그 `.refsort/auto.log`(1MB 넘으면 .1 로), launchd 자체 출력 `auto-launchd.log`.
- `run_autolabel`: 대기 항목마다 generateContent 한 번 — systemInstruction = AI_RULES + 분류 목록(쓰는 중·권장) + 사용자 분류지침.md 전문,
  user parts = 항목 설명(이름·출처·힌트·OCR 600자·색) + 미리보기 inlineData. `responseSchema`(category enum = 분류 id)로 JSON 강제.
  confidence < 0.6 이면 `확인필요`. 요청 사이 `ai.delay`(기본 6초, 무료 등급 분당 한도).
  모델: `choose_model` 이 후보(Flash: `-latest` 별칭 → 가장 새 안정판 → 프리뷰, 그다음 Lite)에 짧은 요청을 하나씩 보내
  지금 응답하는 첫 모델을 쓴다. 실패한 모델은 `ai.model_skip` 에 쉬게 함(404·무료 한도 0 은 30일, 503·시간 초과는 6시간).
  하루에 한 번(`ai.model_checked`) 다시 골라 더 좋은 모델이 돌아왔으면 바꾼다. 분류 중 모델이 사라지거나(404) 바쁘거나(503)
  응답이 없으면(60초) 그 모델을 쉬게 하고 다음 모델로 이어 간다(한 항목에 최대 2번). 2026-11 실제로: 2.5 모델은 새 사용자에게 404,
  최신 3.5~3.8·flash-latest 는 수요가 몰려 503·무응답, 3-flash-preview·flash-lite 계열은 응답.
  오류: 분당 한도 429 → 기다렸다 다시(간격 늘림) ·
  (분당 한도면 남은 요청 간격을 1.5배·최소 10초로) · 하루 한도 429(QuotaFailure 의 quotaId 에 PerDay, 또는 메시지에 per day)
  → 다시 시도하지 않고 멈춘 뒤 `ai.quota_until`(태평양 시간 자정+5분을 현지 시각으로)까지 API 를 부르지 않음 ·
  응답 거부(SAFETY)·읽을 수 없는 답 → `ai_fallback_label`(기타·확인필요) · 키 오류 → 멈추고 `ai.last_error` 기록(다음 실행에서 다시).
  라벨은 임시 JSON 으로 `cmd_apply` 에 넘겨 Claude 경로와 똑같이 반영한다.
- 자동 정리 담당: `gemini_auto_on` = ai.provider 가 gemini 이고 launchd plist 의 `--home` 이 이 라이브러리. 그러면 `ingest` 가
  `자동 정리 담당: Gemini` 줄을 찍고(JSON 은 `auto_sorter`), 예약 작업 템플릿은 그 줄을 보면 분류하지 않고 끝난다.
- 낮은 모델로 이어 가기(1.5.0, 기본): 하루 한도 429 가 나면 그 모델만 `ai.model_daily`(모델→다음 리셋 시각)에 쉬게 하고
  `choose_model(exclude=)` 로 다음 후보(Flash → 오래된 Flash → Lite)로 바꿔 같은 항목을 다시 보낸다(항목당 최대 4번). 남은 후보가 모두
  하루 한도면 `choose_model` 이 `daily` 를 올려 예전처럼 `quota_until` 까지 기다린다. 쉬던 모델의 리셋 시각이 지나면 다음 실행 첫머리에서
  다시 고른다(`back_up`). `lower_models_on` = `ai.lower_models` 가 false 가 아니고 Claude 이어 받기가 꺼져 있을 때(`ai lower on|off`).
  분류한 모델은 catalog `labeled_by` 에 남는다(`find --by lite` — `--by` 는 부분 일치). 남은 후보 중 바쁜 모델(`model_skip` 이
  리셋 전에 끝남)이 있으면 `daily` 대신 `retry` 로 끝내 다음 실행에서 다시 고른다(그동안 한도를 쓴 모델엔 묻지 않음).
  시험: `dev/mock_gemini.py` 의 `daily_models` 파일(`<모델> <N>` 줄 → 그 모델만 N번 답한 뒤 한도), `busy` 파일(503).
- Claude 없이 설치(`setup`)는 라이브러리의 `사용법.md` 를 Gemini판(`GUIDE_TEXT_GEMINI`: 터미널 명령·하루 한도)으로 쓴다.
  `write_gemini_guide` 는 이 도구가 쓴 안내(Claude판은 모든 버전에 `(Claude 앱이 켜져 있을 때)` 가 있음)만 바꾸고, 지금 Claude판과
  다른 사본은 `.refsort/사용법-이전.md` 에 남긴다. 사용자가 쓴 파일은 건드리지 않는다. 빈 보드 안내 글도 Claude 없이 맞게 씀.
- Claude 이어 받기(1.4.0, README 에는 안 적음 — 저장소 사용자는 낮은 모델로 이어 가기가 기본): `ai.claude_backup`(`ai claude on|off`). `claude_turn` = 그 값 + `gemini_auto_on` + `ai.quota_until` 이 미래.
  그동안 `ingest` 는 Gemini 줄 대신 `자동 정리 담당: Claude` 줄(JSON `auto_sorter: "claude"`)을 찍고, 템플릿은 그 줄이면 분류한다.
  한도 소진 메시지·알림은 `quota_note` 하나에서 만든다. 한도가 풀리는 순간 Claude 와 Gemini 가 같은 항목을 잡아도 `apply` 는
  잠금 안에서 대기 목록에 있는 것만 반영하므로 늦은 쪽은 "대기 목록에 없는 id" 로 건너뛴다(Gemini 한도만 조금 더 씀).
- launchd 는 `APP_DIR` 사본을 돌린다(플러그인 폴더는 업데이트 때 바뀜). `schedule install` 이 사본을 만들고, 그 뒤로는
  `sync_app_copy` 가 매 명령마다 `ENGINE_VERSION`(같으면 내용)을 비교해 Claude 쪽 엔진이 더 새로우면 사본을 갱신한다.
- 분류한 쪽: catalog 의 `labeled_by` (`claude` / `gemini:<모델>`) — `find --by gemini`. `ai compare` 는 Claude 가 분류한 이미지를
  Gemini 에게 다시 맡겨 나란히 보여 줄 뿐 아무것도 바꾸지 않는다.
- 상태: config `ai` {provider, model, schedule_minutes, delay, last_run, last_error, quota_until, alerted} — `ai_save` 가 잠금 안에서 디스크 값을 다시 읽어 합친다.
- 멈춰도 그때까지 받은 라벨은 `cmd_apply` 로 반영돼 보드에 바로 그려진다(나머지는 대기로 남아 다음 실행에서 이어감).
- 알림(`--notify`): 정리된 게 있을 때마다 한 번, 문제(키·하루 한도)는 `alert_once` 로 종류별 하루 한 번.
- install.sh: 명령어 도구가 없으면 `xcode-select --install` 을 띄우고 설치가 끝날 때까지 10초마다 확인하다 이어서 진행(최대 1시간).
- 명령: `ai status|setup|test|off`, `schedule status|install|remove [--every 분]`, `autolabel`, `auto`.

## 테스트 (사용자 데이터 건드리지 않기)
```bash
export REFSORT_POINTER=<스크래치>/pointer REFSORT_NO_SYSTEM_TRASH=1   # 실제 ~/.config 포인터·휴지통 보호
RS=<이 저장소>/scripts/refsort.py; H=<스크래치>/testhome
$RS --home "$H" init && cp 이미지들 "$H/00_인박스/" && touch -t 202601010000 "$H/00_인박스/"*   # 3초 이내 수정 파일은 건너뜀
$RS --home "$H" ingest → 라벨 JSON 작성 → $RS --home "$H" apply labels.json → $RS --home "$H" render --out x.png → 이미지 확인
```
- Discord: `dev/mock_discord.py <루트> <포트>` + `REFSORT_DISCORD_API=http://127.0.0.1:<포트>/api/v10 REFSORT_DISCORD_TOKEN=TESTTOKEN`
  (루트에 messages.json, cdn/ 파일. 채널 ID 112233445566778899, 길드 998877665544332211). 봇이 단 반응은 `<루트>/reactions.log`.
  중복 시험: 같은 파일(📥 없이 🔁), `sips -s format png` 로 다시 저장한 같은 사진(🔁), 새 사진+중복 한 메시지(📥+🔁).
- 구글 드라이브 흉내: `<스크래치>/fake/Library/CloudStorage/GoogleDrive-test/내 드라이브/PureRef Inbox` 를 만들어
  `sources add drive … --after archive` (경로에 CloudStorage 가 있어야 드라이브 전체 거부·`cloud_hint` 도 시험됨). `chmod 000` 파일로 읽기 실패 시험.
- 백업: `backup setup <가짜 드라이브>/PureRef Backup --keep 2` → `ingest`(첫 백업) → config.json 의 `state.last_backup` 을
  2일 23시간 전(기한 아님)·2일 23시간 40분 전(기한)으로 바꿔 `ingest`. 오래된 날짜 이름 파일(NFD 이름 하나)과 다른 파일을 넣고 `backup now` 로 정리 확인.
  자체 포함 확인은 테스트 라이브러리의 `라이브러리/` 를 잠시 다른 이름으로 바꾸고 백업 보드를 `render`.
- `render`는 사용자 설정과 분리된 PureRef 인스턴스(HOME/CFFIXED_USER_HOME/TMPDIR 교체)로 PNG를 만든다. 사용자의 열린 PureRef엔 영향 없음.
- Gemini 모드: `dev/mock_gemini.py <루트> <포트>` + `REFSORT_GEMINI_API=http://127.0.0.1:<포트>/v1beta REFSORT_GEMINI_KEY=TESTKEY`,
  실제 홈을 안 건드리게 `REFSORT_APP_DIR=<스크래치>/app REFSORT_LAUNCHAGENTS_DIR=<스크래치>/LaunchAgents REFSORT_NO_LAUNCHCTL=1` 을 함께.
  `bash install.sh --yes --library <스크래치>/lib --no-drive --no-open` → 인박스에 넣고 `auto --log`(`--notify` 는 실제 알림이 뜨니 빼기).
  `<루트>/answers.json`(파일 이름 등으로 고르는 정답), `touch <루트>/fail429`(429 한 번), `touch <루트>/block`(SAFETY 한 번),
  config 의 `ai.model` 을 없는 이름으로(404 → 다시 고르기), 틀린 `REFSORT_GEMINI_KEY`(멈춤·오류 기록). 요청 모양은 `<루트>/requests.log`.
  `echo N > <루트>/daily_after`(N번 답한 뒤부터 하루 한도 429), 알림은 `REFSORT_NOTIFY_LOG=<파일>` 이면 화면 대신 파일에 적힌다.
  명령어 도구 기다리기 시험: `REF_SORTER_TEST_CLT_FLAG=<없는 파일> REF_SORTER_TEST_POLL=1 bash install.sh …` 를 돌리고 몇 초 뒤 그 파일을 만든다.
  config 의 `ai.delay` 를 0으로 두면 빨라진다.
- 플러그인 검사·설치 시험은 실제 설정을 건드리지 않게 `CLAUDE_CONFIG_DIR=<스크래치>/cc-config` 를 붙여서:
  `claude plugin validate .` → `claude plugin marketplace add <이 저장소>` → `claude plugin install ref-sorter@ref-sorter`.

## 배포
1. 엔진·문서 고침 → 위 테스트.
2. `scripts/refimg.swift` 를 고쳤으면 `dev/build_refimg.sh` (유니버설 빌드 + `scripts/refimg.sha256`).
3. `.claude-plugin/plugin.json` 과 `marketplace.json` 의 `version` 을 함께 올림 → `claude plugin validate .` → 커밋·푸시.
4. 받은 사람은 `claude plugin update ref-sorter@ref-sorter`(또는 `/plugin` 화면)로 업데이트. 라이브러리·설정은 그대로.
- 예약 작업 prompt(`templates/hourly-task.md`)는 스킬을 불러와 Base directory 를 쓰므로, 업데이트로 설치 경로가 바뀌어도 그대로 동작한다.
  prompt 자체를 바꿨다면 사용자 예약 작업은 자동으로 안 바뀐다 → 릴리스 노트에 "예약 작업 다시 만들기" 안내.

## 설계 원칙
- PureRef 와 무관한 비공식 도구다. 이름·문서에서 PureRef 를 제품명처럼 쓰지 않고 "PureRef 보드용"처럼 호환 설명으로만 쓴다(상표).
- PureRef 프로그램 자체는 뜯어보지 않는다(디컴파일·디스어셈블 금지 — PureRef EULA). 형식은 보드 파일을 보고 맞추고, 렌더는 PureRef 의 명령줄 기능만 쓴다.
- PureRef 프로그램이나 그 파일을 저장소에 넣지 않는다. 사용자가 직접 설치한다.
- 답은 한국어. 보드를 사용자 PureRef에서 `open` 하지 않기(Finder 표시는 `open -R`). 토큰을 채팅으로 받지 않기.
- 사용자 파일을 지우지 않기(옮기기만). 다운로드는 사용자가 준 URL·연결한 Discord 채널만.
- 기본값: 캡션 날짜+제목, 왼쪽→오른쪽 최신, 컬러·텍스처만 색 순, 단색 위주 이미지엔 색 코드, `copy`(문구·카피) 분류 포함.

## 후보
- 세로로 긴 이미지 아래 캡션이 이미지 폭에 맞춰 두 줄로 나뉨 — 다듬을 후보
- 아이콘(`.claude-plugin/icon.png`) — 공식 플러그인 디렉터리에 낼 때 필요
- Gemini 모드는 실제 키로 아직 시험하지 않았다(가짜 서버로만). 첫 실사용 때 `ai test` 와 `auto` 결과를 확인할 것
- 드라이브를 연결한 Gemini 모드에서 launchd 의 python3 가 드라이브 폴더에 처음 접근할 때 맥이 권한을 물을 수 있음
