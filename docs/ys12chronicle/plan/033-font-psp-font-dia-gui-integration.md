# `font_psp`·`font_dia` 통합 GUI 계획

## 상태

- 계획 작성: 완료 (2026-08-29)
- 사용자 확인: 완료 (2026-08-29)
- 실제 작업: 완료 (2026-08-29)
- 결과 문서: `docs/ys12chronicle/result/033-font-psp-font-dia-gui-integration.md` 작성 완료

## 목적

실기에서 확인한 두 폰트 리소스를 하나의 GUI에서 서로 독립적으로 설정하고, 한 번의 최종 패치로 한글 패치 RC1 ISO에 함께 적용한다.

- `font_psp`: 주요 대화·본문용, 기본 `NanumSquareRoundB.ttf` 14px
- `font_dia`: 인물 노트 설명문용, 기본 `NanumSquareRoundB.ttf` 10px

## GUI 구성

- 한글 패치 ROM(source) 입력 필드와 찾아보기 버튼
- 출력 ROM(output) 입력 필드와 찾아보기 버튼
- `font_psp` 폰트 경로 입력 필드와 찾아보기 버튼
- `font_psp` 크기 입력 필드, 기본값 14
- `font_psp` 글리프 확인 버튼, 약 10자 표본
- `font_dia` 폰트 경로 입력 필드와 찾아보기 버튼
- `font_dia` 크기 입력 필드, 기본값 10
- `font_dia` 글리프 확인 버튼, 약 10자 표본
- 최종 패치 버튼과 처리 상태 표시

두 폰트의 경로와 크기는 별도 변수로 관리하며 한쪽 값을 변경해도 다른 쪽이 바뀌지 않게 한다. 미리보기에는 각각 실제 셀 크기, bbox와 기준선을 표시한다.

## 구현 범위

1. 기존 `tools/ys12_font_psp_patcher.py`를 통합 GUI 구조로 개편한다.
2. 현재 파일에서 확인되는 깨진 한국어 UI 문자열과 문법 이상을 정상 UTF-8 문자열로 정리한다.
3. `font_psp`와 `font_dia` 빌더를 각각 호출해 별도 작업 산출물을 만든다.
4. 원본 RC1 ISO를 임시 출력으로 한 번만 복사한 뒤 두 리소스 extent를 교체하는 통합 패치 경로를 구현한다.
5. 두 내부 파일의 원본 SHA-256, 논리 크기와 할당 범위를 패치 전에 검증한다.
6. 패치 후 두 파일을 다시 읽어 생성본과 일치하는지 확인하고, 변경 바이트가 두 허용 extent 밖에 없는지 검사한다.
7. 모든 검증이 성공한 경우에만 임시 ISO를 사용자가 지정한 출력 경로로 원자적으로 교체한다.
8. GUI를 열지 않고 검증 가능한 빌드·패치 단위 테스트를 추가한다.

## 안전 조건

- 입력과 출력 경로가 같으면 거부한다.
- 지원 대상은 SHA-256이 확인된 `Ys I & II Chronicles (Kor) v1.0 RC1.iso`로 제한한다.
- 원본 ISO는 읽기 전용 입력으로 취급한다.
- 출력은 사용자가 지정하며 실제 패치 ROM은 `/patched` 사용을 안내한다.
- 기존 출력 덮어쓰기는 GUI에서 명시적으로 확인받는다.
- 빌드 또는 검증 실패 시 임시 ISO를 제거하고 기존 출력은 보존한다.
- PPSSPP를 자동 실행하지 않는다.
- Ys II `monde.ys2` 내부의 별도 `font_dia`는 이번 단계에서 변경하지 않는다.

## 검증

- 두 폰트 경로·크기 상태가 독립적인지 단위 테스트한다.
- 기본 설정으로 `font_psp` 2,350자와 `font_dia` 2,350자를 전수 빌드한다.
- `font_psp`: 14x14, advance 16, 형식값 `0x03`, 4바이트 레코드 정렬을 확인한다.
- `font_dia`: 11x11, advance 13, 형식값 `0x03`, 4바이트 레코드 정렬을 확인한다.
- marker 8 압축 왕복과 고정 저장 크기를 확인한다.
- 통합 패치 ISO에서 두 `_sk`를 재추출하여 생성본 해시와 비교한다.
- 변경 범위가 두 폰트 extent 내부인지 검사한다.
- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`를 실행한다.
- `python -m py_compile`로 GUI와 관련 스크립트의 문법을 검사한다.

## 생성·변경 예정 파일

- `tools/ys12_font_psp_patcher.py`
- 필요 시 `tools/scripts/ys12_font_combined_iso_patch.py`
- `tools/scripts/tests` 아래 관련 테스트
- `.work/ys12-font-gui` 아래 미리보기·빌드·검증 보고서
- 본 계획 문서 상태 갱신
- `docs/ys12chronicle/result/033-font-psp-font-dia-gui-integration.md`

## 제외 범위

- Ys II `monde.ys2` 엔트리 833 교체
- 대사·문자 매핑 변경
- 일본어 원본 ISO 지원
- GUI에서 PPSSPP 또는 다른 에뮬레이터 실행
- 이번 개발 단계에서 별도 배포용 ISO 생성

## 완료 조건

- GUI에서 두 폰트 설정과 미리보기가 독립적으로 동작한다.
- 기본값이 `font_psp` 14px, `font_dia` 10px로 표시된다.
- 최종 패치 한 번으로 두 리소스가 안전하게 적용된다.
- 실패 시 불완전한 출력 ISO가 최종 경로에 남지 않는다.
- 자동 검증과 테스트가 모두 통과한다.
- 결과 문서에 변경 파일, 검증 결과와 알려진 제한을 기록한다.

## 사용자 확인 후 진행

사용자 확인을 받은 뒤 구현을 시작한다.
