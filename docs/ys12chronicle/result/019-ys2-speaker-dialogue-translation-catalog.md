# Ys II 화자별 대사 번역 카탈로그 구축 결과

## 상태

- 완료: 2026-08-27
- PPSSPP 및 다른 에뮬레이터를 실행하지 않았다.
- 원본 ISO, 추출 원본, 저장 데이터와 ROM을 변경하지 않았다.
- 실제 번역문 작성과 ROM 삽입은 수행하지 않았다.

## 핵심 결과

정적으로 확정 가능한 NPC 이름·object ID·type 8 이벤트를 type 21 대사까지 연결한 번역용 카탈로그를 생성했다.

- 화자/root type 8 묶음: 27개
- 대사 행: 92개
- 고유 type 21 대사: 92개
- 모든 92개 대사에서 명령의 화자 인수가 해당 NPC object ID와 일치
- 줄바꿈 포함 대사: 73개
- `#W/#w` 제어코드 포함 대사: 현재 확정된 92개에는 없음

이 수치는 게임 전체 type 21 레코드 수가 아니라, 현재 정적으로 화자까지 연결되고 명령 경계가 확인된 안전한 번역 우선 집합이다.

## 공유 type 8 레코드 복원

기존 디스어셈블러는 첫 종료 명령에서 멈췄기 때문에 NPC의 첫 조건 대사만 보였다. 이번 도구는 각 type 8 레코드의 정확한 entry span 안에서 종료 명령으로 구분된 후속 세그먼트를 계속 해석한다.

테오 type 8 `785`는 64바이트 안에 5개 대사 세그먼트를 가진다.

| 세그먼트 | type 21 | 원문 |
|---:|---:|---|
| 0 | 2481 | `(こいつを\n　薫製肉にしたら……)` |
| 1 | 2484 | `知ってるよ。\nイースが地上に降りたんだろ?` |
| 2 | 2486 | `ピッカードの様子を\n見に行くと、\n妹が変な歌を歌ってたんだ。` |
| 3 | 2489 | `妹にこのあいだ生まれた\nピッカードの名前を\nつけさせたんだ。` |
| 4 | 2492 | `僕はテオ。\nこの村でピッカードを\n飼っているんだ。` |

각 명령은 opcode `0x8D`의 첫 인수로 object ID 73을 직접 가진다. 따라서 `테오 → type8 785 → type21 5개` 연결은 이름 descriptor, root 매핑, 개별 대사 명령의 세 근거가 일치한다.

## 화자별 요약

27개 묶음에는 테오 외에도 에스카, 포로, 오ーザム, 케이트, 사프란, 루돌, 보츠, 키스, 마리아 등 이름이 확인된 NPC가 포함된다.

화자 근거는 다음 세 등급으로 유지했다.

- `runtime_confirmed`: 기존 실제 대화 추적으로 object/type 8을 확인
- `strict_actor_setup`: 동일 object ID의 `0x80→0x84→0xAA→0xA6` 설정 묶음 확인
- `decoded_opcode`: 보수적 디스어셈블에서 opcode `0x84` 명령 경계 확인

원시 바이트 후보만 존재하는 매핑은 제외했다. 단, 엄격한 actor 설정 묶음 안에 포함된 경우에는 `strict_actor_setup`으로 승격했다.

대사 귀속 근거:

- `speaker_argument_match`: 92개
- `inherited_type8_path`: 0개

즉 현재 카탈로그의 모든 대사는 type 8 루트에만 의존하지 않고, 대사 명령 자체의 object ID도 화자와 일치한다.

## 번역 안전 정보

각 행에 다음 정보를 기록했다.

- 현재 type 21 레코드 크기와 declared length
- flags
- 줄바꿈 유무
- `#W숫자#`, `#w숫자#` 제어코드 목록
- root/실제 type 8과 도달 경로
- 세그먼트 및 명령 오프셋
- 화자·귀속 증거 등급

`record_size`는 현재 인코딩된 레코드 크기이며 여유 공간이 아니다. 원문보다 긴 한글 번역은 단순 제자리 덮어쓰기로 안전하지 않다. type 21 레코드 오프셋 표와 섹션 payload를 다시 구성한 뒤 `libre.ys2` 암호화를 재적용하는 빌드 단계가 필요하다.

번역 시 보존 대상:

- 줄바꿈
- `#W숫자#`, `#w숫자#`
- type 21 flags
- 텍스트 앞뒤의 비문자 레코드 필드

## 변경 파일

- `tools/scripts/ys12_ys2_speaker_dialogue_catalog.py`
  - 화자/root type 8 통합
  - 공유 type 8 세그먼트 해석
  - 중첩 type 8 호출 순회
  - 대사 명령 object ID 교차 검증
  - 번역 안전 정보 JSON/TSV 출력
- `tools/scripts/tests/test_ys12_ys2_speaker_dialogue_catalog.py`
  - 다중 종료 세그먼트와 TSV 줄바꿈 회귀 테스트

## 생성 산출물

- `.work/ys12-speaker-dialogue-catalog/ys2-speaker-dialogue-catalog.json`
  - SHA-256: `F312944550F49CEF08EE402DC421693ED2B37A59B3D12FA5A1EF53C0D503E47D`
- `.work/ys12-speaker-dialogue-catalog/ys2-speaker-dialogue-catalog.tsv`
  - SHA-256: `F0D217860D82D93CFABEE836EB9F599C737AF19ED4FD4134617E58E3AA43CE33`

## 검증

- Ys12 관련 단위 테스트 52개 통과
- 테오 type 8 785의 조건별 대사 5개 복원
- 92개 전부 대사 명령 인수와 화자 object ID 일치
- 고유 type 21 수와 대사 행 수가 모두 92로 일치
- 원본 `ys2.bin` SHA-256: `50B69DAF42E0B2035C85945A76ECE452DA66DCB2BC373D16CE6F367421114E9B`
- 원본 `libre.ys2` SHA-256: `7A5151345EA3278F0F859AB50C5655304E2C22E2A154F39EFB3B1BF6923E40F4`
- 작업 종료 시 PPSSPP 프로세스가 실행 중이지 않음을 확인

## 알려진 한계와 다음 단계

- 현재 92개는 안전한 화자 확정 부분집합이며 전체 게임 대사가 아니다.
- 원시 opcode 후보 310개와 이름이 없는 actor의 대사는 제외돼 있다.
- 일부 NPC는 게임 진행에 따라 다른 root type 8을 가질 수 있으며, 동일 이름 아래 여러 root가 별도 묶음으로 유지된다.
- 다음 단계는 이 92개를 대상으로 한국어 번역 작업용 원문/번역문 워크스페이스를 만들고, type 21 섹션을 길이 변화에 맞춰 재구성하는 빌더를 별도 계획으로 설계하는 것이다.

## 임시 파일 정리

- 새 ROM과 임시 ROM은 생성하지 않았다.
- `.work/ys12-speaker-dialogue-catalog`의 JSON/TSV는 번역 작업 입력이므로 보존한다.
