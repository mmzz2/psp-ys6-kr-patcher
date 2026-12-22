# GUI 찾아보기 시작 경로 및 설정 저장 결과

## 결과

통합 폰트 패처의 모든 찾아보기 창이 해당 입력 필드의 현재 디렉터리에서 시작하도록 변경했다. 여섯 입력값은 JSON으로 자동 저장되며 다음 실행 시 복원된다.

## 변경 파일

- `tools/ys12_font_psp_patcher.py`
- `tools/scripts/tests/test_ys12_font_psp_patcher.py`
- `docs/ys12chronicle/plan/035-gui-browse-directory-and-settings-persistence.md`
- `docs/ys12chronicle/result/035-gui-browse-directory-and-settings-persistence.md`

## 찾아보기 동작

- source 찾아보기: source 필드의 파일 또는 부모 디렉터리에서 시작하고, 사용할 수 없으면 output 경로를 사용한다.
- output 찾아보기: output 필드의 부모 디렉터리에서 시작하고 현재 파일명을 기본 파일명으로 표시한다. 사용할 수 없으면 source 경로를 사용한다.
- `font_psp` 찾아보기: 현재 `font_psp` 경로에서 시작하고 사용할 수 없으면 `font_dia` 경로를 사용한다.
- `font_dia` 찾아보기: 현재 `font_dia` 경로에서 시작하고 사용할 수 없으면 `font_psp` 경로를 사용한다.
- 모든 후보가 유효하지 않으면 저장소 루트에서 시작한다.

## 설정 저장

- 경로: `.work/ys12-font-gui/settings.json`
- 저장 필드: `source`, `output`, `psp_font`, `psp_size`, `dia_font`, `dia_size`
- 저장 시점: 파일 선택 완료, 입력 필드 포커스 이탈, 최종 패치 시작, 정상 창 종료
- 저장 방법: 같은 디렉터리에 임시 JSON을 작성한 뒤 `os.replace`로 원자적으로 교체
- 저장 오류: `.work/ys12-font-gui/settings-error.log`에 기록하며 패치 실행은 중단하지 않음

## 설정 복원 및 복구

- 프로그램 시작 시 알려진 여섯 필드만 불러온다.
- 알 수 없는 JSON 키는 무시한다.
- 크기 값이 6~32 범위의 정수가 아니면 해당 기본값으로 복구한다.
- 파일이 없거나 JSON이 손상된 경우 기본 설정을 사용한다.
- 기본 폰트: `fonts/NanumSquareRoundB.ttf`
- 기본 크기: `font_psp` 14px, `font_dia` 11px

## 검증 결과

- 기존 파일 경로의 부모 선택: 통과
- 아직 없는 출력 파일의 기존 부모 선택: 통과
- 관련 필드 대체 경로 선택: 통과
- 설정 JSON 저장·복원: 통과
- 알 수 없는 키 무시: 통과
- 손상 JSON 기본값 복구: 통과
- Python 문법 검사: 통과
- `test_ys12*.py`: 87개 통과
- GUI 및 PPSSPP 자동 실행: 하지 않음

## 알려진 제한

- 설정은 단일 세트만 저장한다. 여러 프리셋은 지원하지 않는다.
- `.work/ys12-font-gui` 폴더를 삭제하면 저장된 설정도 초기화된다.
- 저장된 ROM이나 폰트 파일이 이후 이동·삭제되면 경로 문자열은 복원되지만 패치 시 파일 검증에서 오류가 표시된다.
