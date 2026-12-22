# Ys II type 8 활성화·NPC 객체 연결 추적 결과

## 결론

NPC 상호작용 객체와 type 8 이벤트의 직접 연결 구조를 코드와 런타임 메모리로 확정했다.

상호작용 경로의 정적 호출부 `0x77944`는 `s2 + 0x02`에서 u16을 읽어 `a0`에 넣고, `0x77948`에서 type 8 컨텍스트 보장 함수 `0xA633C`를 호출한다. 컨텍스트가 없으면 이 함수는 `0xA628C`로 tail-call하므로 실제 할당 hit의 복귀 주소도 `0x77950`으로 유지된다.

NPC 객체 후보 `s2`의 선두 구조는 다음과 같다.

| 오프셋 | 형식 | 의미 |
|---:|---|---|
| `+0x00` | u16 | 객체 ID |
| `+0x02` | u16 | type 8 이벤트 인덱스 |
| `+0x04` | u16 | 관찰값 `0x0100`; 정확한 비트 의미 미확정 |

테오의 객체는 `object_id=73`, `type8=785`다. 014의 자기소개 대사에 의한 텍스트 귀속과 이번 객체 데이터 흐름이 결합되어 `object_confirmed`로 승격됐다.

## 정적 코드 근거

관심 호출부:

```text
0x77944  96440002  lhu a0, 0x02(s2)
0x77948  0C0298CF  jal 0xA633C
0x7794C  00000000  nop
0x77950  2402FFFE  ...
```

`0xA633C`의 동작:

1. `a0`이 0이면 반환한다.
2. `0xA5EF0`으로 같은 type 8 컨텍스트가 이미 존재하는지 검사한다.
3. 이미 존재하면 반환한다.
4. 없으면 `a0`을 유지한 채 `0xA628C`로 tail-call해 40바이트 영속 컨텍스트 노드를 만든다.

이번 추적은 `0xA633C`와 `0xA628C`를 함께 감시했다. 관심 NPC 대화에서는 `0xA628C`가 포착됐으며, `ra=0x0887B950`이 모든 hit에서 동일했다. 정적 복귀 주소는 `0x77950`으로 위 호출부와 정확히 일치한다.

## 런타임 객체 매핑

| 객체 ID | type 8 | 화자 | 객체 포인터 | hit | 상태 |
|---:|---:|---|---:|---:|---|
| 10 | 776 | 미확정 | `0x09F433EC` | 2 | `object_confirmed` |
| 73 | 785 | テオ | `0x09F47B3C` | 2 | `object_confirmed` |
| 75 | 787 | 미확정 | `0x09F4829C` | 2 | `object_confirmed` |

세 객체 모두 다음 조건을 만족했다.

- type 5 문맥: 2
- 객체 `+0x02`와 함수 인수 `a0`의 type 8 인덱스 일치
- 같은 NPC를 두 번 대화했을 때 객체 포인터·객체 ID·type 8 값 유지
- 객체 `+0x04`: 모두 `0x0100`
- 호출자: 런타임 `0x0887B950`, 정적 `0x77950`

## 014 단계 조건 인수의 보강 해석

014 단계에서 opcode `0x8D`의 첫 u16은 조건 평가 입력이며 단순 화자 ID가 아니라고 판정했다. 이번 세 NPC에서는 그 값이 객체 `+0x00` ID와 일치했다.

| 객체 | 객체 ID | 014 대사 조건 인수 |
|---|---:|---:|
| type 8 776 | 10 | 10 |
| type 8 785 / テオ | 73 | 73 |
| type 8 787 | 75 | 75 |

따라서 NPC 대화 이벤트에서 opcode `0x8D`의 첫 u16은 상호작용 객체를 조건 평가 대상으로 지정하는 객체 ID로 해석할 수 있다. 다만 장면 이벤트 `type8=433`처럼 여러 화자가 한 객체 조건을 공유할 수 있으므로, 이 값은 여전히 보편적인 화자 ID가 아니다.

## 추적 방식

새 추적기는 다음 두 지점에 중단점을 설치했다.

- `0xA633C`: type 8 컨텍스트 존재 검사·보장
- `0xA628C`: 영속 type 8 컨텍스트 할당

