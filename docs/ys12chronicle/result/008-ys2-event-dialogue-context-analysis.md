# Ys II 이벤트 대사 문맥·고빈도 opcode 분석 결과

## 결과 요약

남은 고빈도 opcode 10개의 스트림 구조를 실행 코드에서 확정해 이벤트 디스어셈블러 지원 범위를 67개에서 77개로 확장했다. 최우선 대상 `0x32`, `0x3E`, `0x18`, `0x70`은 모두 피연산자 길이를 확정했으며, `0x70`에 포함된 Capstone 미지원 Allegrex 명령은 원시 명령어 단위 분석과 하위 함수 `0xAF60C` 추적으로 해결했다.

type 21 직접·조건부 참조는 007의 고유 427개/간선 437개에서 고유 473개/간선 487개로 증가했다. 이전 427개는 모두 보존됐고 새 텍스트 인덱스 46개를 추가했다.

이벤트 문맥 카탈로그는 직접·조건부 참조와 `0x8E` UI 선택 경로 후보를 합쳐 688개 텍스트, 705개 참조 간선을 JSON과 TSV로 생성했다. 원본 ISO, `ys2.bin`, `libre.ys2`는 수정하지 않았다.

## 입력과 무결성

- 원본 ISO SHA-256: `ED9291D885F4633F5E0730B8D011C4DEABD0E960CFED880749B7F32CF7D8AFAD`
- `ys2.bin` SHA-256: `50B69DAF42E0B2035C85945A76ECE452DA66DCB2BC373D16CE6F367421114E9B`
- `libre.ys2` SHA-256: `7A5151345EA3278F0F859AB50C5655304E2C22E2A154F39EFB3B1BF6923E40F4`
- type 8 진입점: 1,574개
- type 21 텍스트: 6,054개

## 최우선 opcode 분석

| opcode | 처리기 | 구조 | 확인 내용 |
| --- | ---: | --- | --- |
| `0x32` | `0xAF378` | u16 슬롯 + u32 값, 6바이트 | 슬롯의 32비트 값과 피연산자를 XOR |
| `0x3E` | `0xA8664` | signed u16, 2바이트 | signed 확장 후 이벤트 계산 레지스터에 저장 |
| `0x18` | `0xAA0C0` | u16 객체 ID, 2바이트 | 객체 상태가 참이면 record exit, 아니면 fall-through |
| `0x70` | `0xAFB24` | signed fixed-point u32, 4바이트 | `0xAF60C`가 u32를 float로 변환해 전역 값에 저장 |

`0x70` 처리기 `0xAFB44`의 원시 명령 `1C004300`은 일반 MIPS Capstone이 해석하지 못하는 Allegrex 전용 부동소수점 제어 명령이다. 이 명령 자체는 이벤트 스트림을 읽지 않는다. 이어지는 호출 `0xAF60C`가 현재 커서에서 4바이트를 무조건 읽으므로 명령 길이를 확정할 수 있었다.

## 추가 확정 opcode

| opcode | 처리기 | 구조·효과 |
| --- | ---: | --- |
| `0x21` | `0xA98F8` | u16 슬롯, 2바이트 |
| `0x60` | `0xA90CC` | u8 count + count개의 u16 |
| `0x16` | `0xAA148` | 피연산자 없음, 전역 상태에 따른 조건 종료 |
| `0x1A` | `0xAB2E0` | 피연산자 없음, 전역 상태에 따른 조건 종료 |
| `0x1E` | `0xA9560` | 피연산자 없음, 상태 깊이 증가 |
| `0x7B` | `0xB0088` | u32 값, 4바이트 |

`0x16`, `0x18`, `0x1A`에는 `conditional_exit`와 fall-through/record-exit 후속 경로를 기록했다. `0x60`은 count가 내부 임시 저장 한도를 넘어도 모든 u16을 소비하므로 전체 count를 명령 경계 계산에 사용한다.

## 이벤트 해석 통계

| 항목 | 007 | 008 | 변화 |
| --- | ---: | ---: | ---: |
| 지원 opcode | 67 | 77 | +10 |
| 완전 해석 | 599 | 627 | +28 |
| 미확정 opcode 중단 | 708 | 668 | -40 |
| trailing data | 264 | 276 | +12 |
| invalid reference | 3 | 3 | 변화 없음 |
| 공유 스트림 경계 통과 | 87 | 92 | +5 |
| 고유 type 21 직접·조건부 참조 | 427 | 473 | +46 |
| 직접·조건부 참조 간선 | 437 | 487 | +50 |

`truncated`와 `missing_end`는 계속 0개다. 남은 미확정 opcode 상위 항목은 `0x23` 35회, `0x15` 23회, `0x5A` 17회, `0xA4` 11회, `0xB7` 10회, `0x26` 10회, `0x30` 10회, `0x50` 10회, `0x72` 10회다.

## 대사 문맥 카탈로그

새 도구는 각 텍스트 참조에 다음 정보를 연결한다.

- type 8 진입점 번호와 명령 오프셋
- opcode와 기본 블록 ID
- 직접·조건부·UI 선택 후보 참조 종류
- 같은 진입점에서 앞선 조건 종료 명령
- 직전 최대 4개와 직후 최대 3개 명령 요약
- 공유 스트림 경계를 넘는 진입점 여부
- 원래 type 21 분류, flag와 문자열
- 근거 설명과 신뢰도

카탈로그 집계는 다음과 같다.

