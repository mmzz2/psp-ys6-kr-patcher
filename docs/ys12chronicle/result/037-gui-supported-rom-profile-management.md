# GUI 지원 ROM 프로필 관리 구현 결과

## 결과

고정된 단일 ISO SHA-256 검사 대신 사용자 관리 가능한 지원 ROM 프로필 시스템을 구현했다. 기존 한글 패치 RC1은 삭제할 수 없는 기본 프로필로 유지되며, 구조 검증을 통과한 다른 ISO는 GUI에서 분석·등록한 뒤 source로 사용할 수 있다.

## 변경 파일

- 프로필 모듈: `tools/scripts/ys12_supported_rom_profiles.py`
- 프로필 기반 통합 패처: `tools/scripts/ys12_font_combined_iso_patch.py`
- GUI: `tools/ys12_font_psp_patcher.py`
- 프로필 테스트: `tools/scripts/tests/test_ys12_supported_rom_profiles.py`
- 계획 문서: `docs/ys12chronicle/plan/037-gui-supported-rom-profile-management.md`
- 결과 문서: `docs/ys12chronicle/result/037-gui-supported-rom-profile-management.md`

## GUI 기능

- `ROM 정보/등록`: 현재 source ISO의 전체 해시와 두 폰트 리소스를 분석한다.
- 이미 등록된 ROM이면 프로필 이름과 해시 정보를 표시한다.
- 미등록 ROM이 구조 검증을 통과하면 실행 보장 경고 후 이름을 입력해 등록할 수 있다.
- `지원 ROM 목록`: 기본 및 사용자 프로필의 이름, ISO SHA-256, 크기와 종류를 표시한다.
- 사용자 프로필은 선택 후 삭제할 수 있다.
- 기본 RC1 프로필은 삭제할 수 없다.

## 프로필 내용과 저장

- 런타임 경로: `.work/ys12-font-gui/supported-roms.json`
- 전체 ISO SHA-256과 파일 크기
- `font_psp._sk` 내부 경로, 논리/할당 크기와 SHA-256
- `font_dia._sk` 내부 경로, 논리/할당 크기와 SHA-256
- 프로필 이름, 버전과 등록 시각
- 임시 JSON 작성 후 `os.replace`로 원자적 저장
- 손상·중복·필수 필드 누락 프로필은 무시
- 로드 오류는 `.work/ys12-font-gui/supported-roms-error.log`에 기록

JSON 파일이 없어도 코드에 포함된 기본 RC1 프로필은 항상 제공된다. 사용자가 JSON을 직접 편집할 수도 있지만 유효한 필드와 해시를 가진 프로필만 로드된다.

## ROM 구조 분석 조건

- 두 고정 내부 경로가 ISO9660에 존재
- marker 8 압축 해제 성공
- SKI 파싱 성공
- 한글 대상 슬롯 1,692~4,041 존재
- 대상 레코드의 side 1~32, advance 1~64
- 논리 크기를 수용하는 2,048바이트 정렬 할당 영역 존재

등록 후 실제 패치 시에는 전체 ISO 해시·크기와 두 내부 파일의 경로·크기·할당 크기·SHA-256을 다시 검사한다. 프로필 없이 검증을 우회하는 GUI 경로는 없다.

## 검증 결과

- 기본 RC1 분석: 성공
- 기본 RC1 SHA-256: `8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942`
- 기존 11px 통합 ISO 분석: 성공
- 기존 통합 ISO SHA-256: `B19AB8D482BA5A1114B54E28F92485AACE0DC7DD251C58845C8A2D1B8F0C00F6`
- 기존 통합 ISO를 사용자 프로필로 등록 후 재패치: 성공
- 재패치 ISO SHA-256: `B19AB8D482BA5A1114B54E28F92485AACE0DC7DD251C58845C8A2D1B8F0C00F6`
- 재패치 시 허용 extent 밖 변경: 없음
- 미등록 기존 통합 ISO 패치 거부: 확인
- 프로필 저장·복원·중복 처리·삭제: 통과
- 기본 프로필 삭제 거부: 통과
- 손상 JSON 기본 프로필 복구: 통과
- Python 문법 검사: 통과
- `test_ys12*.py`: 92개 통과
- GUI 및 PPSSPP 자동 실행: 하지 않음

## 사용 방법

1. GUI에서 source ISO를 선택한다.
2. `ROM 정보/등록`을 누른다.
3. 구조 검증 결과와 실행 보장 경고를 확인한다.
4. 미등록 ROM이면 프로필 이름을 입력해 등록한다.
5. 등록 후 기존 방식대로 폰트를 설정하고 `최종 패치`를 누른다.

## 알려진 제한과 정리 대상

- 두 폰트 내부 경로가 현재 Ys Chronicles RC1과 같은 ISO만 등록할 수 있다.
- 구조 검증 통과는 실제 PSP 실행을 보장하지 않는다. 등록한 ROM별 실기 확인이 필요하다.
- `.work/ys12-font-gui/supported-roms.json`을 삭제하면 사용자 프로필이 초기화되고 기본 RC1만 남는다.
- `.work/ys12-rom-profiles-validation/repatched.iso`와 해당 폴더의 프로필 JSON은 정적 검증용 임시 산출물이며 삭제 가능하다.
- 원본 ISO는 변경하지 않았다.
