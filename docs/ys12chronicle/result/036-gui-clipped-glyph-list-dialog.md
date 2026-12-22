# GUI 잘린 글자 목록 창 구현 결과

## 결과

통합 폰트 패처의 `font_dia` 영역에 `잘린 글자 목록` 버튼을 추가했다. 현재 입력된 폰트와 크기로 한글 2,350자를 검사하고, 잘린 글자를 별도 스크롤 창에서 손실량이 큰 순서로 확인할 수 있다.

## 변경 파일

- `tools/ys12_font_psp_patcher.py`
- `tools/scripts/tests/test_ys12_font_psp_patcher.py`
- `docs/ys12chronicle/plan/036-gui-clipped-glyph-list-dialog.md`
- `docs/ys12chronicle/result/036-gui-clipped-glyph-list-dialog.md`

## 구현 내용

- `inspect_dia_glyphs` 전수 검사 함수를 추가했다.
- 미리보기와 목록 기능이 같은 전수 검사 결과를 사용한다.
- 목록에는 글자, KS X 1001 대상 인덱스, SKI 슬롯, 유니코드, 잘린 방향, 셀 밖 픽셀 수와 4bpp 알파 합계를 표시한다.
- 셀 밖 알파 합계, 픽셀 수 순으로 내림차순 정렬한다.
- 상단에 폰트명, 크기, 기준선, 전체 글자 수와 잘린 글자 수를 표시한다.
- 잘린 글자가 없으면 별도 표 대신 안내 메시지를 표시한다.
- 동일한 폰트 절대 경로와 크기의 미리보기 결과는 캐시로 재사용한다.
- 경로나 크기가 달라지면 새로 전수 검사한다.
- 검사 결과는 `.work/ys12-font-gui/font_dia-clipped-glyphs.json`에도 저장한다.
- 계산은 백그라운드 스레드에서 수행하고 `Toplevel`과 `Treeview` 생성은 GUI 메인 스레드에서 수행한다.

## 검증 결과

- `NanumSquareRoundB.ttf` 11px: 전체 2,350자, 잘림 133자
- 11px 기준선: y=9
- 11px 셀 밖 픽셀: 294개
- 11px 셀 밖 알파 합계: 2,284
- 11px 잘린 방향: 아래쪽
- `NanumSquareRoundB.ttf` 10px: 잘림 0자
- 미리보기 보고서와 전수 목록 통계 일치: 확인
- 폰트 경로 또는 크기 변경 시 캐시 키 변경: 확인
- Python 문법 검사: 통과
- `test_ys12*.py`: 88개 통과
- GUI 및 PPSSPP 자동 실행: 하지 않음

## 사용 방법

1. `python tools/ys12_font_psp_patcher.py`로 GUI를 실행한다.
2. `font_dia` 폰트 파일과 크기를 입력한다.
3. `잘린 글자 목록` 버튼을 누른다.
4. 열린 표에서 손실이 큰 글자부터 확인한다.

`font_dia 글리프 확인`을 먼저 실행했다면 같은 설정의 전수 검사 결과를 즉시 재사용한다.

## 알려진 제한

- 목록은 확인 전용이며 개별 글자 수정 기능은 없다.
- CSV/TSV 내보내기 버튼은 제공하지 않는다.
- 실제 GUI 창은 자동으로 띄우지 않았으며 전수 검사, 캐시 데이터와 목록 입력 구조를 비대화식으로 검증했다.
- 목록 확인은 ROM이나 출력 ISO를 읽거나 변경하지 않는다.
