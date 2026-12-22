# NanumSquareRoundB `font_dia` 10px 실기 테스트 ISO 생성 결과

## 결과

한글 패치 RC1 ISO의 Ys I용 `PSP_GAME/USRDIR/data/etc/font_dia._sk`에 `NanumSquareRoundB.ttf` 10px 한글 글리프 2,350자를 적용한 별도 테스트 ISO를 생성했다. 원본 ISO는 변경하지 않았다.

11px 사전 전수 검사에서는 133자가 높이 12px로 11x11 셀을 초과했다. 사용자 확인에 따라 10px로 변경했으며, 10px 결과는 잘라내기·축소·글자별 위치 보정 없이 전 글자가 셀 안에 들어갔다.

## 생성·변경 파일

- 빌더: `tools/scripts/ys12_font_dia_build.py`
- 안전 ISO 패처: `tools/scripts/ys12_font_dia_iso_patch.py`
- 단위 테스트: `tools/scripts/tests/test_ys12_font_dia_build.py`
- 작업 산출물: `.work/ys12-nanumsquareroundb-font-dia`
- 테스트 ISO: `patched/ys12chronicle-font-dia-nanumsquareroundb/Ys I & II Chronicles (Kor) RC1 - NanumSquareRoundB font_dia test.iso`

## 글리프 빌드 결과

- 폰트: `fonts/NanumSquareRoundB.ttf`
- 폰트 SHA-256: `61FD37816A1EE1A9336876742392D80BDAFD340E5124A088AEDA20446E2E15DE`
- FreeType 크기: 10px
- 셀/전진 폭: 11x11 / 13
- 공통 기준선: y=8
- 대상: KS X 1001 한글 2,350자, 슬롯 1,692~4,041
- 영역 밖 글리프: 0
- 위치 보정 글리프: 0
- SKI 크기: 1,082,986바이트
- marker 8 압축 스트림: 523,434바이트
- 고정 저장 크기: 656,752바이트
- SKI SHA-256: `8EE099EDE9C0A6DB86F54314A5A047A5622948D9F584AFCE4AEC1A9A13B9FF39`
- 저장 `_sk` SHA-256: `D5B897FD81D58B12D434B62CB9168380991C0D88D99CF1DEE34BFFA62A074FB9`

모든 대상 레코드는 side 11, advance 13, 형식값 `0x03`이며 상대 오프셋과 span이 4바이트 정렬이다. 4bpp 픽셀 및 marker 8 압축·해제 왕복도 일치했다.

## ISO 패치 및 검증

- 입력 ISO SHA-256: `8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942`
- 출력 ISO SHA-256: `E16696FD1D1A8FBF0A43E728F8FEB78D4E9E79655B93AE87250B69F26D61EF65`
- 출력 ISO 크기: 1,488,361,472바이트
- 내부 파일 LBA: 229,984
- 논리/할당 크기: 656,752 / 657,408바이트
- 재추출 `_sk` SHA-256: `D5B897FD81D58B12D434B62CB9168380991C0D88D99CF1DEE34BFFA62A074FB9`
- 변경 범위 밖 차이: 없음
- 반복 빌드 해시: 일치
- 재추출 후 2,350개 레코드 검사: 오류 0
- `test_ys12*.py`: 82개 통과
- PPSSPP 자동 실행: 하지 않음

## 실기 확인 항목

정적 검증은 완료됐지만 실제 PSP 화면 확인은 사용자 테스트가 필요하다.

- 게임 부팅 및 Ys I 진입
- 일반 대화창에서 `font_dia` 변경 적용 여부
- 받침과 복잡한 글자의 식별성
- 글자·줄 간격과 상하 잘림 여부

## 알려진 범위와 후속 작업

- 이번 ISO는 Ys I의 독립 `font_dia._sk`만 변경했다.
- Ys II의 `monde.ys2` 엔트리 833은 변경하지 않았다.
- GUI는 이번 단계에서 변경하지 않았다. 후속 GUI 작업에서는 기존 `font_psp` 입력과 별개인 `font_dia` 폰트 경로 및 크기 입력을 제공하고 기본 크기는 10으로 사용한다.
- 실기에서 문제가 있으면 이 테스트 ISO는 `/patched/ys12chronicle-font-dia-nanumsquareroundb` 폴더의 해당 파일만 제거하면 된다. 원본 ISO에는 영향이 없다.
