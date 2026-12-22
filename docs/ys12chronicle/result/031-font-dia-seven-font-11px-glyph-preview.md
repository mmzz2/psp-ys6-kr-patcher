# `font_dia`용 7종 폰트 11px 글리프 비교 결과

## 요약

- 현재 `fonts`의 7종을 11px로 렌더링해 `font_dia`의 11×11 영역과 비교했다.
- 표본은 `가각간나다라한글테스` 10자이며 4bpp 알파로 양자화했다.
- 7종 모두 공통 베이스라인 y=9가 선택됐다.
- 굴림과 맑은 고딕은 `한`의 왼쪽 픽셀 1개가 11×11 밖으로 나갔다.
- 나머지 5종은 표본 10자에서 영역 밖 픽셀과 잘림이 없었다.
- 육안상 `NanumSquareRoundB.ttf`가 작은 크기에서 획 굵기와 내부 여백의 균형이 가장 안정적이다.
- ISO, `font_dia`와 PPSSPP는 변경·실행하지 않았다.

## 렌더링 조건

| 항목 | 값 |
|---|---:|
| 폰트 크기 | 11px |
| 목표 비트맵 | 11×11 |
| 전진 폭 기준 | 13px |
| 공통 베이스라인 | y=9 |
| 표본 | `가각간나다라한글테스` |
| 알파 | 4bpp 반올림 |

경계 표시는 빨강 11×11, 초록 13px 전진 폭, 파랑 실제 bbox, 주황 베이스라인이다.

## 폰트별 결과

| 폰트 | 내부 이름 | 잘린 글자 | 영역 밖 픽셀 | 평균 비영점 픽셀 | 평균 11px 전진폭 |
|---|---|---:|---:|---:|---:|
| `gulim.ttc` | Gulim Regular | 1 | 1 | 28.2 | 11.0 |
| `malgun.ttf` | Malgun Gothic Regular | 1 | 1 | 33.2 | 11.0 |
| `NanumSquareRoundB.ttf` | NanumSquareRound Bold | 0 | 0 | 48.4 | 10.0 |
| `NanumSquareRoundEB.ttf` | NanumSquareRound ExtraBold | 0 | 0 | 58.5 | 10.0 |
| `ng.ttf` | NanumGothic Regular | 0 | 0 | 47.7 | 10.0 |
| `ngBold.ttf` | NanumGothic Bold | 0 | 0 | 52.5 | 10.0 |
| `NotoSansKR-VF.ttf` | Noto Sans KR Thin | 0 | 0 | 41.8 | 10.0 |

## 육안 비교

- `NanumSquareRoundB`: 작은 크기에서도 자소 구분과 내부 공간이 비교적 안정적이다. 우선 적용 후보로 권장한다.
- `NanumSquareRoundEB`: 선명하지만 복잡한 받침에서 획이 뭉칠 가능성이 Bold보다 높다.
- `NanumGothic Regular`: 공간이 넓고 무난하지만 일부 세로획이 회색 안티앨리어싱에 크게 의존한다.
- `NanumGothic Bold`: Regular보다 선명하지만 작은 내부 공간이 좁아진다.
- `Noto Sans KR Thin`: 가볍고 공간은 충분하지만 기본 가변 축이 Thin(weight 100)이어서 실제 대사에서는 흐리게 보일 수 있다.
- `굴림`, `맑은 고딕`: 표본 `한`에서 bbox가 x=-1부터 시작한다. 가로 위치를 1px 옮기면 표본은 들어갈 수 있지만 전체 2,350자 검사가 필요하다.

## 생성 파일

- 도구: `tools/scripts/ys12_font_dia_font_preview.py`
- 테스트: `tools/scripts/tests/test_ys12_font_dia_font_preview.py`
- 합본: `.work/ys12-font-dia-font-preview/all-fonts-font_dia-11px-comparison.png`
- 개별 이미지: `.work/ys12-font-dia-font-preview/*-font_dia-11px.png`
- 보고서: `.work/ys12-font-dia-font-preview/font-dia-preview-report.json`
- TSV: `.work/ys12-font-dia-font-preview/font-dia-preview-glyphs.tsv`

## 주요 산출물 SHA-256

- 합본 PNG: `2C431A306249473990E3F9D26E9A8B9E81ED883209AF5529881CA673D72611EB`
- JSON: `F9A6D426C147FECB6324FB7E2A286982725D42A477C1C3871FE1848A844FAF78`
- TSV: `9089CA613A28048C7BFC1802F7F07251331BE07A1D8ADD44EA208F44CA1811A7`
- `NanumSquareRoundB` PNG: `DBF749B85422696D86FC49917A323D0ABE57401497E3E4A8F91D61200298F085`

## 검증

- 7종×10자 총 70자 렌더링 완료
- 반복 생성 산출물 SHA-256 일치
- 합본 이미지 직접 확인
- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`: 80개 통과
- ISO 및 `/patched`: 변경 없음
- PPSSPP: 미실행

## 알려진 제한과 다음 단계

- 표본 10자 결과이므로 전체 한글 2,350자의 안전성을 보장하지 않는다.
- 11px 렌더링은 11×11 비트맵 안에서 실제 자형이 9~11px로 보일 수 있다.
- 후보 확정 후 전체 2,350자를 검사하고 글자별 최대 1px 보정 여부를 판정해야 한다.
- 실제 `font_dia` 생성 시 030에서 확정한 헤더 형식값 `0x03`, 상대 오프셋과 span 4바이트 정렬을 반드시 적용해야 한다.
- `.work/ys12-font-dia-font-preview`는 재생성 가능한 비교 산출물로 후보 확정 후 삭제할 수 있다.
