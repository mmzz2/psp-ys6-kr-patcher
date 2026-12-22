# `NanumSquareRoundB.ttf` 11px `font_dia` 인게임 적용 계획

## 상태

- 계획 작성: 완료 (2026-08-29)
- 사용자 확인: 완료 (2026-08-29)
- 실제 작업: 완료 (2026-08-29)
- 결과 문서: `docs/ys12chronicle/result/032-nanumsquareroundb-font-dia-ingame-test.md` 작성 완료

## 목적

`fonts/NanumSquareRoundB.ttf`를 11px로 렌더링하여 기존 한글판 RC1의 `font_dia` 한글 글리프 2,350개를 교체한다. 기존 번역·문자 매핑과 `font_psp`는 유지하고 별도 테스트 ISO를 만들어 Ys I 대사 화면에서 11×11 글리프의 가독성, 자간, 베이스라인과 잘림을 확인한다.

031 표본 비교에서 `NanumSquareRoundB.ttf`는 10자 모두 11×11 안에 들어갔고 작은 크기에서 획과 내부 여백의 균형이 가장 안정적인 후보로 판정됐다.

## 입력과 산출물

### 읽기 전용 입력

- 기준 ISO: `roms/Ys I & II Chronicles (Kor) v1.0 RC1.iso`
- 기준 ISO SHA-256: `8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942`
- 폰트: `fonts/NanumSquareRoundB.ttf`
- 폰트 SHA-256: `61FD37816A1EE1A9336876742392D80BDAFD340E5124A088AEDA20446E2E15DE`
- RC1 `PSP_GAME/USRDIR/data/etc/font_dia._sk`
- 025·026·030 단계의 매핑, SKI 픽셀 형식과 실기 정렬 결과

### 예정 산출물

- 작업본: `.work/ys12-nanumsquareroundb-font-dia`
- 테스트 ISO: `patched/ys12chronicle-font-dia-nanumsquareroundb/Ys I & II Chronicles (Kor) RC1 - NanumSquareRoundB font_dia test.iso`
- 결과 문서: `docs/ys12chronicle/result/032-nanumsquareroundb-font-dia-ingame-test.md`

## 확정 적용 조건

- 폰트: `NanumSquareRoundB.ttf`, face 0, Bold
- FreeType 크기: 11px
- 비트맵: 11×11, 4bpp 알파
- 전진 폭: 기존 RC1과 같은 13
- 대상: KS X 1001 완성형 한글 2,350자
- 슬롯: 1,692~4,041
- 기본 베이스라인 후보: y=9
- 자동 축소: 사용하지 않음
- 글자별 위치 보정: 자형이 11×11 이내일 때만 최대 1px 허용하고 전부 보고
- 픽셀 순서: 첫 픽셀 하위 니블, 두 번째 픽셀 상위 니블
- SKI 헤더 형식값: `0x03`
- 모든 대상 상대 오프셋과 레코드 span: 4바이트 정렬

## 적용 리소스 범위

025 결과에서 한글판 RC1은 다음 `font_dia`를 변경했다.

- 느슨한 `PSP_GAME/USRDIR/data/etc/font_dia._sk`
- Ys II `monde.ys2` 엔트리 833 `font_dia`

이번 첫 실기 시험은 Ys I 대사 확인을 목적으로 느슨한 `data/etc/font_dia._sk`만 교체한다. Ys II `monde.ys2` 엔트리 833은 수정하지 않는다. Ys I에서 성공한 뒤 Ys II 적용은 별도 단계로 분리한다.

## 작업 절차

### 1. RC1 `font_dia` 구조 재확인

- ISO 내부 경로, LBA, 논리 크기, 할당 크기와 SHA-256을 기록한다.
- marker `8` 전개 크기와 실제 스트림 길이를 확인한다.
- 대상 2,350개 레코드의 advance, side, 형식값, 정렬과 알파 값을 전수 집계한다.
- `font_psp`에서 발견한 정렬 불변식이 `font_dia`에도 동일하게 적용되는지 확인한다.

### 2. 11px 전체 한글 렌더링

- KS X 1001 한글 2,350자를 11px로 렌더링한다.
- 전체 글자를 대상으로 공통 베이스라인을 선택한다.
- 글자별 bbox, 영역 밖 픽셀, 여백, 위치 보정과 알파 통계를 JSON/TSV로 기록한다.
- 자형 자체가 11×11을 넘거나 1px보다 큰 보정이 필요하면 ISO 생성 전에 중단한다.
- 경계 글자와 복잡한 받침을 감사 PNG로 출력한다.

### 3. `font_dia` SKI 생성

- 기존 `font_psp` 빌더를 안전하게 일반화하거나 `font_dia` 전용 빌더를 `tools/scripts`에 작성한다.
- 비대상 6,486개 슬롯은 보존한다.
- 대상 2,350개만 11×11, advance 13 레코드로 교체한다.
- 헤더 형식값 `0x03`, 니블 순서와 4바이트 레코드 정렬을 강제한다.
- 모든 상대 오프셋과 span을 전수 검사한다.
- 새 SKI를 다시 디코딩해 입력 4bpp 픽셀과 일치하는지 확인한다.

### 4. marker `8` 재압축

- 030에서 실기 호환이 확인된 marker `8` 인코더를 사용한다.
- 압축 후 다시 전개해 새 SKI와 바이트 단위로 일치하는지 확인한다.
- 결과가 기존 `font_dia._sk`의 고정 저장 할당을 넘지 않는지 확인한다.
- 남는 영역은 0으로 패딩한다.
- 할당을 넘으면 ISO를 재배치하지 않고 중단한다.

