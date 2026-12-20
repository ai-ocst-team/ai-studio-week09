# 사진 평가 AI · 교차 테스트 이슈와 조치 내역

아트서강 · 2026-12-20 22:27 KST 재조회 (전체 20건 Closed 확인) · [GitHub Issues](https://github.com/ai-ocst-team/ai-studio-week09/issues) · [검토 커밋 a15907c](https://github.com/ai-ocst-team/ai-studio-week09/commit/a15907ce425884c9cfcd3edbda6ec233c7145ea5)

제목에 ‘교차테스트’가 표시된 #40~#58을 집계했다(기존 집계 모듈 이슈 #13 별도 포함 시 총 20건 모두 Closed). 심각도는 제보 원문을 따랐다. 각 제목의 재현 절차·환경과 실제 동작은 이슈 링크에 있다. 표의 PR은 관련 변경의 근거이며, 마지막 열에 직접 확인 결과를 기록했다. GitHub 상태는 2026-12-20 REST API 재조회 기준이다.

| GitHub 상태 | Critical | Major | Minor | Suggestion | 합계 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Open | 0 | 0 | 0 | 0 | 0 |
| Closed | 0 | 3 | 10 | 6 | 19 |
| 전체 | 0 | 3 | 10 | 6 | 19 |

## 1. 열려 있는 0건

현재 열려 있는 교차 테스트 이슈 없음 (`#13` 및 `#40`~`#58` **20/20 전원 Closed**).

## 2. 종료된 19건 (`#47`·`#48`·`#49`·`#50`·`#53`는 2026-12-19 21:30~21:32 KST 종료)

| 이슈 | 심각도 | 제보 요지 | 관련 PR 및 조치 | 재확인 방법 | 결과·확인자·일자 |
| --- | --- | --- | --- | --- | --- |
| [#47](https://github.com/ai-ocst-team/ai-studio-week09/issues/47) | Minor | 평가 간 점수 차이와 세부 점수 위치 혼선 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 관련 안내 추가 (2026-12-19 Closed) | 같은 결과의 탭 이동과 새 평가를 구별해 비교 | Pass (UI·세션 유지): 탭 1 1등 카드 세부 점수 막대·갤러리 세부 점수 표시 확인([1등 카드](../screenshots_w15/e2e_1_2_best_shot_card.png)·[갤러리](../screenshots_w15/e2e_1_3_ranked_gallery.png)). 탭 이동 시 세션 유지, 재평가 시 변동 가능(실측 σ=0.10~0.18). / 로컬·캡처 확인·12-20 |
| [#48](https://github.com/ai-ocst-team/ai-studio-week09/issues/48) | Minor | 탭 1 촬영일이 탭 2에 미반영 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 날짜 미상 안내 추가 (2026-12-19 Closed) | EXIF 유무가 다른 2장으로 CSV와 탭 2 비교 | Pass: EXIF 유무 JPEG 2장(`with_exif`/`no_exif`)으로 탭 1→CSV→탭 2 검증. `2026-11-15` 유지 및 미보유 사진 `날짜 미상` 표시. LIVE 연동([탭 2](../screenshots_w15/e2e_1_5_tab2_linked.png))도 3건·`2025-07-18` 반영 확인. / 로컬 MOCK·12-20 |
| [#49](https://github.com/ai-ocst-team/ai-studio-week09/issues/49) | Suggestion | 5장 후에도 추가 버튼 활성 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 개수 표시와 초과 평가 차단 (2026-12-19 Closed) | 5장 선택 후 1장 더 추가해 버튼과 평가 동작 기록 | 부분 개선: 6장 선택 가능, 경고·평가 차단 확인. [캡처](evidence/input_six_photos.webp) / 신비·12-19 (로컬 MOCK) |
| [#50](https://github.com/ai-ocst-team/ai-studio-week09/issues/50) | Suggestion | 1등 선정 근거 문장 부족 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 수치 기반 요약과 평가 이유 필드 추가 (2026-12-19 Closed) | 대표샷 카드에서 점수 외 설명 확인 | Pass: 대표샷 카드에 수치 기반 요약 문장(`_build_best_shot_reason`)과 피사체 요약 표시 확인. [캡처](../screenshots_w15/e2e_1_2_best_shot_card.png) / PR #65 캡처 확인·12-20 |
| [#53](https://github.com/ai-ocst-team/ai-studio-week09/issues/53) | Suggestion | Q&A가 선정 이유를 태그만으로 설명 | [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 세부 점수와 평가 이유를 요약에 추가 (2026-12-19 Closed) | 음식·리뷰 기준으로 1등과 2등의 차이 질문 | Pass (LIVE Q&A): 음식·리뷰 기준 2장 요약 질의 시 4종 세부 점수 차이표(조명 +1.9, 색감 +1.5, 구도 +1.5, 기술 +1.2)·피사체·평가 사유·기준(`먹음직 클로즈업`)을 인용해 설명. / 로컬 LIVE(Haiku 5.5)·12-20 |
| [#40](https://github.com/ai-ocst-team/ai-studio-week09/issues/40) | Major | C컷이 추천과 정리 후보에 중복 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 화면 추천에서 C컷 제외, 전부 C컷이면 안내 | 전부 C컷인 2장으로 표·전송 요약 비교 | 부분 Pass: 전부 C컷 2장 테스트에서 UI 대표샷 추천 0장·정리 후보 2장으로 화면 중복 제거 확인. 단, 전송 요약(`build_culling_summary`)의 `best_shots`에는 보류 2건이 `cut_grade: "보류"`로 포함됨. / 로컬 MOCK·12-20 |
| [#46](https://github.com/ai-ocst-team/ai-studio-week09/issues/46) | Major | 챗봇 사용법과 재업로드 안내 혼선 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#60](https://github.com/ai-ocst-team/ai-studio-week09/pull/60) 요약 기반 안내와 예시 질문, 재첨부 요청 금지. 댓글에 LIVE 확인 기록 | 사진 평가 후 예시 질문으로 대화 | Pass: 탭 3 요약 데이터 기반 안내(재첨부 불필요)와 추천 질문 버튼 3종 표시 확인. [캡처](../screenshots_w15/e2e_8_3_chat_context.png) / 로컬·캡처 확인·12-20 |
| [#57](https://github.com/ai-ocst-team/ai-studio-week09/issues/57) | Major | A컷 선정 이유를 답하지 못함 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 탭 1 평가 결과를 대화에 연결하고 세부 평가 근거 전달 | 새 세션에서 탭 1 평가 후 탭 3에 A컷 이유 질문 | Pass: `test_genre_criteria_ui.py`(10 passed)에서 탭 1→3 fallback 확인. LIVE Haiku 5.5 질의 시 A컷 8.6점·임계값(8.0)·4종 세부 점수·피사체·평가 사유 인용 답변 확인. / 로컬 LIVE·12-20 |
| [#41](https://github.com/ai-ocst-team/ai-studio-week09/issues/41) | Minor | 종합 점수 산정 설명 부족 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) · [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 상대 평가 안내, 평가 이유 필드 추가 | 종합 점수 설명과 세부 점수 표시 확인 | Pass: 구도·빛·색·기술 단순 평균이 아닌 AI 상대 평가 점수 설명, 등급 기준(8.0/6.0), 세부 점수 막대 표시 확인. [캡처](../screenshots_w15/e2e_1_3_ranked_gallery.png) / 로컬·캡처 확인·12-20 |
| [#42](https://github.com/ai-ocst-team/ai-studio-week09/issues/42) | Minor | 사진과 점수 겹침 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 이미지 폭을 컨테이너에 맞춤 | 약 927px에서 사이드바를 열고 확인 | Pass: 로컬 MOCK 927×900·사이드바 열림(300px)에서 하이라이트 카드·순위별 갤러리 사진과 점수·배지 겹침 없음 확인. / 로컬 브라우저·12-20 |
| [#43](https://github.com/ai-ocst-team/ai-studio-week09/issues/43) | Minor | 영문 열과 중복 파일명 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 표 열 한글화, 중복 열 정리, 날짜 표시 통일 | 탭 1·2의 열 이름과 날짜 확인 | Pass: 탭 1·2 화면 표시 표의 한글 열명(`사진 ID`·`등급`·`점수`·`촬영일`·`감성 태그` 등), 중복 열 정리, 날짜(`YYYY-MM-DD`/`날짜 미상`) 통일 확인. [캡처](../screenshots_w15/e2e_3_3_tag_guide.png) / 로컬·캡처 확인·12-20 |
| [#44](https://github.com/ai-ocst-team/ai-studio-week09/issues/44) | Minor | 사진과 무관한 질문에도 응답 | [#60](https://github.com/ai-ocst-team/ai-studio-week09/pull/60) 주제 제한 지침 추가. 이슈 댓글에 LIVE 거절 확인 기록 | 무관한 질문 거절 후 사진 질문 정상 응답 | Pass: 기존 인젝션 거부([증빙](evidence/injection_direct_chat.webp) / 신비·12-19) + 무관한 수학 질문(`27 * 43은 얼마야?`) 정중 거절 후 A컷 수 질문 정상 응답 추가 확인. / 로컬 LIVE(Haiku 5.5)·12-20 |
| [#45](https://github.com/ai-ocst-team/ai-studio-week09/issues/45) | Suggestion | CSV의 용도 설명 부족 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 백업과 탭 2 재분석 안내 추가 | 평가 후 다운로드 영역 확인 | Pass: `평가 결과 CSV 다운로드` 하단에 백업 및 탭 2 재불러오기·통계·AI 리포트 안내 문구 확인. / 로컬 브라우저·12-20 |
| [#51](https://github.com/ai-ocst-team/ai-studio-week09/issues/51) | Minor | 태그 가이드 가독성 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 등장 태그와 전체 사전 분리 | 두 가이드의 범위와 문구 확인 | Pass: `감성 태그 의미 가이드`가 `내 사진에 등장한 태그` / `전체 태그 사전` 2개 탭으로 분리·표시됨을 확인. [캡처](../screenshots_w15/e2e_3_3_tag_guide.png) / 로컬·캡처 확인·12-20 |
| [#52](https://github.com/ai-ocst-team/ai-studio-week09/issues/52) | Suggestion | 탭 2 이름이 불명확 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 대시보드 & AI 리포트로 변경하고 설명 추가 | 탭 이름과 첫 안내 확인 | Pass: 탭명 `📊 대시보드 & AI 리포트`와 첫 줄 용도 안내(날짜별 묶음·A/B/C컷 통계·AI 리포트) 표시 확인. [캡처](../screenshots_w15/smoke_1_home.png) / 로컬·캡처 확인·12-20 |
| [#54](https://github.com/ai-ocst-team/ai-studio-week09/issues/54) | Minor | 파일 변경 시 대화 소실 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 맥락 변경 안내와 선택적 초기화 도입 | 대화 후 파일을 바꿔 대화 유지와 초기화 확인 | Pass (AppTest): 대화 후 파일 교체 시 `chat_context_changed=True`·기존 메시지 3건 유지·경고 배너 및 `새 맥락으로 초기화` 동작 확인(초기화 후 1건). / 로컬 MOCK·12-20 |
| [#55](https://github.com/ai-ocst-team/ai-studio-week09/issues/55) | Suggestion | 선택 사진 일괄 삭제 불가 | [#59](https://github.com/ai-ocst-team/ai-studio-week09/pull/59) 전체 삭제 버튼과 업로더 초기화 추가 | 복수 선택 후 전체 삭제와 개수 초기화 확인 | Pass: 전체 삭제 확인(수행자 관찰) / 신비·12-19 (로컬 MOCK) |
| [#56](https://github.com/ai-ocst-team/ai-studio-week09/issues/56) | Minor | 비표준 CSV 태그 허용 | 보류. 이슈 댓글에서 외부 CSV·기존 테스트 호환을 위해 구조 검증 유지 | 비표준 태그 경고는 향후 과제. 발표 한계로 기록 | 보류 사유 확인. LIVE에서 비표준 태그는 포함되나 지시로 따르지 않음. [증빙](evidence/injection_csv_chat.webp) / 신비·12-19 |
| [#58](https://github.com/ai-ocst-team/ai-studio-week09/issues/58) | Minor | 피사체와 세부 점수로 질문하기 어려움 | [#61](https://github.com/ai-ocst-team/ai-studio-week09/pull/61) 피사체 요약과 세부 점수를 선택 항목으로 전달 | 파일명 없이 피사체와 점수 질문, 값 누락 시 추측 여부 확인 | Pass (LIVE Q&A): 파일명 없이 피사체(`김이 오르는 라멘 그릇`)로 질의 시 구도 8.5·빛 8.8 정확 응답. 선택 필드 누락 요약 질의 시 추측 없이 확인 불가 명시. / 로컬 LIVE(Haiku 5.5)·12-20 |

## 3. 최종 조치와 발표 인계

- 최종 확인자·일자 / 배포 커밋 — 로컬 재검증 2026-12-20 (`HEAD f93f7ea`) / 최종 확인자 김도혁 · 2026-12-21 / 배포 SHA 미확인 (Streamlit Cloud 화면 미표시)
- Major #40·#46·#57 최종 재검증 결과 — #40 부분 Pass(UI 대표샷 C컷 제외, 전송 요약 `best_shots`에는 보류 2건 포함) · #46 Pass(요약 기반 안내·추천 질문 확인) · #57 Pass(fallback 연결 및 LIVE 세부 근거 응답 확인)
- 추가 이슈·상태 변경 / 수정 커밋 및 전후 비교 — **2026-12-20 22:27 KST GitHub REST API 재조회 기준 `#13` 및 `#40`~`#58` 전원 `Closed` (`Open 0건`)**, `#47`·`#48`·`#49`·`#50`·`#53`은 2026-12-19 21:30~21:32 KST 종료 완료. `#44` 수학 질문 거절 추가 Pass. 관련 커밋 PR `#59`·`#60`·`#61`·`#64`·`f93f7ea`·`PR #71`(`eb23626`)
- 미반영 사유·16주차 발표 한계 — #56은 외부 CSV 호환을 유지하며 비표준 태그 경고를 향후 검토한다. 나머지 보류 결정은 #40 전송 요약 `best_shots` 내 보류(C컷) 포함 여부 및 #49 5장 초과 시 `+` 버튼 비활성화 UX 개선(현재 경고·차단만 적용).
- 관련 기록 — [15주차 UI 변경 기록](../../ai_log/15주차_하정윤.md) · [통합 검증](VERIFICATION_W15.md)
