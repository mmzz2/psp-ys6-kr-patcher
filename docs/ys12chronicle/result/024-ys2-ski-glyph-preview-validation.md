# Ys II SKI 글리프 영역 미리보기 검증 결과

## 요약

- `font_dia.ski`와 `font_psp.ski`의 실제 글리프 픽셀 영역을 PNG로 복원했다.
- `あ(0x82A0)`, `ア(0x8341)`, `日(0x93FA)`, `テ(0x8365)`, `オ(0x8349)`가 모두 올바른 방향과 자형으로 출력됐다.
- CP932 코드→슬롯 인덱스→SKI 오프셋→글리프 레코드의 대응이 맞다.
- `font_dia`의 비트맵은 11×11, `font_psp`의 비트맵은 14×14다.
- 안전 공백 후보 8개를 표본 검사했으며 두 글꼴 모두 비영점 픽셀이 0개였다.
- PPSSPP를 실행하지 않았고 ROM, 실행 파일과 `/patched`를 수정하지 않았다.

## 확정한 글리프 레코드 형식

레코드의 선두 16바이트 뒤에 `line_count × 4`바이트 행 정보 표가 있고 그 뒤에 행 압축 데이터가 이어진다.

| 항목 | 판정 |
|---|---|
| `+0x04 u16` | 화면상 전진 폭 |
| `+0x06 u16` | 비트맵 한 변 길이이자 행 수 |
| 비트맵 크기 | `line_count × line_count` |
| 픽셀 | 4bpp 알파, 하위 니블 먼저 |
| 행 압축 | 투명 픽셀 수, 불투명 픽셀 수, 패킹된 알파를 행 끝까지 반복 |
| 행 방향 | 위에서 아래 |
| 픽셀 방향 | 왼쪽에서 오른쪽 |

YCTT `YsFontConverter`의 공개된 행 패킷 해석을 형식 비교에 참고했으며, 이번 판정은 PSP판 두 글꼴의 표본 레코드와 행 경계를 독립 검증해 확정했다.

## 알려진 문자 검증

| 문자 | 코드 | 인덱스 | `font_dia` 오프셋/전진 폭/비트맵 | `font_psp` 오프셋/전진 폭/비트맵 |
|---|---:|---:|---|---|
| あ | `0x82A0` | 283 | `0x7678` / 13 / 11×11 | `0x8DAC` / 15 / 14×14 |
| ア | `0x8341` | 377 | `0xA18C` / 13 / 11×11 | `0xC698` / 15 / 14×14 |
| 日 | `0x93FA` | 3,569 | `0x6F2D8` / 11 / 11×11 | `0x92344` / 13 / 14×14 |
| テ | `0x8365` | 413 | `0xB340` / 13 / 11×11 | `0xDDAC` / 16 / 14×14 |
| オ | `0x8349` | 385 | `0xA534` / 13 / 11×11 | `0xCB38` / 16 / 14×14 |

다섯 문자 모두 CP932로 계산한 슬롯에서 예상 자형이 나왔다. 특히 `日`의 외곽 사각형과 내부 가로획, `テ`의 두 가로획과 사선, `オ`의 가로·세로·사선 획이 양쪽 글꼴에서 명확히 확인된다.

## 공백 후보 검증

023 단계의 안전 후보 중 다음 8개를 선택했다.

- 표준 CP932 디코딩 가능: 인덱스 1,207, 1,208, 1,209, 1,211
- 표준 CP932 미배정 원시 코드: 인덱스 115, 116, 117, 118

모든 표본은 양쪽 글꼴에서 오프셋 `0`을 가리키며 전진 폭 4, 11×11 공백 레코드로 해석됐다. 각 표본의 비영점 픽셀 수는 `font_dia=0`, `font_psp=0`이다. 이는 공백 후보가 실제 픽셀 영역에서도 비어 있다는 표본 근거다. 전체 1,212개가 같은 오프셋 `0` 레코드를 공유한다는 023 단계 결과와도 일치한다.

## 생성·변경 파일

