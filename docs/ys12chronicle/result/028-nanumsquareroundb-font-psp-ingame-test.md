# `NanumSquareRoundB.ttf` 14px `font_psp` 인게임 적용 결과

## 요약

- 기존 한글판 RC1의 번역·문자 매핑·`font_dia`는 유지하고 느슨한 `data/etc/font_psp._sk`만 교체한 테스트 ISO를 생성했다.
- KS X 1001 완성형 한글 2,350자를 `NanumSquareRoundB.ttf` 14px로 렌더링했다.
- 모든 글리프가 14×14 안에 들어가며 전진 폭은 16이다.
- 새 SKI와 marker `8` 압축 스트림의 왕복, 테스트 ISO 재추출 및 변경 범위를 검증했다.
- PPSSPP는 실행하지 않았다. 실제 화면 평가는 사용자가 테스트 ISO를 직접 실행해 진행한다.

## 적용 입력

| 항목 | SHA-256 |
|---|---|
| `roms/Ys I & II Chronicles (Kor) v1.0 RC1.iso` | `8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942` |
| `fonts/NanumSquareRoundB.ttf` | `61FD37816A1EE1A9336876742392D80BDAFD340E5124A088AEDA20446E2E15DE` |
| RC1 `data/etc/font_psp._sk` | `F077687B62CD700BA09A7EB10D14F5034C6512E485111C8EFF75EB5925DACCC9` |

## 글리프 생성 조건

| 항목 | 값 |
|---|---:|
| 문자 | KS X 1001 한글 2,350자 |
| 슬롯 | 1,692~4,041 |
| 글꼴 크기 | 14px |
| 비트맵 | 14×14, 4bpp 알파 |
| 전진 폭 | 16 |
| 기본 베이스라인 | y=11 |
| 경계 밖 글리프 | 0 |
| 위치 보정 글리프 | 1 (`뼁`, y +1) |

최초 표본 조건인 y=12에서는 복잡한 받침 120자가 아래 경계를 넘었다. 전체 2,350자를 검사해 y=11로 조정했으며, `뼁`만 상단 안티앨리어싱 픽셀이 경계를 넘어 1px 아래로 배치했다. 픽셀을 자르거나 글자를 축소하지 않았다.

## SKI 및 marker `8` 결과

| 항목 | 값 |
|---|---:|
| RC1 전개 SKI | 1,468,762바이트 |
| 새 전개 SKI | 1,534,046바이트 |
| 새 marker `8` 스트림 | 764,644바이트 |
| 고정 저장 크기 | 966,240바이트 |
| 후행 0 패딩 | 201,596바이트 |
| 새 SKI SHA-256 | `2CDB036D655420BA63C2EB00AAC39EEE593FEE4FB4A7BE65532F14DBDCF4DD97` |
| 패딩 포함 `_sk` SHA-256 | `8BA2CB2AC97DF4BA72ADD523CC8126EBE72C02400BF321B5BB79B44904ECD3BC` |

- 기존 비대상 슬롯은 보존했다.
- 대상 2,350개 레코드는 새로 직렬화하고 뒤쪽 SKI 오프셋을 갱신했다.
- 첫 픽셀 하위 니블, 두 번째 픽셀 상위 니블 순서를 사용했다.
- 각 글리프 헤더의 형식 바이트를 RC1과 같은 `0x03`으로 기록했다.
- 모든 글리프 상대 오프셋과 레코드 span을 4바이트 정렬했다. 초기 생성본은 이 정렬을 누락해 실기에서 검은 화면 후 전원이 꺼졌으며 030 단계에서 교정했다.
- marker `8` 인코더는 8,191바이트 윈도우의 deterministic greedy LZ 방식으로 작성했다.
- 압축 결과를 다시 전개했을 때 새 SKI와 바이트 단위로 일치했다.

## 테스트 ISO