### 5. 별도 테스트 ISO 생성

- 기준 RC1을 직접 수정하지 않는다.
- `/patched/ys12chronicle-font-dia-nanumsquareroundb` 아래에 테스트 ISO 하나를 생성한다.
- output과 같은 폴더의 임시 파일에서 복사·패치·검증한 뒤 최종 경로로 이동한다.
- 느슨한 `data/etc/font_dia._sk` extent만 변경한다.
- `font_psp`, 대사, 문자표, 실행 파일과 `monde.ys2`는 변경하지 않는다.

### 6. 검증

- 출력 ISO에서 `font_dia._sk`를 다시 추출해 생성본과 일치하는지 확인한다.
- 전체 SKI 파싱, 대상 헤더 `0x03`, 상대 오프셋·span 4바이트 정렬과 픽셀 왕복을 재검사한다.
- ISO 변경 범위가 대상 extent 내부뿐인지 확인한다.
- 같은 입력으로 반복 빌드해 해시가 일치하는지 확인한다.
- 전체 `test_ys12*.py` 회귀 테스트를 실행한다.
- PPSSPP는 자동 실행하지 않는다.

### 7. 사용자 실기 확인

사용자가 테스트 ISO를 실제 PSP에서 실행해 다음을 확인한다.

- 게임 부팅과 Ys I 진입
- 일반 대사 글꼴이 새 `NanumSquareRoundB` 형태로 바뀌었는지
- 받침과 복잡한 글자의 식별 가능성
- 글자 간격, 줄 간격, 위아래 잘림과 베이스라인
- 대화창 한 줄 전체에서 너무 작거나 흐리게 보이는지

## 향후 GUI 요구사항

032에서는 GUI를 수정하지 않는다. 후속 GUI 통합 계획에서는 기존 `font_psp` 입력과 별개로 다음 필드를 추가한다.

- `font_psp 폰트 파일` 입력 필드
- `font_psp 폰트 크기` 입력 필드, 기본 14
- `font_dia 폰트 파일` 입력 필드
- `font_dia 폰트 크기` 입력 필드, 기본 11
- `font_psp 글리프 확인`과 `font_dia 글리프 확인`을 구분하거나 대상 선택을 명확히 표시

두 폰트 경로와 크기는 서로 독립적으로 저장·검증하며 한쪽 값을 바꿔도 다른 쪽이 자동으로 바뀌지 않게 한다.

## 생성·변경 예정 파일

- `font_dia` 생성·검증용 Python 스크립트: `tools/scripts` 아래
- 관련 단위 테스트: `tools/scripts/tests` 아래
- `.work/ys12-nanumsquareroundb-font-dia` 산출물
- `/patched/ys12chronicle-font-dia-nanumsquareroundb` 테스트 ISO 1개
- 본 계획 문서 상태 갱신
- 결과 문서 신규 작성

## 제외 범위

- Ys II `monde.ys2` 엔트리 833 수정
- `font_psp` 재생성 또는 변경
- GUI 도구 수정
- 대사·문자 매핑 변경
- 일본판 원본 ISO 적용
- PPSSPP 자동 실행·조작

## 완료 조건

- 2,350개 글리프가 11×11 안에 들어가거나 허용된 최대 1px 보정 목록이 기록된다.
- 대상 레코드가 advance 13, side 11, 형식값 `0x03`이다.
- 모든 대상 상대 오프셋과 span이 4바이트 정렬이다.
- SKI와 marker `8` 왕복이 일치한다.
- 별도 ISO에는 느슨한 `font_dia._sk` extent만 변경된다.
- 반복 빌드와 전체 회귀 테스트가 통과한다.
- 사용자가 실기에서 확인할 ISO 경로와 해시가 결과 문서에 기록된다.
- 원본 입력은 변경되지 않는다.

## 위험과 복구

- 11px에서 표본은 들어가도 전체 2,350자 중 복잡한 글자가 11×11을 넘을 수 있다. 잘라내지 않고 빌드를 중단한다.
- 030에서 확인한 형식값과 4바이트 정렬을 누락하면 실기에서 초기 종료될 수 있으므로 빌드 성공 조건으로 강제한다.
- 새 SKI 압축 결과가 기존 할당을 넘으면 ISO를 확장하지 않는다.
- 테스트 결과가 만족스럽지 않으면 `/patched/ys12chronicle-font-dia-nanumsquareroundb`의 출력 ISO만 삭제하면 된다.

## 사용자 확인 후 진행

### 2026-08-29 계획 변경: 10px 적용

- 11px 전수 렌더링 검사 결과 2,350자 중 133자가 높이 12px로 렌더링되어 11x11 영역을 1px 초과했다.
- 위치 보정만으로 해결할 수 없고 픽셀 절단 또는 축소가 필요하므로, 글리프 훼손을 피하기 위해 FreeType 크기를 10px로 변경한다.
- 10px 사전 전수 검사에서는 2,350자 모두 11x11 영역에 무손실로 수용되었다.
- 사용자가 2026-08-29에 10px 생성을 승인했다.
- 결과 문서와 빌드 보고서에 실제 크기 10px를 명시한다.
- 후속 GUI의 독립적인 `font_dia` 크기 입력 필드 기본값도 11에서 10으로 변경한다.

이 계획이 승인되면 전체 2,350자 안전 검사와 `font_dia` 생성부터 진행한다. 정적 검증이 모두 성공한 경우에만 별도 Ys I 실기 테스트 ISO를 만든다.
