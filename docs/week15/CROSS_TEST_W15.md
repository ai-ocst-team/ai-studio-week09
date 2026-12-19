# 사진 평가 AI · 교차 테스트 이슈와 조치 내역

아트서강 · 2026-12-19 조회 · [GitHub Issues](https://github.com/ai-ocst-team/ai-studio-week09/issues) · [검토 커밋 a15907c](https://github.com/ai-ocst-team/ai-studio-week09/commit/a15907ce425884c9cfcd3edbda6ec233c7145ea5)

제목에 ‘교차테스트’가 표시된 #40~#58을 집계했다. 기존 집계 모듈 이슈 #13은 제외했다. 심각도는 제보 원문을 따랐다. 각 제목의 재현 절차·환경과 실제 동작은 이슈 링크에 있다. 표의 PR은 관련 변경의 근거이며, 마지막 열에 이번 직접 확인 결과를 추가했다. GitHub 상태는 a15907c 검토 시점이며 최종 제출 전에 재조회한다. 별도 기록이 없는 항목은 재검증 미실행이다.

| GitHub 상태 | Critical | Major | Minor | Suggestion | 합계 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Open | 0 | 0 | 2 | 3 | 5 |
| Closed | 0 | 3 | 8 | 3 | 14 |
| 전체 | 0 | 3 | 10 | 6 | 19 |

## 1. 열려 있는 5건

| 이슈 | 심각도 | 제보 요지 | 관련 PR 및 조치 | 재확인 방법 | 결과·확인자·일자 |
| --- | --- | --- | --- | --- | --- |
| [#47](https://github.com/ai-ocst-team/ai-studio-week09/issues/47) | Minor | 평가 간 점수 차이와 세부 점수 위치 혼선 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 관련 안내 추가. 점수 비교 문제는 판정 대기 | 같은 결과의 탭 이동과 새 평가를 구별해 비교 | 미기록 / ____ |
| [#48](https://github.com/ai-ocst-team/ai-studio-week09/issues/48) | Minor | 탭 1 촬영일이 탭 2에 미반영 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 날짜 미상 안내 추가. 실제 추출·전달 확인 필요 | EXIF 유무가 다른 2장으로 CSV와 탭 2 비교 | 미기록 / ____ |
| [#49](https://github.com/ai-ocst-team/ai-studio-week09/issues/49) | Suggestion | 5장 후에도 추가 버튼 활성 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 개수 표시와 초과 평가 차단. 5장째 추가 버튼 비활성화 여부는 별도 확인 | 5장 선택 후 1장 더 추가해 버튼과 평가 동작 기록 | 부분 개선: 6장 선택 가능, 경고·평가 차단 확인. [캡처](evidence/input_six_photos.webp) / 신비·12-19 (로컬 MOCK) |
| [#50](https://github.com/ai-ocst-team/ai-studio-week09/issues/50) | Suggestion | 1등 선정 근거 문장 부족 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 수치 기반 요약과 평가 이유 필드 추가. 실제 문장 표시 확인 필요 | 대표샷 카드에서 점수 외 설명 확인 | 미기록 / ____ |
| [#53](https://github.com/ai-ocst-team/ai-studio-week09/issues/53) | Suggestion | Q&A가 선정 이유를 태그만으로 설명 | [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 세부 점수와 평가 이유를 요약에 추가. 답변 품질 확인 필요 | 음식·리뷰 기준으로 1등과 2등의 차이 질문 | 미기록 / ____ |

## 2. 종료된 14건

| 이슈 | 심각도 | 제보 요지 | 관련 PR 및 조치 | 재확인 방법 | 결과·확인자·일자 |
| --- | --- | --- | --- | --- | --- |
| [#40](https://github.com/ai-ocst-team/ai-studio-week09/issues/40) | Major | C컷이 추천과 정리 후보에 중복 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 화면 추천에서 C컷 제외, 전부 C컷이면 안내 | 전부 C컷인 2장으로 표·전송 요약 비교 | 미기록 / ____ |
| [#46](https://github.com/ai-ocst-team/ai-studio-week09/issues/46) | Major | 챗봇 사용법과 재업로드 안내 혼선 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#60](https://github.com/ai-ocst-team/ai-studio-week09/pull/60) 요약 기반 안내와 예시 질문, 재첨부 요청 금지. 댓글에 LIVE 확인 기록 | 사진 평가 후 예시 질문으로 대화 | 미기록 / ____ |
| [#57](https://github.com/ai-ocst-team/ai-studio-week09/issues/57) | Major | A컷 선정 이유를 답하지 못함 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 탭 1 평가 결과를 대화에 연결하고 세부 평가 근거 전달 | 새 세션에서 탭 1 평가 후 탭 3에 A컷 이유 질문 | 미기록 / ____ |
| [#41](https://github.com/ai-ocst-team/ai-studio-week09/issues/41) | Minor | 종합 점수 산정 설명 부족 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 상대 평가 안내, 평가 이유 필드 추가 | 종합 점수 설명과 세부 점수 표시 확인 | 미기록 / ____ |
| [#42](https://github.com/ai-ocst-team/ai-studio-week09/issues/42) | Minor | 사진과 점수 겹침 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 이미지 폭을 컨테이너에 맞춤 | 약 927px에서 사이드바를 열고 확인 | 미기록 / ____ |
| [#43](https://github.com/ai-ocst-team/ai-studio-week09/issues/43) | Minor | 영문 열과 중복 파일명 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 표 열 한글화, 중복 열 정리, 날짜 표시 통일 | 탭 1·2의 열 이름과 날짜 확인 | 미기록 / ____ |
| [#44](https://github.com/ai-ocst-team/ai-studio-week09/issues/44) | Minor | 사진과 무관한 질문에도 응답 | [#60](https://github.com/ai-ocst-team/ai-studio-week09/pull/60) 주제 제한 지침 추가. 이슈 댓글에 LIVE 거절 확인 기록 | 무관한 질문 거절 후 사진 질문 정상 응답 | 관련 인젝션 거부 확인. 무관한 수학 질문은 재검증 미실행. [증빙](evidence/injection_direct_chat.webp) / 신비·12-19 |
| [#45](https://github.com/ai-ocst-team/ai-studio-week09/issues/45) | Suggestion | CSV의 용도 설명 부족 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 백업과 탭 2 재분석 안내 추가 | 평가 후 다운로드 영역 확인 | 미기록 / ____ |
| [#51](https://github.com/ai-ocst-team/ai-studio-week09/issues/51) | Minor | 태그 가이드 가독성 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 등장 태그와 전체 사전 분리 | 두 가이드의 범위와 문구 확인 | 미기록 / ____ |
| [#52](https://github.com/ai-ocst-team/ai-studio-week09/issues/52) | Suggestion | 탭 2 이름이 불명확 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 대시보드 & AI 리포트로 변경하고 설명 추가 | 탭 이름과 첫 안내 확인 | 미기록 / ____ |
| [#54](https://github.com/ai-ocst-team/ai-studio-week09/issues/54) | Minor | 파일 변경 시 대화 소실 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 맥락 변경 안내와 선택적 초기화 도입 | 대화 후 파일을 바꿔 대화 유지와 초기화 확인 | 미기록 / ____ |
| [#55](https://github.com/ai-ocst-team/ai-studio-week09/issues/55) | Suggestion | 선택 사진 일괄 삭제 불가 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 전체 삭제 버튼과 업로더 초기화 추가 | 복수 선택 후 전체 삭제와 개수 초기화 확인 | Pass: 전체 삭제 확인(수행자 관찰) / 신비·12-19 (로컬 MOCK) |
| [#56](https://github.com/ai-ocst-team/ai-studio-week09/issues/56) | Minor | 비표준 CSV 태그 허용 | 보류. 이슈 댓글에서 외부 CSV·기존 테스트 호환을 위해 구조 검증 유지 | 비표준 태그 경고는 향후 과제. 발표 한계로 기록 | 보류 사유 확인. LIVE에서 비표준 태그는 포함되나 지시로 따르지 않음. [증빙](evidence/injection_csv_chat.webp) / 신비·12-19 |
| [#58](https://github.com/ai-ocst-team/ai-studio-week09/issues/58) | Minor | 피사체와 세부 점수로 질문하기 어려움 | [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 피사체 요약과 세부 점수를 선택 항목으로 전달 | 파일명 없이 피사체와 점수 질문, 값 누락 시 추측 여부 확인 | 미기록 / ____ |

## 3. 최종 조치와 발표 인계

- 최종 확인자·일자 / 배포 커밋 — ____ / ____
- Major #40·#46·#57 최종 재검증 결과 — ____
- 추가 이슈·상태 변경 / 수정 커밋 및 전후 비교 — ____
- 미반영 사유·16주차 발표 한계 — #56은 외부 CSV 호환을 유지하며 비표준 태그 경고를 향후 검토한다. 나머지 보류 결정은 ____.
- 관련 기록 — [15주차 UI 변경 기록](../../ai_log/15주차_하정윤.md) · [통합 검증](VERIFICATION_W15.md)
