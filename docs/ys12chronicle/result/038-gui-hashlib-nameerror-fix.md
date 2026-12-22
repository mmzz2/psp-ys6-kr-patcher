# GUI 최종 패치 `hashlib` NameError 수정 결과

## 결과

최종 패치 버튼에서 발생한 `NameError: name 'hashlib' is not defined`를 수정했다. 내부 폰트 리소스 SHA-256 검증은 그대로 유지되며 기본 RC1 source의 최종 패치와 재추출 검증이 성공했다.

## 원인과 수정

- 원인: 037에서 `hashlib.sha256` 호출을 추가하면서 `tools/ys12_font_psp_patcher.py` 상단의 `import hashlib`를 누락했다.
- 수정: `hashlib`를 명시적으로 import했다.
- 회귀 방지: 내부 리소스 검증을 `verify_profile_resource` 함수로 분리하고 정상·불일치 해시 테스트를 추가했다.

## 변경 파일

- `tools/ys12_font_psp_patcher.py`
- `tools/scripts/tests/test_ys12_font_psp_patcher.py`
- `docs/ys12chronicle/plan/038-gui-hashlib-nameerror-fix.md`
- `docs/ys12chronicle/result/038-gui-hashlib-nameerror-fix.md`

## 검증 결과

- Python 문법 검사: 통과
- 내부 리소스 정상 해시 검증: 통과
- 내부 리소스 불일치 해시 거부: 통과
- `test_ys12*.py`: 93개 통과
- 기본 RC1 프로필 최종 패치: 성공
- 출력 ISO SHA-256: `B19AB8D482BA5A1114B54E28F92485AACE0DC7DD251C58845C8A2D1B8F0C00F6`
- 재추출 `font_psp._sk`: `8BA2CB2AC97DF4BA72ADD523CC8126EBE72C02400BF321B5BB79B44904ECD3BC`
- 재추출 `font_dia._sk`: `E8D4F1D3CACD55BC6083C33C87992F4851D9164A3A388E7244928DFC29608DF4`
- 두 리소스 모두 생성된 기본 14px/11px 결과와 일치
- PPSSPP 및 GUI 자동 실행: 하지 않음

## 정리 대상

- `.work/ys12-hashlib-fix-validation/integration-test.iso`는 회귀 검증용 임시 ROM이며 삭제 가능하다.
- 원본 ISO와 사용자의 기존 출력 파일은 변경하지 않았다.
