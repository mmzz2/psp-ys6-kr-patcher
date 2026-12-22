# `font_psp`·`font_dia` 통합 GUI 구현 결과

## 결과

기존 `font_psp` GUI를 두 폰트 리소스 통합 패처로 개편했다. 두 폰트의 파일 경로와 크기는 독립적으로 관리되며 각각 별도 미리보기를 제공한다. 최종 패치는 원본 RC1 ISO를 임시 파일로 한 번 복사한 뒤 두 extent만 교체하고, 검증 성공 후 사용자가 지정한 출력으로 원자적으로 옮긴다.

실기 확인 결과에 따라 기본값은 다음과 같이 확정했다.

- `font_psp`: `NanumSquareRoundB.ttf`, 14px, 14x14
- `font_dia`: `NanumSquareRoundB.ttf`, 10px, 11x11

## 변경 파일

- GUI: `tools/ys12_font_psp_patcher.py`
- 통합 ISO 패처: `tools/scripts/ys12_font_combined_iso_patch.py`
- GUI 입력 테스트: `tools/scripts/tests/test_ys12_font_psp_patcher.py`
- 통합 리소스 테스트: `tools/scripts/tests/test_ys12_font_combined_iso_patch.py`
- 계획 문서: `docs/ys12chronicle/plan/033-font-psp-font-dia-gui-integration.md`

## GUI 변경 내용

- 한글 패치 ROM(source) 및 출력 ROM(output) 필드
- 독립된 `font_psp` 폰트 경로와 크기 필드, 기본 14px
- 독립된 `font_dia` 폰트 경로와 크기 필드, 기본 10px
- 리소스별 약 10자 글리프 확인 버튼
- 셀 경계, bbox 및 기준선을 표시하는 미리보기
- 한 번의 최종 패치로 두 리소스 동시 적용
- 처리 중 UI 비활성화, 오류 로그와 완료 SHA-256 표시
- 깨져 있던 한국어 UI 문자열을 UTF-8 문자열로 정리

## 통합 패치 안전성

- 입력 ISO SHA-256과 두 원본 리소스 크기·해시를 사전 검사한다.
- 입력과 출력이 같은 경로이면 거부한다.
- 실제 GUI 패치는 출력 폴더의 임시 ISO에서 수행한다.
- 두 리소스 재검증 및 변경 범위 검사가 끝난 뒤 `os.replace`로 최종 출력한다.
- 실패 시 임시 ISO를 제거하고 기존 최종 출력은 보존한다.
- ISO 디렉터리 레코드의 논리 크기는 변경하지 않는다.

## 검증 결과

- Python 문법 검사: 통과
- `test_ys12*.py`: 83개 통과
- `font_psp` 미리보기: 14px, side 14, baseline y=11
- `font_dia` 미리보기: 10px, side 11, baseline y=8
- 기본 설정 전체 2,350자씩 빌드: 성공
- 통합 테스트 ISO SHA-256: `0D3A588B22CA88E02BC795A270A82523713C7EA2FE4D2BA90758558C340832BA`
- 재추출 `font_psp._sk`: `8BA2CB2AC97DF4BA72ADD523CC8126EBE72C02400BF321B5BB79B44904ECD3BC`
- 재추출 `font_dia._sk`: `D5B897FD81D58B12D434B62CB9168380991C0D88D99CF1DEE34BFFA62A074FB9`
- 두 재추출 파일 모두 생성본과 일치
- 허용된 두 폰트 extent 밖 변경: 없음
- PPSSPP 자동 실행: 하지 않음

## 실행 방법

저장소 루트에서 다음 명령으로 GUI를 실행한다.

```powershell
python tools/ys12_font_psp_patcher.py
```

source에는 해시가 확인된 `roms/Ys I & II Chronicles (Kor) v1.0 RC1.iso` 계열 파일을 선택하고 output에는 source와 다른 `.iso` 경로를 지정한다.

## 알려진 제한과 임시 파일

- 현재 지원 입력은 확인된 한글 패치 RC1 ISO 한 종류다.
- Ys II `monde.ys2` 엔트리 833의 `font_dia`는 변경하지 않는다.
- GUI 창 자체는 자동으로 띄우지 않았으며, 로직·미리보기·통합 ISO를 비대화식으로 검증했다.
- 검증용 임시 ISO `.work/ys12-font-gui/integration-test.iso`는 배포 결과물이 아니며 확인 후 삭제 가능한 정리 대상이다.
- 미리보기와 빌드 보고서는 `.work/ys12-font-gui` 아래에 남겨 두었다.
