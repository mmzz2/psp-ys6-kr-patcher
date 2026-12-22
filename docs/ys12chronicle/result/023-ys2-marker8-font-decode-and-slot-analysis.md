# Ys II marker 8 글꼴 전개·CP932 슬롯 분석 결과

## 요약

- marker `8` 압축 스트림의 독립 Python 디코더를 구현했다.
- `font_dia`와 `font_psp`를 선언된 크기와 정확히 일치하게 전개했다.
- 두 SKI는 각각 8,836개 슬롯을 가지며 `47 × 188` CP932 조회 표와 일치한다.
- 양쪽 글꼴에서 모두 공백이고 type 21 대사에서 사용되지 않는 안전 후보는 1,212개다.
- 안전 후보 중 384개는 표준 CP932 문자로 디코딩되고, 828개는 게임 렌더러에는 유효하지만 표준 CP932에는 배정되지 않은 원시 코드다.
- marker `8` 인코더는 아직 없으므로 실제 글리프 삽입과 아카이브 재구축은 후속 단계로 분리한다.
- PPSSPP를 실행하지 않았고 원본 ISO와 패치 ROM을 수정하지 않았다.

## marker `8` 형식

실행 파일의 리소스 읽기 경로를 다시 분석한 결과는 다음과 같다.

- `0xF2A4`: 캐시 복사와 스트림 읽기를 선택하는 상위 계층
- `0xF138`: 스트림 읽기 준비
- `0xE64C0`: 읽기 방식 분기
- type/mode `8`: `0xE6468`을 거쳐 하위 읽기·전개 경로 진입

공개된 Falcom PSP 추출 구현의 `CEgPacks2::UnpackBZMode2` 토큰 문법을 참고한 뒤 일본판 PSP 엔트리로 독립 검증했다. 실제 marker `8` 래퍼는 다음 구조다.

```text
u32 marker = 8
u32 total_unpacked_size
repeat until total_unpacked_size:
    u16 block_size
    BZ token stream[block_size - 2]
    u8 nonzero_continuation  # 다음 블록이 있을 때
```

BZ 토큰은 LSB 우선 flag 비트, literal, 짧은/긴 역참조, 반복 바이트와 종료 토큰을 사용한다. 디코더는 다음 오류를 모두 거부한다.

- 잘린 flag·payload·블록
- 출력 범위 밖 역참조
- 선언 크기 초과·미달
- 블록 내부 미소비 데이터
- 조기 종료 continuation

## 글꼴 전개 결과

| 항목 | `font_dia` | `font_psp` |
|---|---:|---:|
| 원시 저장 크기 | 656,752 | 966,240 |
| 전개 크기 | 1,094,726 | 1,468,762 |
| BZ 블록 수 | 17 | 23 |
| 토큰 수 | 413,795 | 606,909 |
| 전개 SHA-256 | `1C5D0E361BC42CBBA0B47188F99F7201F6D345E8A402C655EAF27DD4A1F645E8` | `698A30A8B83169E4A0A3192B74DE7B52030C208169E116CB9300A0327752057D` |

두 결과 모두 래퍼에 선언된 전개 크기와 정확히 일치한다. 마지막 블록 뒤에는 11~13바이트의 컨테이너 후행 데이터가 있으며 BZ 스트림에는 포함되지 않는다.

## SKI 구조 검증

두 파일의 선두 u16은 모두 8,836(`0x2284`)이다. 이는 다음 렌더러 코드 영역과 정확히 일치한다.

- lead `0x81–0x9F`: 31행
- lead `0xE0–0xEF`: 16행
- 행당 trail: 188개
- 합계: `(31 + 16) × 188 = 8,836`

오프셋 표 크기는 `8,836 × 4`이며 데이터 시작은 파일 오프셋 35,346(`0x8A12`)이다. 런타임 `0x44370`의 `base + count × 4 + offset + 2` 계산과 일치한다.

| 항목 | `font_dia` | `font_psp` |
|---|---:|---:|
| 전체 슬롯 | 8,836 | 8,836 |
| 고유 글리프 레코드 | 7,580 | 7,390 |
| 공유 슬롯 수 | 1,256 | 1,446 |
| 공백 레코드 공유 슬롯 | 1,257 | 1,447 |

모든 고유 오프셋이 데이터 범위 안에 있고 다음 고유 레코드와 역전·중첩하지 않음을 확인했다. 각 레코드의 16바이트 헤더, 행 정보 표, 행 데이터 오프셋도 해당 레코드 범위 안에 있음을 검증했다.

## CP932 슬롯 판정

두 글꼴과 type 21 대사 사용량을 결합한 결과는 다음과 같다.

| 분류 | 수량 |
|---|---:|
| 전체 렌더러 슬롯 | 8,836 |
| Python CP932로 디코딩 가능한 슬롯 | 7,336 |
| type 21에서 사용 중 | 1,518 |
| type 21에서 미사용 | 7,318 |
| 양쪽 글꼴에서 공백 | 1,213 |
| 공백이면서 type 21 미사용 | 1,212 |
| 안전 후보 중 표준 CP932 코드 | 384 |
| 안전 후보 중 원시 코드 전용 | 828 |

인덱스 0, 코드 `0x8140`은 공백 글리프 자체이며 실제 대사에서도 사용되므로 안전 후보에서 제외했다. 나머지 1,212개는 양쪽 글꼴의 오프셋이 모두 공백 레코드 `0`을 가리키며 type 21에서도 사용되지 않는다.