| 참조 종류 | 간선 수 | 판정 수준 |
| --- | ---: | --- |
| `conditional_text` | 486 | `0x8D` 피연산자로 코드 수준 확정 |
| `direct_text` | 1 | `0x8C` 피연산자로 코드 수준 확정 |
| `selection_text_candidate` | 218 | `0x8E` UI 경로의 유효 type 21 후보, 정확한 표시 역할은 미확정 |
| 합계 | 705 | TSV 데이터 행 수와 일치 |

서로 다른 텍스트는 총 688개다. 직접·조건부 텍스트만 보면 473개이며, `0x8E`에서만 추가된 후보를 포함하면 688개가 된다.

대표 표본:

- 직접 텍스트: 진입점 1060, offset 1, type 21 인덱스 3155, `ボガード`
- 조건부 텍스트: 진입점 79, offset 2, 인덱스 5942, 석판 조사 문장
- 선택 UI 후보: 진입점 338, offset 9, 인덱스 3580, `リリアのベッドだ`
- 다중 참조: 인덱스 7 `EASY`, 참조 2개
- 공유 스트림 참조: 진입점 212, 인덱스 5650

## `0x8E` 선택 UI 구조 검증

처리기 `0xAA3BC`는 다음 구조를 소비한다.

1. count 1바이트
2. selector/object ID u16 한 개
3. 나머지 `count - 1`개의 u16 값
4. 나머지 목록을 선택/UI 생성 경로에 전달

나머지 값 218개는 모두 type 21 범위 안에 있으며 실제 문자열로 복원된다. 기존 카탈로그 기준 161개는 `choice`, 57개는 `prompt_or_control`이다. 후자의 예에는 `リリアのベッドだ`처럼 조사 문장으로 보이는 문자열도 있다.

따라서 `0x8E`가 단순 선택지만 저장한다고 단정하지 않고 `selection_text_candidate`로 분류했다. type 21 인덱스 후보라는 근거는 강하지만 정확한 UI 역할은 후속 런타임 또는 상위 이벤트 문맥 검증이 필요하므로 신뢰도는 `medium`이다. 첫 u16 selector/object ID는 텍스트 참조로 집계하지 않는다.

## 오류 참조 처리

기존 오류 참조 3개는 정상 문맥 카탈로그에서 제외하고 `invalid_references`에 보존했다.

- 진입점 1192: type 21 인덱스 14,080
- 진입점 1325: 인덱스 32,768
- 진입점 1326: 인덱스 32,768

TSV 705개 데이터 행에는 이 세 오류가 포함되지 않는다.

## 생성·변경 파일

- `tools/scripts/ys12_ys2_event_disasm.py`: opcode 10개와 조건 종료·근거 메타데이터 추가
- `tools/scripts/ys12_ys2_event_context.py`: 이벤트 대사 문맥 JSON·TSV 생성 도구
- `tools/scripts/tests/test_ys12_ys2_event_disasm.py`: 고정 피연산자 조건 종료 테스트 갱신
- `tools/scripts/tests/test_ys12_ys2_event_context.py`: 문맥·선택 후보·오류 분리 테스트
- `.work/ys12-initial/PSP_GAME/USRDIR/data2/ys2-event-disassembly.json`
- `.work/ys12-initial/PSP_GAME/USRDIR/data2/ys2-event-dialogue-context.json`
- `.work/ys12-initial/PSP_GAME/USRDIR/data2/ys2-event-dialogue-context.tsv`
- `docs/ys12chronicle/plan/008-ys2-event-dialogue-context-analysis.md`
- `docs/ys12chronicle/result/008-ys2-event-dialogue-context-analysis.md`

## 산출물 무결성

| 파일 | 크기 | SHA-256 |
| --- | ---: | --- |
| `ys2-event-disassembly.json` | 3,361,620 | `1A820C0D2E33FBBC4EC48FBEFE915FAEFEF39238EAA4E311C0ED799DEA9DF998` |
| `ys2-event-dialogue-context.json` | 2,238,340 | `9C266DC484F710FBCE0453996D29B2C0A396D976B95DDAADE151E38931F18E20` |
| `ys2-event-dialogue-context.tsv` | 86,407 | `1A1CC163C70EA4344B734CF1B32C1A9859BE83B02378EF5988901E79A669B6DD` |

## 검증 결과

- Ys II 관련 단위 테스트 22개 전부 통과
- Python 구문 검사 통과
- type 8 진입점 1,574개 예외 없이 전수 처리
- 이전 고유 type 21 참조 427개 전부 보존, 신규 46개 확인
- JSON 참조 간선 705개와 TSV 데이터 행 705개 일치
- `0x8E` 첫 selector ID가 텍스트 후보에 포함되지 않음을 확인
- 오류 참조 3개가 정상 카탈로그와 TSV에서 제외됨을 확인
- 원본 ISO, `ys2.bin`, `libre.ys2` 해시 유지

## 알려진 문제와 다음 단계

화자와 장면 ID는 아직 type 8만으로 확정할 수 없다. 조건 종료 앞의 객체 ID와 flag도 구조는 읽을 수 있지만 실제 런타임 값은 평가하지 않는다. `selection_text_candidate` 218개는 UI 경로가 입증됐으나 선택지, 조사 대상, prompt 등의 세부 역할이 혼재한다.

다음 단계는 남은 `0x23`, `0x15`, `0x5A`를 우선 분석하고, type 8 진입점을 맵·NPC·상호작용 테이블과 연결해 화자·장면·이벤트 종류를 복원하는 작업이 적절하다.

## 임시 산출물 정리

세 JSON·TSV 산출물은 원본에서 재생성 가능하지만 후속 문맥 및 번역 범위 분석에 사용하므로 유지한다. 수정 ROM이나 테스트 ROM은 생성하지 않았으며 삭제 대상 ROM도 없다.