- 경로: `patched/ys12chronicle-font-psp-nanumsquareroundb/Ys I & II Chronicles (Kor) RC1 - NanumSquareRoundB font_psp test.iso`
- 크기: 1,488,361,472바이트
- SHA-256: `738B7DC1FDEE85EC4C1BB64A4BFD2A32F57D1D4F5E498E7928088E056DDB089B`
- 교체 경로: `PSP_GAME/USRDIR/data/etc/font_psp._sk`
- extent LBA: 57,328

원본 ISO와 출력 ISO의 차이는 위 파일의 기존 할당 extent 내부에만 있다. ISO 크기, 파일 LBA와 논리 크기는 유지했다. RC1에서 Ys II `monde.ys2` 엔트리 43은 일본판 원본 상태라는 025 결과를 존중해 변경하지 않았다.

## 검증 결과

- 2,350자 렌더링: 누락 0, 영역 밖 픽셀 0
- SKI 인코딩 후 디코딩: 2,350자 픽셀·전진 폭 전부 일치
- SKI 전체: 8,836슬롯 파싱 성공
- marker `8` 압축·전개: 바이트 단위 일치
- 테스트 ISO 재추출 `_sk`: 생성본과 바이트 단위 일치
- 반복 빌드: SKI, `_sk`, JSON 및 PNG SHA-256 일치
- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`: 76개 통과
- 허용 범위 밖 ISO 변경: 0
- PPSSPP: 미실행

## 생성·변경 파일

- `tools/scripts/ys12_marker8.py`: marker `8` 인코더 추가
- `tools/scripts/ys12_font_psp_build.py`: 전체 한글 렌더링, SKI 생성·왕복 및 감사 이미지 생성
- `tools/scripts/ys12_font_psp_iso_patch.py`: RC1 전용 안전 ISO 교체 도구
- `tools/scripts/tests/test_ys12_font_psp_build.py`: BZ·marker `8`·한글 순서·레코드 테스트
- `.work/ys12-nanumsquareroundb-font-psp/font_psp.ski`
- `.work/ys12-nanumsquareroundb-font-psp/font_psp._sk`
- `.work/ys12-nanumsquareroundb-font-psp/font-psp-build-report.json`
- `.work/ys12-nanumsquareroundb-font-psp/font-psp-boundary-audit.png`
- `.work/ys12-nanumsquareroundb-font-psp/iso-build-report.json`
- 위 테스트 ISO 1개

## 인게임 확인 항목

테스트 ISO를 직접 실행해 다음을 확인한다.

1. Ys I과 Ys II 각각에서 한글 메뉴 또는 `font_psp` 사용 화면으로 진입한다.
2. 글자가 기존 폰트 대신 둥근 나눔스퀘어 형태로 표시되는지 확인한다.
3. `값`, `찮`, `뼁`처럼 복잡한 받침·된소리 글자의 위아래 잘림을 확인한다.
4. 문장 단위에서 획 뭉침, 자간, 베이스라인 흔들림과 흐림을 확인한다.
5. Ys II에서 글꼴이 바뀌지 않는 특정 화면이 있으면 그 화면과 문구를 기록한다. 이는 느슨한 파일이 아닌 별도 리소스를 사용하는 근거가 된다.

## 알려진 제한과 정리 대상

- 실제 PSP에서 게임 부팅과 글자 표시가 정상임을 사용자가 확인했다.
- 이번 단계는 `font_psp`만 바꿨으므로 `font_dia`를 쓰는 일반 대사는 기존 글꼴로 표시될 수 있다.
- Ys I·II의 화면별 폰트 선택이 다르면 일부 화면만 새 폰트가 보일 수 있다.
- 테스트가 끝나면 `/patched/ys12chronicle-font-psp-nanumsquareroundb` 폴더의 ISO를 삭제할 수 있다. 원본 RC1에는 영향이 없다.
- `.work/ys12-nanumsquareroundb-font-psp`는 재생성 가능한 작업 산출물로, 결과 확인 후 삭제할 수 있다.