- 미리보기 도구: `tools/scripts/ys12_ski_glyph_preview.py`
- 단위 테스트: `tools/scripts/tests/test_ys12_ski_glyph_preview.py`
- 산출물 폴더: `.work/ys12-ski-glyph-preview`
  - `font_dia-known-glyphs.png`
  - `font_psp-known-glyphs.png`
  - `font-comparison.png`
  - `blank-slot-samples.png`
  - `glyph-preview-report.json`
- 계획 문서: `docs/ys12chronicle/plan/024-ys2-ski-glyph-preview-validation.md`
- 결과 문서: `docs/ys12chronicle/result/024-ys2-ski-glyph-preview-validation.md`

## SHA-256

- `tools/scripts/ys12_ski_glyph_preview.py`: `CC0A692D41D1F5E734E73E22E2B7B1A57C146F616BA5DEDBF8A9FB1A27C571C7`
- `tools/scripts/tests/test_ys12_ski_glyph_preview.py`: `044AAAAE74FD98503687627163D78ED94988DD698515AC2E2A42D7BB83690842`
- `font_dia-known-glyphs.png`: `EF10D79305251245AD294647D991E45D8E5550609BF0E7BEB777B0F7C1DA3B7F`
- `font_psp-known-glyphs.png`: `5A7887ABB0C362524CAB49D9E3A37E938B84DB5B56992CD0BA3255052CB9D8C7`
- `font-comparison.png`: `4C810B956A4D422EC385A596A55D8FEA4C86F3B08DC3E91DB2E9C921A7D31AED`
- `blank-slot-samples.png`: `38E9AF6FDFAB849DE1662B0A9AB0EF59DF1036E69B3946AC62FF458BC0518F49`
- `glyph-preview-report.json`: `97B917F6A09D8F1D5C788EC8DB4BBC75B0937C443F80FC23C8327D480C445B1A`

## 검증 결과

- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`: 68개 통과
- 알려진 문자 5개 × 글꼴 2종 시각 검사: 10개 정상
- 공백 후보 8개 × 글꼴 2종 픽셀 검사: 16개 모두 비영점 픽셀 0
- 동일 입력 재생성 SHA-256: 일치
- PPSSPP: 실행하지 않음
- ROM 및 `/patched` 변경: 없음

## 판정과 다음 단계

글리프 영역과 픽셀 해석은 맞다. 따라서 후속 한글 글리프 생성기는 다음 규칙을 사용하면 된다.

- `font_dia`: 11×11 알파 마스크를 기본으로 하고 문자별 전진 폭을 별도 지정
- `font_psp`: 14×14 알파 마스크를 기본으로 하고 문자별 전진 폭을 별도 지정
- 4bpp 알파는 하위 니블부터 저장
- 각 행을 투명·불투명 구간 RLE로 직렬화
- 새 글리프 레코드는 파일 끝에 추가하고 선택한 슬롯의 32비트 오프셋만 새 레코드로 변경

다음 구현 전에 실제 번역문에서 필요한 한글 고유 글자 수를 산출하고 1,212개 안전 후보 안에 들어가는지 확인해야 한다.

## 알려진 문제와 임시 파일

- 이번 검증은 글리프 파일의 정적 픽셀 복원이며 게임 렌더러에서의 실제 출력 시험은 아니다.
- 공백 표본은 8개지만 1,212개 후보가 모두 동일한 공백 레코드 오프셋을 공유하므로 픽셀 내용은 동일하다.
- PNG 라벨은 작업 PC의 `YuGothM.ttc`를 사용했다. 픽셀 글리프 본문은 SKI 데이터에서 직접 복원됐다.
- 026 단계에서 한글판 표본의 획 깨짐을 계기로 니블 순서를 재검증했고, 최초 기록의 상위→하위 판정을 하위→상위로 정정했다. 위 이미지와 해시는 교정된 디코더로 다시 생성한 값이다.
- `.work/ys12-ski-glyph-preview`는 검증 산출물 폴더이며 필요하면 삭제할 수 있다. 원본 ROM 복구 작업은 필요 없다.
