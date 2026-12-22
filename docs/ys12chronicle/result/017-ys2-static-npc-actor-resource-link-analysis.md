# Ys II NPC actor·리소스 정적 연결 분석 결과

## 상태

- 완료: 2026-08-27
- PPSSPP 및 다른 에뮬레이터를 실행하지 않았다.
- 원본 ISO, 추출 원본, 저장 데이터와 ROM을 변경하지 않았다.

## 결론

type 5 레코드 2에서 NPC actor를 설정하는 34바이트 고정 묶음을 정적으로 복원했다.

`0x80 → 0x84 → 0xAA → 0xA6`

네 명령은 동일한 object ID를 사용하며 각각 actor의 생성·배치, type 8 대사 연결, 범위 계열 값, 상태 값을 설정한다. 테오(object ID 73)는 이 완전한 묶음에 포함된다.

이 단계에서는 이름이나 그래픽 ID를 확정하지 못했다. 특히 `0xA6` 값은 발견된 NPC 10명 모두 `1`이므로 NPC별 그래픽·이름 식별자가 아니다. 현재 정적으로 확정된 값은 actor 배치와 상호작용 범위에 가까운 수치 구조다.

## 명령별 정적 근거

| opcode | 핸들러 | 피연산자 | 확인된 동작 |
|---:|---:|---|---|
| `0x80` | `0xAC64C` | u16 5개 | object ID로 actor를 찾거나 생성하고 transform 계열 값 설정 |
| `0x83` | `0xA7298` | u16 object ID | object ID를 해석해 actor 활성화/갱신 함수 호출 |
| `0x84` | `0xAAF0C` | object ID, type 8 | actor `+0x21E`에 type 8 인덱스 기록 |
| `0xAA` | `0xAC114` | object ID, u16 5개 | actor `+0x110`부터 `+0x120`까지 값 기록 |
| `0xA6` | `0xA9BDC` | object ID, u16 값 | actor `+0xC4`에 값 기록하고 `+0x108` 활성 상태 설정 |

object 검색 함수 `0x8C38C`는 최대 256개 actor 슬롯을 순회하며 actor `+0x1D8`의 object ID를 비교한다. actor 한 개의 할당 크기는 생성 경로에서 `0xBBC`로 확인된다.

## 테오 actor 설정

type 5 레코드 2, 블록 오프셋 656:

| 항목 | 값 |
|---|---|
| object ID | 73 |
| type 8 | 785 |
| `0x80` 나머지 값 | `1, 1456, 704, 1024` |
| actor `+0x110..+0x120` 값 | `1328, 624, 272, 160, 1000` |
| actor `+0xC4` 값 | `1` |

같은 레코드에서 완전한 actor 설정 묶음 10개를 찾았다. object ID와 type 8은 다음과 같다.

`4→775`, `10→776`, `61→777`, `9→778`, `18→779`, `5→782`, `73→785`, `74→786`, `75→787`, `14→789`

## 카탈로그 개선

새 opcode 지원으로 `0x84` 후보의 증거 분류가 다음과 같이 개선됐다.

| 분류 | 016 | 현재 | 변화 |
|---|---:|---:|---:|
| 런타임 확인 | 3 | 3 | 0 |
| 명령 경계 확인 | 212 | 231 | +19 |
| 원시 후보 | 329 | 310 | -19 |
| 전체 | 544 | 544 | 0 |

완전한 34바이트 actor 설정 묶음은 10개이며 모두 type 5 레코드 2에 있다. 다른 레코드의 `0x84`는 동일한 생성 묶음이 아니라 기존 actor의 이벤트 변경 등 다른 문맥일 수 있으므로 그대로 확정하지 않았다.

## 변경 파일

- `tools/scripts/ys12_ys2_event_disasm.py`
  - opcode `0x80`, `0x83`, `0xA6`, `0xAA` 의미 분석 추가
- `tools/scripts/ys12_ys2_npc_object_catalog.py`
  - 엄격한 actor 설정 묶음 인식
  - JSON/TSV에 transform, actor `+0x110`, actor `+0xC4` 값 추가
- `tools/scripts/tests/test_ys12_ys2_event_disasm.py`
- `tools/scripts/tests/test_ys12_ys2_npc_object_catalog.py`

## 생성 산출물

- `.work/ys12-static-npc-actor-resource/ys2-npc-actor-catalog.json`
  - SHA-256: `42CEEC8D003FF6967E93978858B1DB704654CB3F86968D494BFD8947A3FFBE45`
- `.work/ys12-static-npc-actor-resource/ys2-npc-actor-catalog.tsv`
  - SHA-256: `7F4CB702C33BFEFC4F85418E5175564C5542D2EA1A634562809922645D0EE0BC`

## 검증

- Ys12 관련 단위 테스트 50개 통과
- 테오 `73→785`, 기존 `10→776`, `75→787` 유지 확인
- actor 설정 묶음은 네 명령의 object ID가 모두 같은 경우만 채택
- 원본 `ys2.bin` SHA-256: `50B69DAF42E0B2035C85945A76ECE452DA66DCB2BC373D16CE6F367421114E9B`
- 원본 `libre.ys2` SHA-256: `7A5151345EA3278F0F859AB50C5655304E2C22E2A154F39EFB3B1BF6923E40F4`
- 작업 종료 시 PPSSPP 프로세스가 실행 중이지 않음을 확인

## 알려진 한계와 다음 단계

- actor `+0x110..+0x120` 값의 개별 명칭은 아직 확정하지 않았다. 값의 분포와 `0x853BC` 소비 코드를 더 분석해야 한다.
- NPC 이름과 그래픽/모델 참조는 이번 type 5 설정 묶음에 직접 들어 있지 않다.
- 다음 단계에서는 에뮬레이터 없이 actor 생성 함수 `0x8D138`, actor 초기화 함수 `0x5EAD4`, `monde.ys2` 로더와 actor 리소스 필드의 연결을 정적으로 추적할 수 있다.
- 원시 후보 310개는 추가 opcode 경계가 확인되기 전까지 확정 매핑으로 사용하면 안 된다.

## 임시 파일 정리

- 새 ROM과 임시 ROM은 생성하지 않았다.
- `.work/ys12-static-npc-actor-resource`의 JSON/TSV는 후속 정적 분석 근거로 보존한다.
