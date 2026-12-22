# `font_psp`용 7종 폰트 14px 글리프 비교 결과

## 수행 내용

- `fonts`에 있는 후보 7종을 Pillow/FreeType의 14px 조건으로 렌더링했다.
- 표본 `가각간나다라한글테스` 10자를 4bpp 알파 값으로 양자화했다.
- 각 글자에 14×14 비트맵 영역(빨강), 16px 전진폭 경계(초록), 실제 픽셀 bbox(파랑), 베이스라인(주황)을 표시했다.
- 폰트별 PNG 7개와 합본 PNG, 수치 보고서 JSON/TSV를 생성했다.
- 원본·한글 패치 ISO와 `patched` 폴더는 변경하지 않았으며 PPSSPP도 실행하지 않았다.

## 렌더링 조건

| 항목 | 값 |
|---|---:|
| 글꼴 크기 | 14px |
| 목표 비트맵 | 14×14px |
| 전진폭 기준 | 16px |
| 베이스라인 | y=12 |
| 표본 수 | 폰트당 10자 |
| 알파 | 4bpp(0~15) 반올림 |

자동 확대·축소 없이 동일한 중심점과 베이스라인에 배치했다. 따라서 이 결과는 후보 비교용이며, 최종 `font_psp` 생성 시 선택한 폰트에 맞춰 1px 단위 위치 보정이 필요할 수 있다.

## 비교 결과

| 폰트 파일 | 내부 이름/스타일 | 평균 비영점 픽셀 | 14px 평균 전진폭 | 잘린 글자 | 영역 밖 픽셀 |
|---|---|---:|---:|---:|---:|
| `gulim.ttc` | Gulim Regular (face 0/4) | 39.1 | 14.0 | 0 | 0 |
| `malgun.ttf` | Malgun Gothic Regular | 43.0 | 14.0 | 0 | 0 |
| `NanumSquareRoundB.ttf` | NanumSquareRound Bold | 60.9 | 13.0 | 0 | 0 |
| `NanumSquareRoundEB.ttf` | NanumSquareRound ExtraBold | 74.6 | 13.0 | 0 | 0 |
| `ng.ttf` | NanumGothic Regular | 60.8 | 13.0 | 0 | 0 |
| `ngBold.ttf` | NanumGothic Bold | 68.9 | 13.0 | 0 | 0 |
| `NotoSansKR-VF.ttf` | Noto Sans KR Thin, weight 100 | 52.0 | 13.0 | 0 | 0 |

육안상 `굴림`과 `맑은 고딕`은 획이 가볍고 여백이 넓다. `나눔스퀘어라운드 Bold`와 `나눔고딕 Regular`는 14px에서도 획이 비교적 또렷해 우선 후보로 적합하다. `ExtraBold`와 `나눔고딕 Bold`는 작은 글자에서 획이 맞닿거나 뭉칠 여지가 있다. `NotoSansKR-VF.ttf`는 현재 기본 축 값인 Thin(weight 100)으로 렌더링됐으므로 최종 후보 평가 전에 중간 굵기 축을 별도로 비교하는 편이 좋다.

## 생성·변경 파일

- 비교 도구: `tools/scripts/ys12_font_psp_font_preview.py`
- 단위 테스트: `tools/scripts/tests/test_ys12_font_psp_font_preview.py`
- 합본: `.work/ys12-font-psp-font-preview/all-fonts-font_psp-14px-comparison.png`
- 개별 PNG 7개: `.work/ys12-font-psp-font-preview/*-font_psp-14px.png`
- 수치 보고서: `.work/ys12-font-psp-font-preview/font-preview-report.json`
- 글리프 표: `.work/ys12-font-psp-font-preview/font-preview-glyphs.tsv`

## 검증

- 70개 표본 글리프 모두 14×14 영역 밖 픽셀 0, 잘림 0으로 확인했다.
- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`: 72개 통과.
- 동일 입력으로 두 차례 생성한 모든 산출물의 SHA-256이 일치했다.
- 합본 이미지를 직접 확인해 문자·Unicode·경계선·bbox·베이스라인 표기가 정상임을 확인했다.

## 알려진 제한 및 정리 대상

- 10자 표본 결과이므로 전체 한글 2,350자의 복잡한 받침 조합을 보장하지 않는다.
- 렌더러 조건과 게임의 실제 화면 합성 결과가 다를 수 있다. 후보 확정 뒤 전체 글리프 및 게임 내 표시 검증이 필요하다.
- Noto Sans KR 가변 폰트는 기본 Thin 축만 사용했다.
- `.work/ys12-font-psp-font-preview`는 비교용 임시 산출물이며 후보 확정 후 삭제할 수 있다.
- 이번 작업에서 생성한 테스트 ROM은 없다.
