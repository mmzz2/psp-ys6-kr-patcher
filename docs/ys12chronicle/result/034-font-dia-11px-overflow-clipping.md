# `font_dia` 11px 초과 허용 결과

## 결과

`font_dia`의 GUI 기본 크기를 11px로 되돌리고, 11x11 셀을 세로로 1px 초과하는 글자도 오류 없이 생성하도록 변경했다. 확대·축소는 하지 않으며 셀 내부 픽셀만 저장한다.

전체 한글 2,350자를 기준선 후보별로 검사한 결과 셀 밖 알파 손실이 가장 적은 기준선 y=9가 선택됐다. 133자의 아래쪽 1px 영역에서 픽셀이 제외됐으며 나머지 2,217자는 잘리지 않았다.

## 변경 파일

- `tools/scripts/ys12_font_dia_build.py`
- `tools/ys12_font_psp_patcher.py`
- `tools/scripts/tests/test_ys12_font_dia_build.py`
- `docs/ys12chronicle/plan/034-font-dia-11px-overflow-clipping.md`
- `docs/ys12chronicle/result/034-font-dia-11px-overflow-clipping.md`

## 구현 내용

- `font_dia` 빌더에 `allow_overflow` 옵션 및 CLI `--allow-overflow`를 추가했다.
- 초과 허용 시 최대 12x12까지만 받아들이며 2px 이상 초과는 계속 거부한다.
- 기준선 6~10을 비교해 실패 수, 셀 밖 알파 합계, 셀 밖 픽셀 수가 최소인 후보를 선택한다.
- 글자별 `outside_pixels`, `outside_alpha_sum`, `clipped`, `clipped_edges`를 JSON에 기록한다.
- 감사 PNG는 셀 밖 알파 손실이 큰 글자를 우선 표시한다.
- GUI `font_dia` 기본값을 11px로 변경했다.
- GUI의 `font_dia` 미리보기와 최종 빌드는 초과 허용 정책을 사용한다.
- 미리보기 완료 상태에 전체 잘림 글자 수를 표시한다.
- `font_psp`의 엄격한 영역 검사는 변경하지 않았다.

## 11px 빌드 통계

- 폰트: `NanumSquareRoundB.ttf`
- 크기/셀/advance: 11px / 11x11 / 13
- 기준선: y=9
- 전체 글자: 2,350
- 잘림 없는 글자: 2,217
- 잘린 글자: 133
- 제외된 픽셀: 294
- 제외된 4bpp 알파 합계: 2,284
- 잘린 방향: 아래쪽 133자, 다른 방향 0자
- 위치 보정 글자: 0
- SKI 크기: 1,104,682바이트
- marker 8 압축 스트림: 530,495바이트
- 저장 `_sk` 크기: 656,752바이트
- SKI SHA-256: `1940A896FB1E1B0C6B1C04AA5EF28B86A307B3468BAEAC354028BCF4E2BCC693`
- 저장 `_sk` SHA-256: `E8D4F1D3CACD55BC6083C33C87992F4851D9164A3A388E7244928DFC29608DF4`

## 통합 ISO 검증

- 검증용 통합 ISO: `.work/ys12-font-dia-11px-overflow/integration-test.iso`
- ISO SHA-256: `B19AB8D482BA5A1114B54E28F92485AACE0DC7DD251C58845C8A2D1B8F0C00F6`
- 재추출 `font_psp._sk`: `8BA2CB2AC97DF4BA72ADD523CC8126EBE72C02400BF321B5BB79B44904ECD3BC`
- 재추출 `font_dia._sk`: `E8D4F1D3CACD55BC6083C33C87992F4851D9164A3A388E7244928DFC29608DF4`
- 두 재추출 파일 모두 GUI 생성본과 일치
- 두 폰트 extent 밖 변경: 없음
- Python 문법 검사: 통과
- `test_ys12*.py`: 84개 통과
- PPSSPP 자동 실행: 하지 않음

## 사용 방법과 위험

GUI를 실행하면 `font_dia` 기본 크기가 11로 표시된다. 그대로 최종 패치하면 초과된 133자도 빌드를 중단하지 않는다.

해당 133자는 아래쪽의 흐린 픽셀 또는 아랫획 일부가 잘릴 수 있다. 실기 결과가 만족스럽지 않으면 `font_dia` 크기를 10으로 입력하면 전 글자가 무손실로 들어가는 기존 방식을 사용할 수 있다.

## 정리 대상

- `.work/ys12-font-dia-11px-overflow/integration-test.iso`는 정적 검증용 임시 ROM이며 삭제 가능하다.
- 원본 ISO는 변경하지 않았다.
