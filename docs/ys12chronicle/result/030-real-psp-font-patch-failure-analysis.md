# `font_psp` 패치 ISO 실기 종료 원인 분석 결과

## 결론

실행 직후 검은 화면에서 PSP 전원이 꺼진 주된 원인은 새 SKI 글리프 레코드의 4바이트 정렬 누락이었다.

- RC1 한글 글리프 2,350개는 상대 오프셋과 레코드 span이 모두 4바이트 정렬이다.
- 최초 생성본은 오프셋 1,747개와 span 1,751개가 비정렬이었다.
- 레코드를 4바이트 정렬한 D부터 실기에서 게임이 정상 실행됐다.
- 4bpp 안티앨리어싱을 복원한 E도 정상 실행되고 글자도 정상 표시됐다.

RC1 레코드 헤더 마지막 바이트 `0x03`을 최초 생성기가 `0x00`으로 기록한 문제도 함께 교정했다. C에서 `0x03`만 고쳤을 때는 실패했으므로 단독 종료 원인은 아니지만 RC1 구조를 재현하기 위한 필수 조건으로 유지한다.

## 실기 대조 결과

| 대조본 | 조건 | 실기 결과 | 판정 |
|---|---|---|---|
| A | RC1 SKI 그대로, 현재 marker `8` 인코더로만 재압축 | 정상 실행·대사 정상 | 압축 및 ISO 교체 정상 |
| B | 새 단색 글리프, RC1과 동일한 전체 SKI 크기 | 검은 화면 후 종료 | 크기 증가가 단독 원인이 아님 |
| C | B + 헤더 형식값 `0x03` | 검은 화면 후 종료 | 헤더만으로 해결되지 않음 |
| D | C + 모든 레코드 4바이트 정렬 | 정상 실행 | 정렬 누락이 주된 종료 원인 |
| E | D 구조 + 4bpp 안티앨리어싱, 확장 SKI | 정상 실행·글자 정상 | 최종 방식 확정, 크기 증가 허용 |

## 구조 분석

### marker `8`

- RC1: 전개 1,468,762바이트, 23블록, 스트림 692,752바이트
- 최초 실패본: 전개 1,530,353바이트, 25블록, 스트림 763,198바이트
- A가 실기에서 정상 실행됐으므로 현재 marker `8` 인코더는 호환된다.
- 공개 Falcom PSP 디코더의 플래그, 역참조, 종료 토큰 및 블록당 65,536바이트 버퍼 조건과도 일치한다.

### 최종 SKI 불변식

- advance 16
- side 14
- 헤더 마지막 형식 바이트 `0x03`
- 상대 오프셋 4바이트 정렬
- 레코드 span 4바이트 정렬
- 정렬 패딩은 0
- 4bpp 픽셀은 하위 니블→상위 니블 순서

최초 로컬 디코더는 형식 바이트와 정렬을 검증하지 않아 잘못된 레코드도 통과시켰다. 빌더는 이제 대상 2,350개에 대해 위 조건을 강제하고 하나라도 다르면 출력을 중단한다.

## 최종 패치 방식

1. 선택한 폰트를 지정 크기로 14×14, 4bpp 렌더링한다.
2. 글리프 헤더 형식값을 `0x03`으로 기록한다.
3. 각 레코드를 0으로 패딩해 span을 4바이트 정렬한다.
4. 모든 상대 오프셋과 span을 전수 검사한다.
5. SKI 디코딩 및 marker `8` 압축 왕복을 검증한다.
6. 966,240바이트 `_sk` 저장 영역 안에서 후행 0 패딩한다.
7. ISO의 기존 `font_psp._sk` extent만 교체한다.

## 최종 실기 검증본

- 경로: `patched/ys12chronicle-font-psp-nanumsquareroundb/Ys I & II Chronicles (Kor) RC1 - NanumSquareRoundB font_psp test.iso`
- 폰트: `NanumSquareRoundB.ttf`, 14px
- SKI 크기: 1,534,046바이트
- SKI SHA-256: `2CDB036D655420BA63C2EB00AAC39EEE593FEE4FB4A7BE65532F14DBDCF4DD97`
- `_sk` SHA-256: `8BA2CB2AC97DF4BA72ADD523CC8126EBE72C02400BF321B5BB79B44904ECD3BC`
- ISO SHA-256: `738B7DC1FDEE85EC4C1BB64A4BFD2A32F57D1D4F5E498E7928088E056DDB089B`
- 실기 결과: 정상 실행, 글자 정상 표시

GUI 공통 빌더로 다시 생성한 ISO도 실기 성공 E와 같은 SHA-256이다.

## 검증

- 대상 2,350개 형식 바이트 `0x03`: 전수 일치
- 대상 상대 오프셋·span: 전수 4바이트 정렬
- 영역 밖 글리프: 0
- SKI·marker `8` 왕복: 일치
- ISO 변경 범위: `font_psp._sk` extent 내부만
- `test_ys12*.py`: 79개 통과
- 실기 A·D·E 정상, B·C 실패

## 생성·변경 파일

- `tools/scripts/ys12_font_psp_build.py`
- `tools/scripts/tests/test_ys12_font_psp_build.py`
- `tools/scripts/ys12_marker8_reencode.py`
- 계획·결과 문서 030
- 028·029 결과 문서 최종 해시 및 실기 상태 갱신

## 정리 대상

원인 분석용 A~E ISO는 최종 검증본과 중복되거나 실패 진단용이므로 삭제할 수 있다.

- `patched/ys12chronicle-real-psp-diagnostics/A - RC1 font reencoded control.iso`
- `patched/ys12chronicle-real-psp-diagnostics/B - NanumSquareRoundB fixed-size binary.iso`
- `patched/ys12chronicle-real-psp-diagnostics/C - NanumSquareRoundB header03 fixed-size binary.iso`
- `patched/ys12chronicle-real-psp-diagnostics/D - NanumSquareRoundB header03 aligned fixed-size binary.iso`
- `patched/ys12chronicle-real-psp-diagnostics/E - NanumSquareRoundB header03 aligned antialias.iso`

`.work/ys12-real-psp-failure`도 재생성 가능한 진단 산출물이다. 이번 단계에서는 기록 보존을 위해 삭제하지 않았다.
