# GUI 최종 패치 `hashlib` NameError 수정 계획

## 상태

- 계획 작성: 완료 (2026-08-29)
- 사용자 확인: 완료 (2026-08-29)
- 실제 작업: 완료 (2026-08-29)
- 결과 문서: `docs/ys12chronicle/result/038-gui-hashlib-nameerror-fix.md` 작성 완료

## 원인

037에서 최종 패치 전에 `font_psp`와 `font_dia`의 SHA-256을 프로필과 다시 비교하는 코드를 추가했으나 `tools/ys12_font_psp_patcher.py`에 `hashlib` import를 추가하지 않았다. 해당 코드가 실행될 때 `NameError: name 'hashlib' is not defined`가 발생한다.

## 수정 범위

- `tools/ys12_font_psp_patcher.py`에 표준 라이브러리 `hashlib` import 추가
- 내부 폰트 해시 검증 함수를 직접 호출하는 회귀 테스트 추가
- 기본 RC1 프로필을 사용하는 최종 패치 경로 비대화식 재검증
- Python 문법 검사와 전체 `test_ys12*.py` 실행
- PPSSPP와 GUI는 자동 실행하지 않음

## 완료 조건

- 최종 패치에서 `hashlib` NameError가 발생하지 않는다.
- 두 내부 폰트 SHA-256 검증은 그대로 유지된다.
- 기본 RC1 source로 통합 ISO 생성 및 재추출 검증이 성공한다.
- 전체 테스트가 통과한다.
- 결과 문서를 작성한다.

## 사용자 확인 후 진행

사용자 확인 후 수정한다.
