# Ys II 맵 NPC 객체 로더·원본 레코드 분석 결과

## 상태

- 완료: 2026-08-27
- 원본 ISO 및 추출 원본은 변경하지 않았다.
- 패치 ROM은 생성하지 않았다.

## 핵심 결론

NPC 상호작용 레코드는 독립 배열이 아니라 더 큰 actor 객체의 `+0x21C`에 포함된다. 상호작용 함수 `0x77598`은 `0x775D8`에서 `s2 = actor + 0x21C`를 만든다.

확정된 최소 구조는 다음과 같다.

| actor 기준 | `s2` 기준 | 형식 | 의미 |
|---:|---:|---|---|
| `+0x21C` | `+0x00` | `u16` | object ID |
| `+0x21E` | `+0x02` | `u16` | type 8 이벤트 인덱스 |
| `+0x220` | `+0x04` | `u16` | 상호작용 플래그(관찰값 `0x0100`) |

`object_id → type8_index`의 정적 원천은 `monde.ys2`의 고정 NPC 레코드가 아니라 `libre.ys2` type 5 시나리오의 opcode `0x84`이다. 핸들러 `0xAAF0C`는 `u16 object_id, u16 type8_index`를 읽고 마지막에 `sh v1, 0x21E(v0)`로 actor에 이벤트 번호를 기록한다.

## 테오 구간 교차 검증

type 5 레코드 2에서 다음 바이트코드가 확인됐다.

| 명령 오프셋 | 바이트 | object ID | type 8 | 근거 |
|---:|---|---:|---:|---|
| 364 | `84 0A 00 08 03` | 10 | 776 | 런타임 확인 |
| 667 | `84 49 00 11 03` | 73 | 785 | 테오 대화 및 런타임 확인 |
| 735 | `84 4B 00 13 03` | 75 | 787 | 런타임 확인 |

사용자가 맵 재진입 후 테오와 대화한 흐름까지 확인했다. 기존 015 결과의 `73 → 785`와 정적 opcode가 일치한다.

## 동적 로더 추적 결과

- 최초 테오 상호작용 포인터: `s2=0x09F47B3C`, actor=`0x09F47920`
- 맵 재진입 후: `s2=0x09F47EEC`, actor=`0x09F47CD0`
- 주소가 바뀌므로 런타임 포인터를 영구 식별자로 사용할 수 없다.
- 관찰된 초기화/쓰기 지점:
  - `0x1030A8`, `0x1030AC`: 메모리 초기화
  - `0x8CD20`: actor `+0x21C` 초기 바이트 기록
  - `0xAAF40`: opcode `0x84`의 actor `+0x21E` 기록
  - `0x78BB0`: actor `+0x221` 플래그 상위 바이트 기록

중간에 이전 주소가 다른 actor에 재사용되었으므로 각 쓰기가 모두 테오 전용이라는 뜻은 아니다. 다만 일반 actor 생성 경로와 `0x84`의 필드 기록 위치를 확인하는 근거로 유효하다.

## 정적 추출 결과

새 카탈로그 도구는 type 5 전체 214개 레코드를 검사했다.

- 총 후보: 544개
- 런타임 확인: 3개
- 보수적 디스어셈블에서 명령 경계 확인: 212개
- 원시 바이트 후보: 329개

`raw_opcode_candidate`는 미지원 opcode 때문에 보수적 순회가 먼저 중단된 영역의 바이트 패턴이다. 명령 경계가 증명되지 않았으므로 확정 매핑으로 취급하면 안 된다.

생성 분석물:

- `.work/ys12-map-npc-object-loader/ys2-npc-object-catalog.json`
- `.work/ys12-map-npc-object-loader/ys2-npc-object-catalog.tsv`
- `.work/ys12-map-npc-object-loader/ys2-theo-object-writes.jsonl`
- `.work/ys12-map-npc-object-loader/ys2-theo-pointer.jsonl`
- `.work/ys12-map-npc-object-loader/ys2-theo-pointer-after-reentry.jsonl`

## 변경 파일

- `tools/scripts/ys12_ys2_event_disasm.py`: opcode `0x84`를 `assign_object_type8`로 의미 분석
- `tools/scripts/ys12_ys2_npc_object_catalog.py`: type 5 객체/type 8 매핑 JSON·TSV 추출기
- `tools/scripts/tests/test_ys12_ys2_event_disasm.py`: `0x84` 회귀 테스트
- `tools/scripts/tests/test_ys12_ys2_npc_object_catalog.py`: TSV 출력 테스트
- `tools/scripts/nodejs/ys12_ppsspp_object_loader_watch.js`: 제한된 객체 쓰기 추적
- `tools/scripts/nodejs/ys12_ppsspp_memory_breakpoint_cleanup.js`: 메모리 중단점 정리

## 검증

- `python -m unittest tools.scripts.tests.test_ys12_ys2_event_disasm tools.scripts.tests.test_ys12_ys2_npc_object_catalog`
  - 13개 테스트 통과
- 원본 `libre.ys2` SHA-256: `7A5151345EA3278F0F859AB50C5655304E2C22E2A154F39EFB3B1BF6923E40F4`
- 입력 `EBOOT.BIN` SHA-256: `4757C5741738E0A9F3F6CFE2C0F3492FE5EBED4FFA213D9E32C2C0F13C807F0B`
- PPSSPP 설정 복원 후 SHA-256: `83FB1CF5EB203A4DF3A4402CEA1CD68C3817F1E8FBFD74E0335CE50F4DA2247E` (백업과 일치)
- 분석용 자동 저장은 `.work/ys12-map-npc-object-loader/new-autosave`로 회수했다.
- 메모리 중단점은 제거했고 PPSSPP 프로세스는 종료했다.

## 알려진 한계와 다음 단계

- actor 전체 크기와 모든 필드의 의미는 아직 확정하지 않았다.
- 이름·그래픽·모델 참조는 이 6바이트 상호작용 레코드에 없으며 별도 actor 생성 데이터 추적이 필요하다.
- 329개 원시 후보를 확정하려면 type 5 미지원 opcode를 더 해석해 명령 경계를 넓혀야 한다.
- 다음 분석은 opcode `0x84` 확정 카탈로그를 출발점으로 NPC 이름/표시 리소스 또는 맵별 actor 생성 명령을 연결하는 것이 적절하다.

## 임시 파일 정리 대상

- `.work/ys12-map-npc-object-loader/new-autosave`: 이번 분석에서 생성·갱신된 임시 자동 저장. 후속 동적 분석에 재사용하지 않으면 삭제 가능하다.
- 카탈로그와 추적 로그는 분석 근거이므로 현재는 보존한다.
