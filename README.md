# ref-sorter — PureRef 보드용 레퍼런스 정리 (비공식)

> **비공식 도구예요.** 이 프로젝트는 PureRef 개발사 Idyllic Pixel AB와 관련이 없고, 그 회사가 만들거나 보증한 것이 아니에요.
> PureRef는 Idyllic Pixel AB의 상표예요. 이 저장소에는 PureRef 프로그램이나 그 파일이 들어 있지 않으며, PureRef는 직접 설치해야 해요.

디자인·아이디어 레퍼런스를 **Claude가 직접 보고 분류해서 PureRef 보드(.pur)로 정리**해 주는 Claude Code 플러그인이에요.
맥 인박스 폴더·구글 드라이브·Discord 채널에 이미지나 메모를 넣어 두면, 매시간 Claude가 하나씩 보고
분류(UI, 브랜딩, 타이포, 사진, 문구·카피 …)·제목·태그를 붙인 뒤 분류별 색 카드로 묶은 보드를 다시 만들어요.

- 보드는 분류 → 세부분류로 묶이고, 왼쪽→오른쪽으로 갈수록 최신. 이미지 아래에 `올린 날짜  제목`
- 이미지 속 글자(OCR)와 색 코드까지 검색: "동그라미 나오는 시 찾아줘", "#3B5BFD 들어간 것 모아줘"
- 같은 사진은 두 번 들어가지 않아요(픽셀 비교)
- 원하면 며칠마다 전체 보드를 이미지까지 넣은 파일 하나로 구글 드라이브에 백업

## 필요한 것
- macOS 14 이상
- [PureRef](https://www.pureref.com) 2.1 이상 (`/Applications/PureRef.app`) — 직접 설치.
  **회사·단체에서 쓰려면 PureRef 상용 라이선스가 필요해요**(PureRef 라이선스 3.4항).
- Claude 데스크톱 앱 — Claude Code를 쓸 수 있는 요금제. 매시간 자동 정리는 앱의 예약 작업으로 돌아요(앱이 켜져 있고 맥이 깨어 있을 때).
- Xcode Command Line Tools — 터미널에서 `xcode-select --install` (python3 때문에 필요)
- 선택: Google Drive 데스크톱 앱(드라이브 연결·백업), 직접 만든 Discord 봇(Discord 연결)

## 설치
터미널에서:
```bash
claude plugin marketplace add 21ier/ref-sorter
claude plugin install ref-sorter@ref-sorter
```
(Claude Code 안에서는 `/plugin marketplace add 21ier/ref-sorter` → `/plugin install ref-sorter@ref-sorter`)
저장소 대신 받은 폴더로 설치할 때는 `21ier/ref-sorter` 자리에 그 폴더 경로를 넣으면 돼요.

## 처음 설정
Claude 데스크톱 앱에서 새 세션을 열고 이렇게 말하세요:

> 레퍼런스 시스템 설정해줘

Claude가 순서대로 물어보며 진행해요.
1. PureRef·python3 확인
2. 라이브러리 폴더 만들기 (기본 `~/Pictures/레퍼런스`)
3. 매시간 자동 정리 예약 작업 만들기
4. 원하면 Discord 채널, 구글 드라이브 받는 폴더, 드라이브 백업 연결

## 쓰는 법
- `~/Pictures/레퍼런스/00_인박스/` 에 이미지(png·jpg·heic·webp·pdf …), 메모(.txt·.md), 링크(.webloc)를 넣으세요.
  하위 폴더 이름(예: `00_인박스/브랜딩/`)은 분류 힌트가 돼요.
- 바로 정리: "레퍼런스 정리해줘" · 채팅으로 추가: 이미지 파일을 끌어 놓고 "레퍼런스에 추가해줘"
- 보드: `보드/00_전체.pur`(전체), `보드/00_최근 추가.pur`(최근 14일 타임라인), `보드/<분류>.pur`, `보드/모음/`(요청한 모음)
- 분류 기준은 라이브러리의 `분류지침.md` — 고치면 다음 정리부터 반영돼요.
- "레퍼런스 시스템 점검해줘" → 원본 누락, 분류 대기, Discord·드라이브·백업 상태 확인

Discord 반응: 📥 받음 → ✅ 정리됨 · 🔁 이미 있는 것과 같은 사진이라 건너뜀

## 업데이트 · 제거
```bash
claude plugin update ref-sorter@ref-sorter
claude plugin uninstall ref-sorter@ref-sorter
```
라이브러리(`~/Pictures/레퍼런스`)와 설정은 플러그인 밖에 있어서 업데이트·제거해도 그대로예요.
매시간 예약 작업은 앱의 예약 작업 목록에서 따로 끄거나 지우세요.

## 데이터와 개인정보
- 레퍼런스 원본·분류 정보·보드는 모두 내 맥(그리고 내가 연결한 구글 드라이브 폴더)에만 있어요.
- Discord 봇 토큰은 맥 키체인(`refsort-discord-bot`)에만 저장해요. 채팅에 붙여 넣지 마세요.
- 인박스의 원본은 라이브러리에 같은 파일이 저장된 뒤에만 옮겨지고, 지우지 않아요.

## PureRef와의 관계
- 보드는 PureRef가 여는 보드 파일 형식에 맞춰 직접 써요. PureRef 프로그램 자체를 분석하거나 고치지 않아요.
- 미리보기 이미지는 PureRef가 제공하는 명령줄 기능으로 만들어요(사용자 설정과 분리된 별도 실행).
- PureRef 업데이트로 보드 형식이 바뀌면 동작이 달라질 수 있어요.

## 라이선스
이 저장소의 코드는 MIT 라이선스예요([LICENSE](LICENSE)). PureRef 자체는 PureRef의 라이선스를 따라요.

개발·수정은 [DEVELOPMENT.md](DEVELOPMENT.md)를 보세요.
