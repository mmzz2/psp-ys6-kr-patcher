# Ys II 2바이트 글꼴 리소스 원본 추적 결과

## 요약

- 주 대사 글꼴 객체의 원본은 `monde.ys2` 엔트리 833, `data.lst` 이름 `font_dia`로 확정했다.
- 보조 글꼴 객체의 원본은 `monde.ys2` 엔트리 43, `data.lst` 이름 `font_psp`로 확정했다.
- 두 엔트리는 모두 flag `1`, 선두 marker `8`인 압축 래퍼다.
- 압축 해제 후 크기는 각각 `0x10B446`, `0x16695A`이다.
- 독립 압축 해제·재압축 도구가 아직 없으므로 내부 SKI 레코드의 파일 단위 수정 및 재삽입은 아직 준비되지 않았다.
- PPSSPP를 실행하지 않았고 원본 ISO 및 패치 ROM을 수정하지 않았다.

## 주 글꼴 `font_dia`

실행 파일의 `0x141DC` 경로는 `0x14200`에서 `a1=0x341`을 설정하고 `0x1420C`에서 `0x4428C` 로더로 들어간다. `0x341`은 10진수 833이다.

`mondehed.ys2`의 엔트리 833은 다음과 같다.

| 항목 | 값 |
|---|---:|
| 상대 오프셋 | `0x4A394E0` |
| 저장 크기 | `0xA0570` (656,752) |
| flag | `1` |
| 래퍼 marker | `8` |
| 전개 크기 | `0x10B446` (1,094,726) |

`data.lst` 560번 레코드 `font_dia`의 크기도 `0xA0570`이며, 전체 1,169개 레코드에서 이 크기의 일치는 하나뿐이다. 실행 파일의 리소스 번호, `monde` 엔트리, 고유 크기 일치가 함께 성립하므로 주 글꼴 원본으로 확정했다.

## 보조 글꼴 `font_psp`

`0x5184`는 `0x5188`의 delay slot에서 `a1=43`을 설정해 `0xF32C`를 호출한다. 이후 로드된 메모리 아레나의 베이스에 `0x299680`을 더한 포인터가 보조 글꼴 객체로 등록된다.

`mondehed.ys2`의 엔트리 43은 다음과 같다.

| 항목 | 값 |
|---|---:|
| 상대 오프셋 | `0x19D590` |
| 저장 크기 | `0xEBE60` (966,240) |
| flag | `1` |
| 래퍼 marker | `8` |
| 전개 크기 | `0x16695A` (1,468,762) |

`data.lst` 561번 레코드 `font_psp`의 크기는 `0xEBE60`이며 이것도 전체 목록에서 하나뿐이다. 리소스 43 로드와 `+0x299680` 객체 등록 경로까지 연결되므로 보조 글꼴 원본으로 확정했다.

## 로더와 남은 경계

두 경로는 공통적으로 `0xF32C`에서 리소스 정보를 준비하고 `0xF2A4`에서 대상 버퍼로 읽기·전개하는 흐름을 사용한다. 원시 엔트리의 첫 두 u32는 marker `8`과 전개 크기로 해석된다. 저장 데이터는 일반 zlib 스트림이 아니다.

021 단계에서 확인한 `0x44370`은 전개가 끝난 글꼴 객체의 32비트 가변 레코드 오프셋 표를 읽는다. 따라서 다음 미확정 경계는 `0xF2A4` 아래의 marker `8` 디코더다. 이를 복원해야 다음 항목을 파일 상태에서 검증할 수 있다.

- 글리프 인덱스별 오프셋과 빈 슬롯 수
- 각 글리프의 가변 길이 SKI 레코드
- 수정 SKI의 재압축 또는 flag `0` 무압축 저장 가능성
- `mondehed.ys2` 엔트리 오프셋·크기 갱신과 재삽입

PC판 Ys Chronicles 번역 도구 YCTT도 가변 오프셋 표와 SKI 글리프 레코드를 다루지만, 이번 판정은 PSP 실행 파일과 일본판 ISO의 로컬 데이터로 독립 검증했다. PC판 코드는 형식 비교 참고 자료로만 사용했다.

## 생성·변경 파일

- 분석 도구: `tools/scripts/ys12_ys2_font_resource_origin.py`
- 단위 테스트: `tools/scripts/tests/test_ys12_ys2_font_resource_origin.py`
- 분석 JSON: `.work/ys12-double-byte-font-origin/ys2-double-byte-font-origin.json`
- 선택 추출 엔트리:
  - `.work/ys12-double-byte-font-origin/entry-0833-font-dia.raw`
  - `.work/ys12-double-byte-font-origin/entry-0043-font-psp.raw`
- 읽기 전용 분석용 컨테이너: `.work/ys12-double-byte-font-origin/monde.ys2`
- 계획 상태 갱신: `docs/ys12chronicle/plan/022-ys2-double-byte-font-resource-origin-analysis.md`
- 결과 문서: `docs/ys12chronicle/result/022-ys2-double-byte-font-resource-origin-analysis.md`

## SHA-256

- `monde.ys2`: `CB8FC6BE83430CBD868A600F997D9975DA11782E78D98C1C469AD022C53D21EF`
- `font_dia` 원시 엔트리: `5E52913CF905108F7A2906C352DF0A887C04DB2F741E01151CC6A21376ED1A36`
- `font_psp` 원시 엔트리: `9DFE37C61DF6D7974A8C65E80A535B3E11A185FF7D91B96B4489366EB12C291C`
- 분석 도구: `509096BA52D3F2CF8CB4DB59B767D60D5FA93155474B4412B26B61B440905030`
- 단위 테스트: `FC0464467923849D4474D562AB4A70DF489949272E903C7812623718C241CB3C`
- 분석 JSON: `A64BC99CE0F772583F327ECE49FC40F5E0B9D30668E971681162C3FC0DC8059A`

## 검증 결과

- `monde.ys2` 크기: 119,266,456바이트
- 내장 헤더와 별도 `mondehed.ys2`: 동일
- 전체 엔트리 범위와 연속성: 정상
- `font_dia`, `font_psp` 저장 크기의 `data.lst` 일치 수: 각각 1개
- 명령: `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`
- 결과: 60개 테스트 통과
- PPSSPP: 미실행
- 원본 ISO 및 `/patched`: 변경 없음

## 판정과 다음 단계

2바이트 글꼴의 ISO 원본 위치는 해결됐다. 그러나 한글 글리프 직접 교체는 아직 준비되지 않았다. 다음 단계는 `0xF2A4` 하위의 marker `8` 압축 해제 알고리즘을 복원하고 `font_dia`와 `font_psp`를 전개해 SKI 오프셋 표 및 실제 빈 슬롯을 계산하는 작업이다.

전개가 성공하면 먼저 원본 데이터를 다시 동일하게 만들 수 있는 무손실 왕복 검사를 수행해야 한다. 재압축이 어렵다면 `monde` 엔트리 flag를 `0`으로 바꾸고 무압축 SKI를 저장하는 방식이 로더에서 허용되는지 정적으로 검증하는 경로를 우선 검토한다.

## 알려진 문제 및 정리 대상

- marker `8` 독립 디코더와 인코더는 미구현이다.
- 내부 SKI 레코드와 빈 글리프 슬롯은 아직 파일 상태로 검증하지 못했다.
- `.work/ys12-double-byte-font-origin/monde.ys2`는 ISO에서 다시 추출 가능한 119,266,456바이트 분석용 복사본이다. 공간 정리가 필요하면 삭제 가능한 대상으로 분류한다.
- 이번 단계에서 생성한 임시 또는 수정 ROM은 없다.
