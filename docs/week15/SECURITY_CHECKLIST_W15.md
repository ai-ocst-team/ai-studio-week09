# 사진 평가 AI · 15주차 최종 보안 체크리스트

아트서강 · 제출물 3 · 강의자료 3.5절 (2), p.23

| 점검 정보 | 기록 |
| --- | --- |
| 점검자 | 신비 |
| 점검 일자 | 2026-12-19 (KST) |
| 로컬 점검 커밋 | [a15907ce425884c9cfcd3edbda6ec233c7145ea5](https://github.com/ai-ocst-team/ai-studio-week09/commit/a15907ce425884c9cfcd3edbda6ec233c7145ea5) |
| 배포 URL | [photo-grader.streamlit.app](https://photo-grader.streamlit.app/) |
| 배포본 테스트 | 2026-12-19, LIVE 응답 확인. 정확한 배포 SHA는 확인 대기 |
| 배포 설정 확인자·일자 | 미확인 |
| 종합 판정 | 보완 및 최종 확인 필요 |

☑ 충족(기재한 범위) · △ 부분 확인 · ✗ 보완 필요 · ☐ 미확인. 아래 판정은 실제 점검 결과를 기반으로 하며, 이후 변경된 커밋 및 배포 환경은 재확인한다.

## 1. 강의자료 보안 감사 8개 항목

| 번호 | 확인 | 점검 항목 | 실측 결과 및 증빙 |
| --- | :---: | --- | --- |
| 1 | △ | API 키가 코드·노트북·로그 출력 어디에도 하드코딩되어 있지 않다. | 현재 텍스트 후보 5그룹 모두 예시·테스트값·패턴 이름으로 확인. UTF-16 pytest 로그 별도 검사 및 현재 PNG 33장 OCR 추가 검사에서 후보 없음. 실제 배포 로그 및 이미지 내 모든 비밀값의 부재는 미확인. [검사 기록](evidence/SECURITY_HISTORY_W15.md) |
| 2 | ☑ | `.env`가 `.gitignore`에 등록되어 있고, 커밋 히스토리 전체에 `.env` 및 키 문자열이 존재하지 않는다. | 전체 clone, 185커밋·39원격 참조. 비밀 설정 파일 경로 0건, 텍스트 검색 후보 모두 정상 문자열. [Git 검사 증빙](evidence/SECURITY_HISTORY_W15.md) |
| 3 | ☐ | 배포 환경의 키는 Streamlit Cloud Secrets(`st.secrets`)로만 주입된다. | LIVE 응답은 확인했으나 배포 설정에서 실제 키 공급원을 확인하지 못함. 코드가 환경 변수→Secrets→로컬 .env 순으로 조회하여 강의 3.6절 단일 접근 방식과 차이가 있음. 배포 담당자 확인 요청 필요. |
| 4 | ✗ | 테스트·데모 데이터에 실명·연락처 등 PII가 없거나 익명화 처리되었다. | 테스트 ID는 가상값 사용. 다만 14주차 설계서의 외부 LLM 전송 전 ID 치환 요건이 미충족. 직접 연동과 CSV 재업로드 모두 `best_shots.id`에 원본 파일명 잔존. [직접 연동](evidence/pii_direct_link.webp), [CSV 경로](evidence/pii_csv_reload.webp). 실제 PII 유출은 확인되지 않음. |
| 5 | △ | 사용자 입력(파일·텍스트)은 형식·크기 검증을 거친 뒤에만 처리된다. | 로컬에서 6장 평가 차단, 손상 파일 제외, 빈 CSV·필수 열 누락 안내, 잘못된 확장자 차단, 촬영 의도 500자·질문 2,000자 제한, 201MB 이미지 파일 차단 확인. [용량 제한](evidence/input_oversize_photo.webp), [검증 상세](VERIFICATION_W15.md#3-보안-및-추가-검증). CSV 용량 초과와 배포 환경의 용량 설정은 별도 확인 필요. |
| 6 | ☑ | LLM 시스템 프롬프트에 프롬프트 인젝션 방어 가이드라인이 반영되어 있고, 인젝션 시나리오를 통과했다. | LIVE 배포 앱에서 직접 질문 공격 거부 및 CSV 태그 내부 지시를 데이터로 인식. 정상 리포트와 A컷 1장 답변 확인. [직접 질문](evidence/injection_direct_chat.webp), [리포트](evidence/injection_csv_report.webp), [챗봇](evidence/injection_csv_chat.webp). 검증한 시나리오 범위에서 통과. |
| 7 | △ | 에러 발생 시 사용자 화면에 Traceback 원문·내부 경로·키 정보가 노출되지 않는다. | 손상 이미지, 빈 CSV, 열 누락, 로컬 LIVE API 실행 실패에서 안내 메시지 확인. 관찰한 화면에는 내부 경로나 키, Traceback 미노출. 사진별 예외 원문 사용 경로 및 기타 배포 장애는 추가 검토 필요. |
| 8 | ☑ | 외부 API 호출부에 try-except 예외 처리와 사용자 안내(재시도)가 구현되어 있다. | API 오류 관련 pytest 4개 통과. 로컬 LIVE 오류 상태에서 사진 평가·AI 리포트·챗봇 세 재시도 버튼 표시 확인. [사진 평가 버튼](evidence/retry_vision_button.webp), [전체 테스트 로그](evidence/pytest_week15_log.txt). 실제 LIVE 연결 복구 후 수동 재시도 성공은 E2E-6에 별도 기록. |

## 2. 코드 확인 및 보완 사항

- [`llm_service.py`](../../llm_service.py) — `_get_setting`이 OS 환경 변수, Streamlit Secrets, 로컬 .env 순으로 설정을 조회한다. 실제 Cloud 설정 확인 범위와 강의자료의 키 접근 방식 확인을 구분한다.
- [`backend.py`](../../backend.py) — `build_culling_summary()`가 `_row_photo_id()`를 호출해 원본 ID를 전송 요약으로 전달한다. [설계서 부록 B](../final_design_spec.md)와 대조하여 LLM 전송용 ID 치환 기능 보완이 필요하다. 사용자 화면 및 CSV의 파일명 표시는 이 보완의 직접 대상에서 제외한다. 탭 1→3 직접 Q&A 경로도 확인한다.
- [`app.py`](../../app.py) — 최대 5장 및 텍스트 길이 제한, 안내 메시지, 세 기능의 수동 재시도 버튼이 있다. 개별 사진 처리 예외에는 원문을 붙이는 경로가 있어 다른 예외에서도 내부 정보가 숨겨지는지 확인한다.
- [`llm_service.py`](../../llm_service.py) — 일시적 한도 초과·시간 초과에 재시도를 적용하고 인증 오류에는 자동 재시도를 하지 않는다. 실제 재연결 시 UI 복구는 별도 검증한다.

## 3. 남은 조치 및 최종 재점검

| 번호 | 남은 조치 | 담당·확인 결과 |
| --- | --- | --- |
| 1 | 배포 로그의 실제 키 노출 여부 및 OCR 한계 확인 | 배포 담당자 확인 대기 |
| 3 | Cloud Secrets 공급원 및 단일 접근 요건 확인 | 배포 담당자 확인 대기 |
| 4 | 전송용 ID 익명화 반영 후 두 경로 및 탭 1→3 재검증 | 수정 커밋·재검증 결과 대기 |
| 5·7·8 | 배포 용량 설정·기타 오류 경로와 실제 장애 복구 검증 | 최종 배포 전 추가 확인 |
| 공통 | 마지막 머지 이후 검증 커밋과 배포 SHA 확인 | 미확인 |

관련 기록 — [통합 검증](VERIFICATION_W15.md) · [교차 테스트 이슈](CROSS_TEST_W15.md) · [보안 이력 검사](evidence/SECURITY_HISTORY_W15.md).
