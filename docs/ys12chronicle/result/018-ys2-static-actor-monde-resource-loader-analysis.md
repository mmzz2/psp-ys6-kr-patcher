# Ys II actor 생성·monde 리소스 로더 정적 분석 결과

## 상태

- 완료: 2026-08-27
- PPSSPP 및 다른 에뮬레이터를 실행하지 않았다.
- 원본 ISO, 추출 원본, 저장 데이터와 ROM을 변경하지 않았다.

## 핵심 결론

NPC 이름을 object ID에서 정적으로 복원하는 경로를 확정했다.

`object ID → 실행 파일 actor descriptor → type 21 이름 인덱스 → libre.ys2 이름`

일반 NPC 생성 함수 `0x8D138`은 object ID를 `0x8CCEC`에 전달한다. `0x8CCEC`은 실행 파일 내부 descriptor 표 `0x1479E8`을 함수 `0x10B60`으로 조회한다. 표의 stride는 16바이트다.

descriptor `+0x0A`의 u16 값은 type 21 이름 인덱스다. 값이 0이 아니면 `0xA5DB4`가 해당 type 21 레코드를 해석하고 actor의 표시 텍스트 구조에 전달한다.

따라서 테오는 다음과 같이 완전히 연결된다.

- object ID: 73
- type 8 대화 이벤트: 785
- descriptor 주소: `0x147E78`
- 이름 type 21 인덱스: 86
- 이름: `テオ`
- actor profile 후보: 74

인접 actor도 `74 → type21 87 → エスカ`, `75 → type21 88 → ポロ`로 연속되어 구조를 교차 검증했다.

## actor 생성 경로

### `0x8D138`

- 인수 `a0`: object ID
- 인수 `a1`: 생성 정책 플래그의 하위 8비트
- 빈 actor 슬롯을 찾고 0x3A0바이트 객체를 할당한다.
- `0x8CCEC(actor, object_id)`로 일반 NPC 초기화를 수행한다.
- actor 포인터 표 `0x457B98`에 생성 객체를 등록한다.

017에서 기록했던 0xBBC 할당은 다른 actor 하위 유형 생성 경로 `0x8C3D4`의 크기다. 일반 NPC `0x8D138`의 크기는 0x3A0으로 정정한다.

### `0x8CCEC`

- `0x10B60(object_id)`으로 16바이트 descriptor를 조회한다.
- actor `+0x1D8`: object ID
- actor `+0x1DC`: descriptor `+0x08`의 u16
- actor `+0x1FC`: descriptor `+0x0C`의 u8
- actor `+0x5C`: descriptor `+0x0D`의 u8
- descriptor `+0x0A`가 0이 아니면 type 21 파서 `0xA5DB4`로 이름/짧은 레이블을 해석한다.

### `0x5EAD4`

`0x5EAD4`는 더 큰 객체의 공통 기반 구조를 초기화하는 별도 생성 경로다. `0x8D138`의 일반 NPC 생성 경로에서 직접 호출되지 않으므로 테오 이름·리소스 연결의 공급원으로 채택하지 않았다.

## 16바이트 actor descriptor

| 오프셋 | 형식 | 소비 위치/의미 |
|---:|---|---|
| `+0x00` | float | actor 초기화 스케일/물리 후보 |
| `+0x04` | float | actor `+0x3C` 및 초기화 계산 |
| `+0x08` | u16 | actor `+0x1DC`; actor profile 후보 |
| `+0x0A` | u16 | type 21 이름 인덱스, 확정 |
| `+0x0C` | u8 | actor `+0x1FC` 종류/상태 후보 |
| `+0x0D` | u8 | actor `+0x5C` 범위/크기 후보 |
| `+0x0E` | u16 | 현재 경로에서 미사용/예약 후보 |

`+0x08`은 여러 actor 함수가 소비하지만 `monde` 엔트리 선택 함수로 직접 전달되는 경로는 확인되지 않았다. 따라서 도구에서는 `resource_id`가 아니라 `actor_profile_id`로 보수적으로 명명했다.

## monde 연결 판정

- `monde.ys2`는 1,196개 엔트리의 일반 자원 아카이브다.
- 일반 NPC 생성 `0x8D138 → 0x8CCEC`은 `monde` 로더나 압축 해제 함수로 직접 이어지지 않는다.
- 이름 원천은 `monde`가 아니라 실행 파일 descriptor의 type 21 인덱스와 `libre.ys2`다.
- `actor_profile_id 74`와 `monde` 엔트리 74의 숫자 일치는 직접 참조 근거가 없다.
- `data.lst` 레코드 74도 호출·포인터 연결 없이 숫자만 같으므로 채택하지 않았다.

따라서 이번 단계에서 확정된 것은 NPC 이름 연결이며, 그래픽·모델의 최종 `monde` 엔트리는 미확정이다.

## 카탈로그 확장

`ys12_ys2_npc_object_catalog.py`가 다음 정보를 추가 출력한다.

- actor descriptor 256개
- 이름 type 21 인덱스와 해독된 이름
- actor profile 후보
- actor 종류·범위 후보
- 기존 object ID/type 8 및 actor 설정 묶음

테오 TSV 행의 주요 값:

`type5=2, offset=667, object=73, type8=785, name=テオ, name_type21=86, actor_profile=74`

## 변경 파일

- `tools/scripts/ys12_ys2_npc_object_catalog.py`
  - 재배치 적용 actor descriptor 표 추출
  - type 21 이름 연결
  - actor profile 및 종류·범위 후보 JSON/TSV 출력
- `tools/scripts/tests/test_ys12_ys2_npc_object_catalog.py`
  - 이름·프로필 TSV 회귀 검증

## 생성 산출물

- `.work/ys12-static-actor-monde-resource/ys2-actor-resource-catalog.json`
  - SHA-256: `F12AA27AEC54C9A77580ADD917F18D18BACB5E3521D8965C0887D5C793910DA0`
- `.work/ys12-static-actor-monde-resource/ys2-actor-resource-catalog.tsv`
  - SHA-256: `891A566CC35823CB05949BF0E77E1E94BC8B58B3CD622E87E3DFEC224F7BA5AA`

## 검증

- Ys12 관련 단위 테스트 50개 통과
- `73→785→type21 86→テオ` 연결 확인
- 인접 `74→87→エスカ`, `75→88→ポロ` 확인
- 기존 544개 매핑과 증거 분류 유지
- 원본 `ys2.bin` SHA-256: `50B69DAF42E0B2035C85945A76ECE452DA66DCB2BC373D16CE6F367421114E9B`
- 원본 `libre.ys2` SHA-256: `7A5151345EA3278F0F859AB50C5655304E2C22E2A154F39EFB3B1BF6923E40F4`
- 작업 종료 시 PPSSPP 프로세스가 실행 중이지 않음을 확인

## 알려진 한계와 다음 단계

- actor profile ID가 최종 그래픽·모델 자원으로 변환되는 소비 경로는 아직 완전히 복원하지 않았다.
- 이름이 없는 descriptor와 310개 원시 opcode 후보는 확정 NPC 카탈로그에서 별도로 취급해야 한다.
- 다음 단계는 PPSSPP 없이 actor `+0x1DC` 소비 함수 중 일반 NPC 렌더링 경로를 좁혀 `data.lst`/`monde` 엔트리 선택까지 역추적하는 것이다.

## 임시 파일 정리

- 새 ROM과 임시 ROM은 생성하지 않았다.
- `.work/ys12-static-actor-monde-resource`의 JSON/TSV는 후속 분석 근거로 보존한다.
