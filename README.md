# 나의 포트폴리오 (C&C 오픈세션 실습)

GDGoC 대전대학교 Collect & Create(C&C) 2026 오픈세션 실습 저장소입니다.

- **1차 실습**: 템플릿 하나를 골라 `docs` 폴더에 포트폴리오 웹사이트를 만들고, GitHub Pages로 배포합니다.
- **2차 실습**: 웹에서 정보를 모아 Discord로 알림을 보내는 프로그램과 GitHub Actions 워크플로를 추가합니다.

실습 방법은 운영진이 공유한 실습 자료를 따라 주세요.

## 포트폴리오 템플릿

1차 실습 2단계에서 아래 네 가지 중 하나를 고릅니다. 내용 칸은 모두 같고, 배치와 분위기가 다릅니다.

| terminal | sticker |
| --- | --- |
| ![terminal](.agents/skills/portfolio/templates/terminal/preview.png) | ![sticker](.agents/skills/portfolio/templates/sticker/preview.png) |
| 터미널 세션처럼 명령과 출력이 이어지는 배치 | 크기가 다른 타일과 스티커 카드 |

| magazine | sidebar |
| --- | --- |
| ![magazine](.agents/skills/portfolio/templates/magazine/preview.png) | ![sidebar](.agents/skills/portfolio/templates/sidebar/preview.png) |
| 신문 1면처럼 제호와 여러 단 기사 | 왼쪽 프로필 고정, 오른쪽 내용 스크롤 |

## 폴더 구조

```text
.
├── docs/                      # GitHub Pages로 공개되는 사이트 (처음에는 .nojekyll만 있음)
├── .agents/skills/
│   ├── portfolio/             # 템플릿 4종과 채우는 방법 (AI 에이전트용)
│   └── deploy-pages/          # "페이지 배포해줘" 순서 (AI 에이전트용)
├── AGENTS.md                  # AI 에이전트가 먼저 읽는 공통 규칙
└── .env.example               # 2차 실습에서 쓰는 설정 예시
```

## 라이선스

[LICENSE](LICENSE)(MIT)는 템플릿 코드에 적용돼요. 내가 쓴 소개·프로젝트 내용의 권리는 나에게 있고, 원하면 LICENSE의 이름을 내 이름으로 바꿔도 돼요.

템플릿 색 일부는 Hallmark 테마를 참고했습니다. 자세한 내용은 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 보세요.

## KBO 경기 결과 Discord 알림

[한국어 위키백과의 2026년 한국시리즈](https://ko.wikipedia.org/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88#경기_기록)에서 수집한 1~5차전 결과를 [collected.json](collected.json)에 보관합니다. 알림은 이 파일을 읽어 Discord Embed 하나에 경기 5건을 담습니다. 출처와 CC BY-SA 4.0 조건은 [DATA_LICENSE.md](DATA_LICENSE.md)에 있습니다.

위키백과 요약 표와 대조했으며 KBO 공식 기록과 별도로 대조하지 않았습니다.

### 로컬 실행

프로젝트 폴더의 PowerShell에서 실행하세요. 기본 실행은 미리보기입니다.

```powershell
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
python -m pip install --no-input -r requirements.txt
python -X utf8 discord_bot.py
```

실제 전송에 동의했다면 저장소 루트의 `.env`에 `DISCORD_WEBHOOK_URL`을 설정하고 `python -X utf8 discord_bot.py --send`를 한 번 실행하세요. `.env`는 Git 제외 대상입니다.

### GitHub Actions에서 수동 실행

1. 워크플로, 알림 프로그램, `requirements.txt`, `collected.json`과 실습 문서를 커밋하고 기본 브랜치에 푸시합니다. 커밋 목록에서 `.env`가 빠져 있는지 확인합니다.
2. 저장소의 **Settings → Secrets and variables → Actions → New repository secret**에서 이름을 `DISCORD_WEBHOOK_URL`로 지정하고 값에 Discord Webhook 주소를 넣습니다.
3. **Actions → Discord 알림 → Run workflow**에서 기본 브랜치를 선택하고 **Run workflow**를 누릅니다. 저장된 경기 결과가 해당 Discord 채널로 전송됩니다.
4. 실행 상세의 **Discord 알림 전송** 단계에서 결과를 보고, Discord 채널에서도 경기 5건이 모두 표시되는지 확인합니다.

### 자주 나는 오류

| 증상 | 확인할 내용 |
| --- | --- |
| **Run workflow** 버튼이 안 보임 | 기본 브랜치에 워크플로 파일이 올라갔는지, 저장소의 Actions가 활성화되어 있고 쓰기 권한이 있는지 확인합니다. |
| 설정 누락으로 전송 중단 | 로컬은 `.env`, Actions는 Repository Secret의 이름이 `DISCORD_WEBHOOK_URL`인지 확인합니다. |
| HTTP 401 또는 404 | Discord에서 새 Webhook을 만든 다음 저장 위치에 맞게 설정을 갱신합니다. |
| HTTP 403 | Actions 로그의 HTTP 상태를 확인하고 Discord 측 접근 제한 여부를 점검합니다. |
| HTTP 429 또는 응답 시간 초과 | 429는 안내된 시간만큼 기다립니다. 응답 시간 초과 시 채널에서 도착 여부를 먼저 확인합니다. 프로그램은 자동 재전송하지 않습니다. |

다음 과제: 예약 실행으로 매일 자동 알림 받기 (수집처 이용 조건 확인 후)
