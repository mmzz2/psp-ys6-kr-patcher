# 기존 한글판 SKI 글리프 디코더 교정 결과

## 요약

- 한글 글리프가 깨진 원인은 4bpp 알파 니블 순서를 반대로 읽은 디코더 오류였다.
- SKI는 한 바이트의 첫 픽셀을 하위 니블, 두 번째 픽셀을 상위 니블에 저장한다.
- 디코더를 하위→상위 순서로 교정한 뒤 `가·나·다·라·한`의 획이 정상 연결됐다.
- 같은 교정 디코더로 일본어 `あ·ア·日·テ·オ`도 정상 출력된다.
- 한글판 2,350개 대상 슬롯을 두 글꼴에서 전부 구조적으로 다시 디코딩했다.
- 024와 025의 이미지·해시·니블 순서 설명을 교정했다.
- PPSSPP와 패치 EXE를 실행하지 않았고 ROM 및 `/patched`를 수정하지 않았다.

## 원인

기존 코드는 패킹 바이트 `0xAB`를 다음처럼 읽었다.

```text
첫 픽셀 = 0xA
둘째 픽셀 = 0xB
```

실제 형식은 반대다.

```text
첫 픽셀 = 0xB  # 하위 니블
둘째 픽셀 = 0xA  # 상위 니블
```

따라서 모든 불투명 구간에서 인접 픽셀 두 개가 서로 뒤바뀌었다. 일본어의 곡선과 안티앨리어싱에서는 전체 윤곽이 어느 정도 남았지만, 한글의 1픽셀 직선과 모서리는 좌우로 흩어져 획이 끊긴 것처럼 보였다. `font_dia`와 `font_psp`가 같은 방식으로 깨진 것도 공통 디코더 오류와 일치한다.

## 형식 근거

YCTT `YsFontConverter`의 `create_bitmap` 쓰기 코드는 첫 픽셀을 `current_pixel_byte`의 하위 니블에 넣고, 두 번째 픽셀을 `pixel << 4`로 상위 니블에 더한다. PSP판 원본 일본어와 RC1 한글 글꼴을 이 순서로 읽었을 때 양쪽 모두 정상 자형이 나왔다.

확정한 행 데이터 문법:

```text
repeat until x == bitmap_side:
    u8 transparent_count
    if row ended: break
    u8 opaque_count
    u8 alpha[(opaque_count + 1) // 2]
        first pixel  = byte & 0x0F
        second pixel = byte >> 4
```

- 행은 위→아래, 픽셀은 왼쪽→오른쪽이다.
- 각 행의 첫 `u16`은 행 데이터 상대 오프셋이다.
- 두 번째 `u16`은 렌더링용 보조 구간 정보다.
- YCTT 생성 레코드에서는 보통 `1 + 2×불투명 구간 수`지만, Falcom 원본은 시작·종료 상태를 최적화한 값이 있어 항상 같은 식이 성립하지 않는다.
- 픽셀 디코딩은 행 오프셋과 누적 픽셀 폭으로 경계를 독립 검증한다.
- 한글판 일부 행 오프셋 사이의 0 정렬 바이트는 0인지 확인한 뒤에만 허용한다.

## 교정 전후 판정

| 표본 | 교정 전 | 교정 후 |
|---|---|---|
| 가 | 가로·세로획과 모서리 분산 | `ㄱ`과 `ㅏ` 획 정상 연결 |
| 나 | 세로획과 아래 가로획 단절 | `ㄴ`과 `ㅏ` 정상 연결 |
| 다 | 좌측 사각 획 단절 | `ㄷ`과 `ㅏ` 정상 연결 |
| 라 | `ㄹ` 모서리 분산 | `ㄹ`과 `ㅏ` 정상 연결 |
| 한 | 자모 획 다수 분산 | `ㅎ·ㅏ·ㄴ` 구조 식별 가능 |

`font_dia`는 11×11/전진 폭 13, `font_psp`는 14×14/전진 폭 16이라는 025 판정도 교정 후 그대로 확인됐다.

## 생성·변경 파일

- 교정 도구: `tools/scripts/ys12_ski_glyph_preview.py`
- 회귀 테스트: `tools/scripts/tests/test_ys12_ski_glyph_preview.py`
- 한글 교정 비교 이미지: `.work/ys12-korean-ski-decoder-correction/korean-font-comparison-corrected.png`
- 한글 교정 분석: `.work/ys12-korean-ski-decoder-correction/korean-analysis-corrected.json`
- 일본어 회귀 이미지: `.work/ys12-korean-ski-decoder-correction/japanese-regression/font-comparison.png`
- 024 기존 산출물: `.work/ys12-ski-glyph-preview` 아래 교정 디코더로 재생성
- 025 기존 한글 이미지: `.work/ys12-existing-korean-iso-analysis/korean-font-comparison.png` 재생성
- 정정 문서:
  - `docs/ys12chronicle/result/024-ys2-ski-glyph-preview-validation.md`
  - `docs/ys12chronicle/result/025-existing-korean-iso-comparative-analysis.md`

## SHA-256

- `tools/scripts/ys12_ski_glyph_preview.py`: `CC0A692D41D1F5E734E73E22E2B7B1A57C146F616BA5DEDBF8A9FB1A27C571C7`
- `tools/scripts/tests/test_ys12_ski_glyph_preview.py`: `044AAAAE74FD98503687627163D78ED94988DD698515AC2E2A42D7BB83690842`
- 한글 교정 비교 이미지: `1B0A63587C993F3542196A5616F16C055B9B5547E26B1C13BA8DD7A7CB6D2770`
- 한글 교정 분석 JSON: `A0449BC045C1B311E663ECCD6F6286CA4A00942201DFE377D80BBCC3E0520D4B`
- 일본어 회귀 비교 이미지: `4C810B956A4D422EC385A596A55D8FEA4C86F3B08DC3E91DB2E9C921A7D31AED`

## 검증

- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`: 71개 통과
- 한글 표본 5개 × 두 글꼴: 10개 정상 자형 확인
- 일본어 표본 5개 × 두 글꼴: 10개 정상 자형 확인
- 한글 매핑 슬롯 2,350개 × 두 글꼴: 4,700개 레코드 경계·RLE 디코딩 성공
- 동일 입력 재생성 이미지 SHA-256 일치
- PPSSPP: 실행하지 않음
- 패치 EXE: 실행하지 않음
- ROM 및 `/patched`: 변경 없음

## 결론

사용자의 지적이 맞았으며 최초 미리보기는 정상 추출이 아니었다. 교정된 디코더는 한글과 일본어 양쪽에서 정상 자형을 출력한다. 향후 SKI 글리프 인코더는 반드시 첫 픽셀을 하위 니블, 두 번째 픽셀을 상위 니블에 기록해야 한다.

## 알려진 문제와 임시 파일

- 두 번째 행 메타데이터의 런타임 렌더링 의미 전체는 아직 함수 수준으로 명명하지 못했지만, 픽셀 복원에는 필요하지 않으며 Falcom/YCTT 두 변형을 모두 보존한다.
- 정적 PNG 복원이므로 실제 게임 내 베이스라인과 색상 합성은 후속 런타임 시험 대상이다.
- `.work/ys12-korean-ski-decoder-correction`은 검증 산출물이며 필요하면 폴더 전체를 삭제할 수 있다.
