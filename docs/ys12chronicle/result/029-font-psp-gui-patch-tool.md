# Ys I·II Chronicles `font_psp` GUI 패치 도구 결과

## 요약

- 한글판 RC1 ISO의 `font_psp`를 선택한 TTF/TTC/OTF와 크기로 교체하는 Python GUI를 구현했다.
- source, output, 폰트 경로, 폰트 크기 입력 필드와 `글리프 확인`, `최종 패치` 버튼을 제공한다.
- 미리보기는 GUI 안에서 표본 10자의 14×14 경계, 실제 bbox와 베이스라인을 표시한다.
- 최종 패치는 전체 KS X 1001 한글 2,350자를 검사한 뒤 SKI·marker `8` 왕복 검증과 안전한 ISO 교체를 수행한다.
- source ISO는 직접 수정하지 않으며 PPSSPP를 실행하지 않는다.

## 실행 방법

저장소 루트에서 다음 명령을 실행한다.

```powershell
python tools/ys12_font_psp_patcher.py
```

GUI에서 다음 순서로 사용한다.

1. `한글 패치 ROM (source)`에서 한글판 RC1 ISO를 선택한다.
2. 자동 제안된 `출력 ROM (output)`을 확인하거나 다른 경로를 선택한다.
3. 폰트 파일을 선택한다. 저장소에 존재하면 `fonts/NanumSquareRoundB.ttf`가 기본값이다.
4. 폰트 사이즈를 입력한다. 기본값은 14이고 허용 범위는 6~32이다.
5. `글리프 확인`으로 `가각간나다라한글테스` 미리보기를 확인한다.
6. `최종 패치`를 눌러 전체 2,350자 검사 및 출력 ISO 생성을 진행한다.

## GUI 구성

- 한글 패치 ROM(source) 경로와 `찾아보기`
- 출력 ROM(output) 경로와 `찾아보기`
- 폰트 파일 경로와 `찾아보기`
- 폰트 사이즈 숫자 입력, 기본 14
- `글리프 확인` 버튼
- `최종 패치` 버튼
- 미리보기 Canvas
- 처리 상태와 진행 표시

작업 스레드가 실행 중일 때 입력 필드와 버튼을 잠근다. 창 닫기를 요청하면 파일 작업을 강제 종료하지 않고 완료를 기다리도록 안내한다.

## 미리보기

- 표본: `가각간나다라한글테스`
- 빨강: 14×14 영역
- 파랑: 실제 비영점 픽셀 bbox
- 주황: 베이스라인
- nearest-neighbor 방식으로 확대해 픽셀 모양을 보존한다.
- 선택한 폰트의 family, style, 크기와 계산된 베이스라인을 함께 표시한다.

`NanumSquareRoundB.ttf` 14px 미리보기는 `NanumSquareRound Bold`, baseline y=11, 영역 밖 픽셀 0으로 확인했다.

## 최종 패치 안전 절차

1. source/output 동일 경로, 확장자, 폰트와 숫자 범위를 검사한다.
2. source ISO의 SHA-256을 확인한다.
3. ISO 내부 `PSP_GAME/USRDIR/data/etc/font_psp._sk`의 크기와 SHA-256을 확인한다.
4. 전체 한글 2,350자의 공통 베이스라인과 최대 1px 위치 보정을 계산한다.
5. 14×14를 넘거나 1px보다 큰 이동이 필요한 글자가 있으면 ISO 생성 전에 중단한다.
6. SKI 인코딩·디코딩 및 marker `8` 압축·전개를 왕복 검증한다.
7. output과 같은 폴더에 임시 ISO를 만들고 font extent 밖 변경이 없는지 검사한다.
8. 검증 성공 후에만 임시 ISO를 output 경로로 원자적으로 이동한다.

현재 지원 source는 다음 한글판 RC1 하나다.

- SHA-256: `8C83072328CBFDB2C72172D7E47642D6C14C4B4B39783213695243F576C02942`

## 028 회귀 검증

GUI 내부 빌드 함수에 다음 입력을 사용했다.

- source: `roms/Ys I & II Chronicles (Kor) v1.0 RC1.iso`
- 폰트: `fonts/NanumSquareRoundB.ttf`
- 크기: 14px

결과는 028 단계와 동일했다.

| 항목 | 값 |
|---|---|
| baseline | y=11 |
| 위치 보정 | `뼁` 1자, y+1 |
| 영역 밖 글리프 | 0 |
| `_sk` SHA-256 | `8BA2CB2AC97DF4BA72ADD523CC8126EBE72C02400BF321B5BB79B44904ECD3BC` |
| 출력 ISO SHA-256 | `738B7DC1FDEE85EC4C1BB64A4BFD2A32F57D1D4F5E498E7928088E056DDB089B` |

GUI 통합 검증에는 기존 028 테스트 ISO 경로를 사용했으며 추가 대용량 ISO는 만들지 않았다.

## 생성·변경 파일

- GUI: `tools/ys12_font_psp_patcher.py`
- 일반화된 빌더: `tools/scripts/ys12_font_psp_build.py`
- GUI 입력 테스트: `tools/scripts/tests/test_ys12_font_psp_patcher.py`
- 기존 빌더·marker 테스트: `tools/scripts/tests/test_ys12_font_psp_build.py`
- 미리보기: `.work/ys12-font-psp-gui/preview.png`
- GUI 작업 보고서: `.work/ys12-font-psp-gui/font-build-report.json`, `gui-build-report.json`
- 오류 발생 시 로그: `.work/ys12-font-psp-gui/error.log`

## 검증 결과

- Python 구문 컴파일 성공
- 입력 크기·경로 검증 테스트 통과
- 10자 미리보기 생성 및 육안 확인
- 전체 2,350자 빌드와 028 결과 해시 일치
- 임시 ISO 생성 후 원자적 output 이동 성공
- `python -m unittest discover -s tools/scripts/tests -p "test_ys12*.py"`: 79개 통과
- source RC1 SHA-256 유지
- PPSSPP 미실행

## 알려진 제한과 정리 대상

- GUI 창의 실제 OS별 위젯 배치는 Windows에서 사용자가 실행해 최종 확인해야 한다. 로직과 미리보기 이미지는 GUI를 자동 실행하지 않고 검증했다.
- 현재는 검증된 한글판 RC1만 지원한다.
- `font_psp`만 변경하며 `font_dia`는 바꾸지 않는다.
- TTC는 face 0만 사용한다.
- 폰트 크기를 키우면 전체 글리프 중 일부가 14×14를 넘어 패치가 거부될 수 있다.
- 전체 2,350자 베이스라인 검사와 ISO 복사 중에는 시간이 걸리지만 GUI는 작업 스레드를 사용하므로 응답 상태를 유지한다.
- `.work/ys12-font-psp-gui`는 미리보기·보고서·로그용 재생성 가능한 폴더로 삭제할 수 있다.
- 통합 검증에 사용한 028 테스트 ISO는 `patched/ys12chronicle-font-psp-nanumsquareroundb` 아래에 있으며 필요하면 삭제할 수 있다.
