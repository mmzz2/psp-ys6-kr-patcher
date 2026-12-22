# Ys II PPSSPP 이벤트·대사 런타임 추적 결과

## 결론

PPSSPP 실제 실행에서 `type 5 → type 8 → type 21` 관계 한 건을 동시에 수집했다.

| 구분 | 값 |
|---|---:|
| type 5 시나리오 인덱스 | 3 |
| type 8 이벤트 인덱스 | 433 |
| type 21 텍스트 인덱스 | 1010 |
| opcode 인수 | 16 |
| 대사 종류 | 조건부 대사 opcode `0x8D` |
| 원문 | `君、名前は何ていうんだい?` |

정적 분석에서 확인할 수 없었던 맵 실행 문맥과 실제 대사 이벤트의 런타임 결합이 처음으로 확보됐다. 이 관계는 정적 `libre.ys2` 텍스트 레코드 1010과 정확히 일치한다.

## 실행 환경

- PPSSPP: 1.20.4
- 실행 파일: `D:/game/psp/emul/ppsspp_win/PPSSPPWindows64.exe`
- 게임 ID: `ULJM05474`
- 게임 버전: 1.01
- 제목: `Ys I & II Chronicles`
- 디버거: `127.0.0.1:35866`
- ISO SHA-256: `ED9291D885F4633F5E0730B8D011C4DEABD0E960CFED880749B7F32CF7D8AFAD`

PPSSPP는 작업 시작 당시 실행 중이지 않았으며 이번 단계에서 원본 ISO로 시작했다. 원격 디버거의 localhost 옵션은 이미 활성화돼 있어 설정값을 임시 변경하지 않았다.

## 주소 재배치 검증

`ys2.bin`의 런타임 로드 베이스는 `0x08804000`으로 확인됐다. 정적 함수 주소에 이 값을 더한 PSP 메모리에서 실제 명령열을 읽어 교차 검증했다.

| 함수 | 정적 주소 | 런타임 주소 |
|---|---:|---:|
| 영속 컨텍스트 생성 | `0xA628C` | `0x088AA28C` |
| 저장 컨텍스트 복원 | `0xA6380` | `0x088AA380` |
| 직접 대사 opcode `0x8C` | `0xA6C50` | `0x088AAC50` |
| 조건부 대사 opcode `0x8D` | `0xA72EC` | `0x088AB2EC` |

초기 추적은 직접 대사 핸들러 `0xA6C50`만 감시해 화면에 나온 조건부 대사를 잡지 못했다. 정적 dispatch를 다시 확인해 opcode `0x8D` 핸들러 `0xA72EC`을 추가한 뒤 다음 대사에서 정상 hit를 얻었다.

## 런타임 캡처

유효 hit 시점:

- 시간: 2026-08-25 11:47:07 KST
- 런타임 PC: `0x088AB2EC`
- 정적 PC: `0xA72EC`
- 현재 type 5 전역 `0x08A794FC`의 값: 3
- 현재 컨텍스트 포인터: `0x09F433A8`
- 컨텍스트 `+0x00`: type 8 인덱스 433
- 스크립트 포인터: `0x08CC82D3`
- 스크립트 커서: 174
- 커서 위치 피연산자: `10 00 F2 03`
  - argument: `0x0010` = 16
  - type 21 index: `0x03F2` = 1010

위 전역 주소의 정확한 계산값은 산출물 JSON에 10진수와 load base 기준으로 보존했다. 관계 판정에는 메모리 응답의 little-endian u32와 컨텍스트 필드를 직접 사용했다.

## 정적 카탈로그 교차 검증

`libre-text-records.json`의 type 21 레코드 1010:

```text
君、名前は何ていうんだい?
```

런타임 bytecode 피연산자가 가리킨 인덱스와 정적 텍스트가 일치한다. type 8 레코드 433은 정적 순차 디스어셈블에서는 시작 직후 종료 명령 때문에 런타임 커서 174까지 도달하지 못했는데, 이번 캡처로 동일 레코드가 저장된 실행 상태와 동적 커서에 따라 뒤쪽 공유 스트림을 실행할 수 있다는 사실도 확인됐다.

## 추적기 동작과 보정

첫 추적기는 다음 세 지점에 중단점을 설치했다.

- `0xA628C`
- `0xA6380`
- `0xA6C50`

조건부 대사가 지나가도 hit가 없어서 dispatch table을 재확인했고 `0xA72EC`을 추가했다. 두 번째 추적에서 첫 조건부 대사를 포착했다.

