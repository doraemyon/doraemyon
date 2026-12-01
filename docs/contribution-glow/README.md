# Contribution Glow

공개 GitHub 기여 기록을 네 가지 색의 글로우로 표현하는 캘린더입니다. 프로필에는 선명한 SVG를 표시하고, 연결된 페이지에서는 날짜·횟수 확인과 키보드 탐색을 지원합니다.

[캘린더 열기](https://doraemyon.github.io/doraemyon/) · [설정 및 수정 방법](operations.md) · [프로젝트 소개](../../Contribution-Glow.md)

## 기능

- 실제 날짜·횟수와 기여 강도를 유지하는 기여 캘린더
- 적음→많음 순서로 초록·파랑·노랑·분홍을 사용하는 색상 범례
- 활동한 칸이 사라지지 않는 글로우와 반짝임
- 날짜별 툴팁, 마우스 확대, 키보드 이동
- 활동일·최장 연속 활동·일간 최다 기여 집계
- 모바일 가로 스크롤과 동작 줄이기 설정 지원
- 매일 자동 갱신, 조회 실패 시 마지막 정상 데이터 유지

## 저장소 구성

이 저장소의 루트 `README.md`는 **doraemyon의 프로필**입니다. 자기소개·기술 스택·다른 프로젝트를 자유롭게 추가할 수 있습니다. 캘린더 생성기는 프로필 문서를 덮어쓰지 않습니다.

| 위치 | 역할 |
| --- | --- |
| `docs/contribution-glow/` | 이 프로젝트의 설명과 운영 안내 |
| `site/` | 대화형 캘린더 페이지 |
| `scripts/` | 공개 데이터 수집과 이미지 생성 |
| `assets/` | 프로필용 SVG·GIF |
| `fonts/` | 이미지 렌더링용 Inter 글꼴과 라이선스 |

## 기술

Python · SVG · HTML · CSS · JavaScript · GitHub Actions · GitHub Pages

GitHub 기본 기여 영역을 교체하지 않으며, README 이미지 내부의 칸별 마우스 반응은 연결된 페이지에서 제공합니다. 데이터는 공개 프로필 기준으로 매일 갱신됩니다.

소스 코드는 [MIT 라이선스](../../LICENSE), Inter 글꼴은 [SIL Open Font License](../../fonts/OFL.txt)를 따릅니다.