원시 코드 전용 후보도 lead/trail 범위 자체는 렌더러가 받아들인다. 다만 Python의 일반 CP932 인코더는 이들을 생성하지 못하므로 후속 대사 인코더가 코드 바이트를 직접 기록해야 한다.

## 알려진 문자 교차 검증

| 문자 | 코드 | 인덱스 | `font_dia` 오프셋 | `font_psp` 오프셋 | type 21 사용 수 |
|---|---:|---:|---:|---:|---:|
| あ | `0x82A0` | 283 | 30,328 | 36,268 | 0 |
| ア | `0x8341` | 377 | 41,356 | 50,840 | 0 |
| 日 | `0x93FA` | 3,569 | 455,384 | 598,852 | 87 |
| テ | `0x8365` | 413 | 45,888 | 56,748 | 101 |
| オ | `0x8349` | 385 | 42,292 | 52,024 | 98 |

모든 표본이 021 단계 수식으로 계산한 인덱스와 실제 비공백 SKI 레코드에 연결됐다.

## 재삽입 경로 판정

이번 단계에서는 marker `8` 디코더만 구현했으며 인코더는 구현하지 않았다. 다음 구현 단계의 우선순위는 다음과 같다.

1. 수정한 SKI를 무압축 `monde` 엔트리로 저장하고 엔트리 flag를 `0`으로 전환하는 격리 시험
2. `mondehed.ys2`에서 대상 이후 엔트리 오프셋·크기와 암호화 테이블 갱신
3. `data.lst`의 `font_dia`·`font_psp` 크기 필드 갱신 여부 검증
4. 무압축 경로가 실패할 경우 marker `8` 인코더 구현

flag `0` 엔트리는 기존 아카이브에서 원시 RIFF 같은 비압축 데이터를 직접 읽는 데 사용된다. 또한 `0xF2A4`는 flag 상태에 따라 캐시 복사와 스트림 읽기 경로를 분리한다. 따라서 무압축 전환이 가장 단순한 첫 시험이지만, 실제 수정 ROM에서의 성공은 아직 검증되지 않았다.

## 생성·변경 파일

- marker `8` 디코더: `tools/scripts/ys12_marker8.py`
- SKI 분석기: `tools/scripts/ys12_ski_font.py`
- 테스트:
  - `tools/scripts/tests/test_ys12_marker8.py`
  - `tools/scripts/tests/test_ys12_ski_font.py`
- 전개 글꼴:
  - `.work/ys12-marker8-font-decode/font_dia.ski`
  - `.work/ys12-marker8-font-decode/font_psp.ski`
- 디코드 보고서:
  - `.work/ys12-marker8-font-decode/font_dia-decode.json`
  - `.work/ys12-marker8-font-decode/font_psp-decode.json`
- 슬롯 분석:
  - `.work/ys12-marker8-font-decode/ys2-ski-slot-analysis.json`
  - `.work/ys12-marker8-font-decode/ys2-ski-slots.tsv`
- 계획 상태 갱신: `docs/ys12chronicle/plan/023-ys2-marker8-font-decode-and-slot-analysis.md`
- 결과 문서: `docs/ys12chronicle/result/023-ys2-marker8-font-decode-and-slot-analysis.md`

## 주요 SHA-256

- `tools/scripts/ys12_marker8.py`: `5BF9FAFF5AB1F3DA93ECD4056D2F2927EC97220DF4BE36CEE17751AA3A51AAC9`
- `tools/scripts/ys12_ski_font.py`: `8B9A7DC59179237FF47F40F62246B77E20F60B056FB017A71336F8E1D01D9A6B`
- `font_dia.ski`: `1C5D0E361BC42CBBA0B47188F99F7201F6D345E8A402C655EAF27DD4A1F645E8`
- `font_psp.ski`: `698A30A8B83169E4A0A3192B74DE7B52030C208169E116CB9300A0327752057D`
- 슬롯 분석 JSON: `91F4ED005E839F147AC5E515B60CCC602CFC6621D929BE9CC00175567B9B972E`
- 슬롯 TSV: `FD80ED7A119F24F369A257D75BACDB80F4EFBEAFCFE59337BEEB6E2F28C573D5`

## 검증 결과

- marker `8` 두 엔트리: 선언 크기까지 전개 성공
- BZ 블록: 모든 내부 바이트 소비 및 종료 토큰 검증
- SKI 고유 레코드: `font_dia` 7,580개, `font_psp` 7,390개 검증
- CP932 표본 5개: 계산 인덱스와 실제 레코드 연결 성공
- 명령: `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`
- 결과: 65개 테스트 통과
- PPSSPP: 미실행
- 원본 ISO 및 `/patched`: 변경 없음

## 알려진 문제 및 다음 단계

- 1,212개 후보는 type 21 대사와 두 글꼴만 기준으로 한 보수적 결과다. 메뉴·이미지·실행 파일 내 문자열에서 동일 원시 코드를 직접 쓰는 경우까지는 아직 전역 감사하지 않았다.
- 안전 후보 슬롯은 현재 모두 공백 레코드 하나를 공유한다. 각 한글 글리프를 넣으려면 SKI 끝에 새 레코드를 추가하고 해당 오프셋 표 항목을 갱신해야 한다.
- marker `8` 인코더와 `monde` 수정 빌더는 미구현이다.
- 실제 한글 필요 글자 수가 1,212개를 넘으면 미사용 비공백 레코드 재활용 또는 글리프 동적 확장 정책이 추가로 필요하다.
- 다음 단계는 한글 필요 글자 수 산출, SKI 글리프 생성기와 무압축 `monde` 격리 작업본 구축 계획이다.
- 이번 단계에서 생성한 임시 또는 수정 ROM은 없다.