원시 JSONL에는 유효 hit와 정상 종료 레코드 뒤에 디버거가 이미 큐에 넣었던 중복 stepping 이벤트 및 `CPU not stepping` 정리 응답이 남아 있다. 유효 hit 자체는 완전하며 후처리기는 `dialogue_operands`까지 수집된 완전한 대사 hit만 선택한다. 이후 추적기에는 종료 상태에서 추가 메시지를 무시하도록 보정했다.

## 생성·변경 파일

- `tools/scripts/nodejs/ys12_ppsspp_event_trace.js`
  - 4개 실행 중단점 설치
  - 레지스터, type 5 전역, 현재 컨텍스트, bytecode 피연산자 수집
  - 완료 시 중단점 제거 및 CPU 재개
- `tools/scripts/nodejs/ys12_ppsspp_breakpoint_cleanup.js`
- `tools/scripts/ys12_ys2_runtime_trace_report.py`
- `tools/scripts/tests/test_ys12_ys2_runtime_trace_report.py`
- `.work/ys12-ppsspp-runtime-trace/ys2-event-trace.jsonl`
- `.work/ys12-ppsspp-runtime-trace/ys2-event-dialogue-runtime.json`
- `.work/ys12-ppsspp-runtime-trace/manifest.json`
- `.work/ys12-ppsspp-runtime-trace/backup/ppsspp.ini.before`

## 산출물 무결성

| 파일 | 크기 | SHA-256 |
|---|---:|---|
| `ys2-event-trace.jsonl` | 3,242 | `2557DAA59CA2CD66F222FCF6FC902D24E9AC4B549F3B4778D47B3217878B8DB0` |
| `ys2-event-dialogue-runtime.json` | 509 | `555F32F53F16E2DD6492128510C0A30617E58BC3F0EC01BADE8BC31DFD758B47` |

## 검증

- Ys II 관련 Python 테스트 40개 통과
- Node.js 추적기와 중단점 정리 스크립트 구문 검사 통과
- PPSSPP 게임 상태 `ULJM05474 / 1.01` 확인
- 정적/런타임 함수 바이트 교차 검증 통과
- 완전한 조건부 대사 hit 1개 수집
- type 21 인덱스 1010이 정적 원문과 일치
- 추적 종료 후 CPU 중단점 목록 0개 확인
- PPSSPP 정상 종료 확인

## 설정·세이브 정리

PPSSPP 설정 파일은 실행 자체로 최근 경로·실행 횟수가 바뀔 수 있으므로 작업 전 사본을 만들고 종료 후 복원했다.

- 작업 전 SHA-256: `9E1BA367ED3EB8354ED99D161926722D1BF3B07AC8062793C21406FC8E52534C`
- 복원 후 SHA-256: `9E1BA367ED3EB8354ED99D161926722D1BF3B07AC8062793C21406FC8E52534C`

기존 Ys II 세이브는 없었고 기존 `ULJM05009` 세이브·세이브스테이트를 덮어쓰지 않았다. PPSSPP가 새 게임 실행 중 `ULJM05474autosave`를 자동 생성했으므로 삭제하지 않고 다음 위치로 이동해 복구 가능하게 보관했다.

- `.work/ys12-ppsspp-runtime-trace/new-autosave`
- 포함 파일: `ICON0.PNG`, `PARAM.SFO`, `SAVEDATA.DAT`

외부 PPSSPP SAVEDATA 경로는 작업 전처럼 Ys II 세이브가 없는 상태로 복원됐다.

## 알려진 문제와 다음 단계

- 현재 확보한 type 5 인덱스 3을 게임상의 정확한 맵 이름이나 NPC 객체 ID로 변환하는 메모리 필드는 아직 확인하지 않았다.
- 컨텍스트 433은 동적 커서 174에서 대사를 실행했으므로 정적 선형 디스어셈블만으로는 이 경로를 재현하지 못한다.
- 화면에 나온 문장과 정적 원문의 사용자 육안 일치 여부는 별도 확인값으로 남길 수 있지만, 런타임 피연산자와 정적 텍스트 관계 자체는 코드와 메모리로 확정됐다.
- 다음 단계에서는 같은 추적기에 현재 맵 구조 또는 대사 직전 상호작용 객체 포인터를 추가해 type 5 인덱스 3과 NPC를 연결하는 것이 적절하다.
- 여러 대사를 수집하려면 첫 hit에서 종료하지 않고 중복 제거 후 자동 재개하는 배치 추적 모드를 추가할 수 있다.

## 임시 파일 정리

원본 또는 수정 ROM은 만들지 않았다. 원시 로그, 보고서, 설정 백업과 신규 자동 세이브는 후속 재현과 복구를 위해 `.work/ys12-ppsspp-runtime-trace`에 유지한다. 삭제 대상 테스트 ROM은 없다.
