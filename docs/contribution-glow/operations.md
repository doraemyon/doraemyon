# 반짝이는 기여 캘린더

GitHub에 공개된 실제 기여 날짜와 횟수로 만든 2D 캘린더입니다. 초록·하늘·노랑·분홍의 빛 번짐과 반짝임을 사용합니다. 색상은 GitHub 기여 강도 1~4단계에 따라 초록·파랑·노랑·분홍 순서로 표시하며, 실제 횟수는 원본 데이터와 툴팁에 보존합니다. 활동이 있는 칸은 반짝임 중에도 계속 표시됩니다.

## 동작 순서

1. GitHub Actions가 매일 09:17 KST에 실행됩니다. 예약 실행 시각은 GitHub의 상황에 따라 늦어질 수 있습니다.
2. 공개 프로필의 기여 캘린더를 읽습니다. 비공개 저장소 이름이나 개인 인증 토큰은 수집하지 않습니다.
3. 데이터 형식과 날짜·횟수를 검증하고 SVG·GIF 이미지와 공개 JSON을 생성합니다.
4. 선명한 SVG와 호환성용 GIF를 저장소에 커밋하여 프로필 README를 갱신합니다.
5. 같은 실행에서 GitHub Pages에 대화형 캘린더를 배포합니다.

네트워크 조회는 제한된 횟수만 재시도합니다. 모두 실패하면 마지막 정상 데이터를 유지하며, 표시된 갱신 시각을 바꾸지 않습니다. 최초 데이터도 없다면 잘못된 빈 달력을 만들지 않고 실행을 중단합니다.

## 직접 수정하기

- **색상·발광·반짝임**: `scripts/generate_contributions.py`의 `PALETTE`와 SVG 스타일을 수정합니다. 기여한 칸의 바탕과 발광 레이어를 분리하므로 반짝임이 약해져도 칸은 사라지지 않습니다.
- **대화형 페이지**: `site/index.html`, `site/styles.css`, `site/garden.js`를 수정합니다.
- **프로필 배치**: 루트 `README.md`의 이미지와 링크를 수정합니다.
- **갱신 시간**: `.github/workflows/contributions.yml`의 cron을 수정합니다. cron은 UTC 기준입니다.
- GitHub 웹에서 해당 파일의 연필 버튼으로 수정하고 `main`에 커밋하면 자동으로 다시 생성·배포됩니다. **Actions → Update contribution glow → Run workflow**로 직접 갱신할 수도 있습니다.

## 가능한 효과와 제한

| 위치 | 자동 반짝임·글로우 | 날짜·횟수 툴팁과 개별 칸 마우스 확대 |
| --- | --- | --- |
| 프로필 README의 SVG 이미지 | 가능 | 이미지 내부 상호작용은 지원되지 않음 |
| 이미지를 눌러 여는 GitHub Pages | 가능 | 가능 |
| GitHub 기본 기여 캘린더 | 이 저장소로 변경하지 않음 | GitHub의 기본 동작 유지 |

GitHub 기본 `contributions in the last year` 영역을 교체하는 기능은 제공되지 않습니다. 운영체제에서 동작 줄이기를 설정하면 README에는 정적 SVG를 표시하고 대화형 페이지의 반짝임과 확대를 줄이며, 대화형 페이지의 Animation 버튼으로 반짝임을 끌 수 있습니다.

## 비용과 권한

공개 저장소의 표준 Linux 러너와 GitHub Pages를 사용합니다. 유료 API와 별도 서버를 사용하지 않습니다. Actions가 자동 발급하는 `GITHUB_TOKEN`은 자신의 저장소에 생성물을 커밋하고 Pages에 배포하는 데만 사용합니다. 별도 PAT나 Secret 등록은 필요하지 않습니다.

## 참고

- [GitHub 프로필 README](https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme)
- [SVG 이미지의 보안·상호작용 제한](https://svgwg.org/specs/integration/#secure-animated-mode)
- [효과 참고: ate.dev](https://ate.dev/) — 네 가지 색상과 글로우·호버 비율을 참고하여 별도로 구현했습니다.

## 프로필과 프로젝트 구분

루트 README는 개인 프로필입니다. 캘린더 소개·설정 안내는 이 폴더에서 관리합니다. 프로필 문서의 contribution-glow 주석 바깥에 기술 스택이나 다른 프로젝트를 추가해도 생성기가 덮어쓰지 않습니다. 글꼴은 fonts/InterVariable.ttf와 site/fonts/inter.woff2를 함께 사용합니다.