관심 인덱스 785, 776, 787만 보존하고 다른 hit는 즉시 재개했다. 각 유효 hit에서 전체 GPR, 스택 0x180바이트, 포인터형 레지스터 주변 0x100바이트, 현재 type 5와 현재 컨텍스트 전역을 수집했다.

`s2`가 세 NPC 사이에서 달라지고 동일 NPC의 반복 대화에서 유지되는 것을 확인한 뒤, 정적 코드에서 `s2 + 0x02`의 직접 소비를 찾아 시간상 인접성이 아닌 코드 데이터 흐름으로 확정했다.

## 생성·변경 파일

- `tools/scripts/nodejs/ys12_ppsspp_type8_activation_trace.js`
- `tools/scripts/ys12_ys2_type8_activation_report.py`
- `tools/scripts/tests/test_ys12_ys2_type8_activation_report.py`
- `.work/ys12-ppsspp-type8-activation-trace/ys2-type8-activation.jsonl`
- `.work/ys12-ppsspp-type8-activation-trace/ys2-type8-object-map.json`
- `.work/ys12-ppsspp-type8-activation-trace/ys2-type8-object-map.tsv`
- `.work/ys12-ppsspp-type8-activation-trace/backup/ppsspp.ini.before`

## 산출물 무결성

| 파일 | 크기 | SHA-256 |
|---|---:|---|
| `ys2-type8-activation.jsonl` | 31,259 | `7F3C28527B97CB4A913947DADD4AE85E9FDCA37F8ADF54B02A83E16BAA742EAA` |
| `ys2-type8-object-map.json` | 3,852 | `9A2794760357102DBCBCAADAE7ECC0FB0BEAE26D87204D13B523DC1AFE0AD8BE` |
| `ys2-type8-object-map.tsv` | 239 | `B1A819626E125A932B36BF2A846B0A4B5B0BC078DD3ED9C18CD68BC0426501A1` |

## 검증

- Ys II 관련 Python 단위 테스트 46개 통과
- 신규 type 8 활성화 보고서 테스트 3개 통과
- 추적기와 중단점 정리 스크립트 Node.js 구문 검사 통과
- 객체 `+0x02`와 `a0` 불일치 입력 거부 테스트 통과
- 3개 객체 매핑을 각각 2회 반복 관찰
- 모든 유효 hit의 호출자 `0x77950` 일치
- 중단점 `0x088AA33C`, `0x088AA28C` 제거 및 CPU 재개 확인
- PPSSPP 정상 종료 확인
- 원본 ISO와 분석 입력 파일을 수정하지 않음

## 설정·세이브 정리

작업 시작 시 PPSSPP 설정은 이전 014 종료 시점과 다른 해시였다. 사용자 측 변경 가능성을 보존하기 위해 015 시작 직전 상태를 새로 백업하고, 작업 종료 후 그 값으로 복원했다.

- 015 시작·복원 SHA-256: `83FB1CF5EB203A4DF3A4402CEA1CD68C3817F1E8FBFD74E0335CE50F4DA2247E`

이번 실행에서 생성된 `ULJM05474autosave`는 삭제하지 않고 다음 위치로 이동했다.

- `.work/ys12-ppsspp-type8-activation-trace/new-autosave`
- 포함 파일: `ICON0.PNG`, `PARAM.SFO`, `SAVEDATA.DAT`

외부 PPSSPP SAVEDATA 경로는 작업 전처럼 Ys II 자동 세이브가 없는 상태다. 삭제 대상 테스트 ROM은 없다.

## 알려진 문제와 다음 단계

- 객체 ID 10과 75의 NPC 이름은 아직 확정하지 않았다.
- 객체 `+0x04`의 `0x0100` 비트 의미와 `+0x06` 이후 필드는 미확정이다.
- 객체는 동적 주소에 배치되므로 포인터 자체를 정적 카탈로그 키로 사용하면 안 된다.
- 다음 단계는 `s2` 객체가 생성·적재되는 함수와 원본 맵 레코드를 역추적해 전체 객체 레코드의 크기, 맵별 배열과 이름·그래픽 참조를 복원하는 것이 적절하다.
- 그 구조가 확인되면 런타임 플레이 없이 맵 객체의 `object_id/type8` 쌍을 전수 추출하고, type 8→type 21 카탈로그와 결합할 수 있다.

