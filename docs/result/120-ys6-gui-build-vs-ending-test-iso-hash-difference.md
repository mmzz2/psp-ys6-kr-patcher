# 120. 정식 GUI 빌드 ISO와 엔딩 실기 시험 ISO 해시 차이 분석 결과

상태: 완료

## 비교 대상

- `output/check1/Ys VI - Korean Patched.iso`
  - SHA-256: `0B5E5FAA7AEBFAF5330AFB6F58ECCF0162221816D797DC9931EAAB3582A3F6E0`
- `output/check1/Ys VI Korean - PSP mux with original private stream test.iso`
  - SHA-256: `D41E15AD301641C836EA0F1200BD65D74D839D31AB1025880610A864699692A9`

두 ISO의 크기는 모두 866,254,848바이트다.

## 분석 결과

- ISO9660 내부 엔트리 수는 양쪽 모두 9,850개로 같다.
- 내부 파일 9,290개는 내용이 완전히 동일하다.
- 엔딩 PMF 2개도 양쪽 ISO에서 동일하므로 엔딩 영상 정식 반영 누락은 없다.
- 차이가 있는 내부 파일은 아래 2개뿐이다.

| 내부 경로 | 정식 GUI 빌드 | 엔딩 시험본 |
|---|---|---|
| `PSP_GAME/USRDIR/data/arc/s_4010.bin` | `4F0CC7444E805D22CCAB9571DE604D3551B05B3C44B844AECD1495B915C6E58F` | `0BD591AF317FE92B516F45E5007590E6065D7C815B1C454F5C6E8525DF6A5E1F` |
| `PSP_GAME/USRDIR/data/map/s_40/s_4010/talkroido.xso.z` | `BF1BF41434CDF373EF37C9A441344616808C385F5D17E4E43DA8E2E033AA16D0` | `07841711FBD811E5C45DC0EF527877CEF09786421420EA795A29EA96EEB15A95` |

- 정식 GUI 빌드의 standalone `talkroido.xso.z` 해시는 현재 통합 빌드가 생성한 결과와 일치한다.
- 사용자가 이 차이는 중복 대사를 맞추기 위해 수행한 의도된 대사 수정임을 확인했다.

## 결론

- 두 ISO의 전체 SHA-256이 다른 것은 정상이다.
- 원인은 엔딩 영상이 아니라 `s_4010/talkroido` 중복 대사 정합화 변경이다.
- 현재 정식 GUI 빌드 ISO가 최신 대사와 실기 검증된 엔딩 영상을 함께 포함한 버전이다.

## 생성 파일

- `tools/scripts/ys6_iso_internal_compare.py`
- `tools/patchdata/work/current/120-iso-hash-difference/internal-file-comparison.json`
- `docs/plan/120-ys6-gui-build-vs-ending-test-iso-hash-difference.md`
- `docs/result/120-ys6-gui-build-vs-ending-test-iso-hash-difference.md`

## 변경 사항

- 두 비교 ISO와 정식 패치 자산은 수정하지 않았다.
- 비교용 스크립트와 보고서만 추가했다.
