# AI 오케스트레이션 스튜디오 · 제14주차
## 최종 상세 설계 문서 (Scope Lock & Release Specification)

> **"설계의 완성은 더할 것이 없을 때가 아니라, 뺄 것이 없을 때다."**

| 항목 | 내용 |
| :--- | :--- |
| **팀명** | 아트서강 |
| **팀원** | 하정윤, 김도혁, 류시향, 박상현, 신비 |
| **저장소 / 배포 URL** | https://github.com/ai-ocst-team/ai-studio-week09 / https://photo-grader.streamlit.app/ |
| **7주차 V1 원본 문서** | [docs/설계문서_V1_최종완성본.md](설계문서_V1_최종완성본.md) (구 저장소: https://github.com/ai-ocst-team/photo-grader, 2026-10-15) |
| **기준 코드 커밋** | `main` `59864b6` (13주차 PR #31·#34 및 14주차 선반영 `20ee940`·`453c705`·`59864b6` 기준) |
| **문서 버전 / 작성일** | v2.2 (14주차 최종 설계 마감본: 캐싱·맥락 fallback·확장 로드맵 반영) / 2026-12-08 |

---

## 1장. 문제 정의서 최종본

### 1.1 대상 사용자 · 문제 · 해결 방식 한 문장 정의
> **출사나 여행 후 쌓인 수십~수백 장의 사진을 정리할 시간이 부족한 아마추어·취미 사진가와 크리에이터가, 장르별 선별 기준(인물·풍경·음식·반려동물·기록)과 촬영 의도를 설정한 뒤 사진 또는 분석 CSV를 업로드하면, 촬영 기간별 묶기·대표샷(A컷) 선정·C컷 정리 후보 추출 및 실제 Claude AI 인사이트 리포트를 한 번에 제공받아 선별 피로를 줄이게 한다.**

### 1.2 V1(7주차) 대비 변경 이력 표

> 7주차 원본 비교 기준: [설계문서_V1_최종완성본.md](설계문서_V1_최종완성본.md)

| 구분 | 7주차 설계 문서 V1 | 14주차 최종 설계 (V2.1) | 변경 사유 및 근거 (피드백 반영) |
| :--- | :--- | :--- | :--- |
| **모듈 구조 · 캐시** | 4모듈(`photo_analyzer`, `photo_vlm_engine`, `photo_analytics`, `photo_storage_manager`) + SQLite SHA-256 중복 캐시 | **5대 코어 모듈 + 3계층(`app.py` · `backend.py` · `llm_service.py`)** + `st.session_state` 결과·시그니처 캐시 | 9~10주차 모듈별 독립 테스트·오케스트레이션 분리 및 Streamlit Cloud 무상태(Stateless) 환경 대응 |
| **핵심 가치** | 개별 사진 1장의 4대 영역 채점 및 3개월 성장 추적 중심 | **출사/여행 기간 자동 묶기 + 장르별 선별 의도 기반 대표샷(A컷) 선정 및 C컷 정리** 중심 | 13주차 교수님 피드백(*"단순 채점은 사업성이 약하며, 많은 사진을 묶어주고 대표샷을 제공하는 방향 + 의도를 질문 등으로 파악하는 방식이 유리"*) 반영 |
| **실행 형태** | 로컬 Python CLI + SQLite DB + Excel(`.xlsx`) + Lightroom `.xmp` | **Streamlit Community Cloud 웹 앱** (`app.py`, 3탭) + CSV 업로드/다운로드 | 11~12주차 웹 UI·조기 배포 전환. 클라우드 환경에서 SQLite 로컬 영구 저장 및 XMP 파일 생성은 실효성이 낮고 데모 동선과 불일치 |
| **LLM 제공자** | Gemini 기본 (`analyze_with_gemini`), GPT-4o/Claude 선택 | **Anthropic Claude API (`claude-haiku-4-5`) 단일 표준화** (`llm_service.py`) | 13주차 실연동 시 팀 지급 Claude 키로 통합. Vision·JSON 리포트·Q&A 챗봇 3경로를 단일 어댑터에서 재시도·`usage` 추적 |
| **태그 어휘 체계** | 8대 범주 통제 어휘 | **6대 범주 29종 통제 어휘** (`_TAG_VOCABULARY` + `TAG_GLOSSARY`) | 9~10주차 구현·검증 단계에서 중복 범주를 통합하고, 12주차 교차 테스트 피드백에 따라 29종 한국어 의미 가이드(`TAG_GLOSSARY`) 추가 |
| **의도 파악 방식** | 선택적 자유 텍스트 `hint` 1개 | **장르별 선별 기준 설정 탭(5개 장르 복수 선택) + 선택적 자유 의도(`hint`)** | 13주차 피드백 및 혼합 앨범(여행 사진 내 인물·풍경·음식 혼재) 현실 반영: 단일 순차 질문 대신 장르별 기준 체크 후 Claude Vision·리포트 프롬프트(`culling_criteria`)에 직접 전달(14주차 선반영 완료) |
| **선별(Culling) 출력** | Lightroom 1~5성 별점 및 XMP 사이드카 | **A컷(대표샷) / B컷(보관) / C컷(보류·정리 후보) 등급 + 대표샷 TOP 3 및 C컷 CSV 다운로드** | 12주차 교차 테스트 피드백(강민규) 반영. 웹 브라우저의 로컬 파일 삭제 불가 제약을 안전한 CSV 다운로드로 해결 |
| **실제 이미지 입력 규모** | 단일 ~ 수백 장 배치 + RAW(`.ARW`, `.MPO`) | **웹 Vision 직접 평가는 1회 최대 5장(JPG/PNG/WEBP)**, 대량 사진은 CSV 업로드로 처리 | 13주차 토큰 한도·응답 시간 검증 결과 반영. 대량 이미지 Vision 호출은 타임아웃·크레딧 소진 리스크가 큼 |

### 1.3 스코프 락 선언문 (MoSCoW 분류 및 제거 근거)

> **선언**: 본 문서 승인(Sign-off) 이후 15주차 구현 스프린트 종료 시까지 아래 **Must 3개 기능(및 이미 선반영된 Should 1) 외에는 신규 기능을 추가하지 않는다.** 15주차는 이미 동작 중인 3탭 파이프라인과 장르별 선별 기준 연동을 유지하면서, 13주차 보안 감사 보완 항목(#5 PII ID 마스킹), 미사용 파일 정리, 8대 E2E 교차 테스트 완결에 집중한다.

#### (1) Must Have (핵심 기능 3개 — 15주차 E2E·보안 검증 완결 필수)

| ID | Must 기능명 | 현재 상태 (`main` `59864b6` 기준) | 15주차 완성 목표 |
| :---: | :--- | :--- | :--- |
| **Must 1** | **장르별 선별 기준 적용 사진 대표샷 뽑기 (Vision 1~5장)** | 14주차 선반영 + 15주차 완료 (`GENRE_CRITERIA_OPTIONS` 5개 장르 UI + `build_genre_criteria_hint()` 결합 + 최대 5장 Vision 평가 + 1등 대표샷·순위별 비교 갤러리 + EXIF 촬영일/회전 보정 + `_sanitize_vision_payload()` 태그 환각 방어 + `v7_hint_boost`·`1568px`·`effort=low` `823b61c` + **Vision Prompt Caching `cache_control` & 캐시 토큰 추적 `9cd4092`**) | 실사진 LIVE/Mock E2E 교차 검증 및 예외 경로(6장 초과·손상 이미지·API 오류) 최종 안정화 |
| **Must 2** | **출사/여행 기간 자동 묶기 · 대표샷 TOP 3 & C컷 정리 리포트 (CSV + JSON LLM)** | 14주차 선반영 포함 완료 (UTF-8/CP949 로드, `gap_days` 세션 묶기, 대표샷/C컷 CSV 다운로드, PII 제외 요약 + `culling_criteria` 연동, Claude JSON 리포트) | `build_culling_summary(..., anonymize_ids=True)` 적용으로 `best_shots.id` 익명화 보완(보안 감사 #5) 및 통합 검증 |
| **Must 3** | **맥락 기반 AI Culling Q&A 챗봇 & 공통 예외 방어·토큰 모니터** | 13주차 구현 완료 (선택 묶음 맥락 Q&A, API 오류 안내·재시도 버튼, 세션 토큰 모니터, `session_state` 결과 유지) | **탭 1 Vision 평가 결과(`vision_eval_df`) 기반 챗봇 맥락 fallback 연결** + 전 탭 예외 경로(RateLimit·Timeout·파싱 실패·오입력·빈 CSV) E2E 교차 검증 및 최종 안정화 |

#### (2) Should Have
- **Should 1** *(✅ 14주차 선반영 완료)*: 탭 1(Vision 평가 결과)을 `format_vision_results_for_csv()` 및 `data_source="vision"` 상태로 탭 2(CSV 출사 묶음 대시보드)에 원클릭 연동 및 CSV 다운로드(`vision_eval_results.csv`) 제공.

#### (3) Could Have (이번 학기 구현 안 함 — 16주차 발표 향후 로드맵)
- **Could 1**: 다중 CSV 동시 업로드 병합 (12주차 교차 테스트 백로그 유지).
- **Could 2**: 이미지 임베딩 기반 유사 장면 자동 클러스터링.
- **Could 3**: 사용자 과거 선호 사진과의 점수 프로필 자동 대조(개인화 취향 학습) 및 세부 점수 가중치 재계산(`weighted_score`).
- **Could 4**: 대량 사진(100~1,000장) 비동기 Batch API 및 스레드 안전 병렬 평가 확장 (현재 `_LAST_VISION_USAGE` 전역 상태 대신 반환값 기반 집계로 리팩토링 후 적용).

#### (4) Won't Have (명시적 제거 목록과 3대 기준 근거)

| 제거 항목 | 데모 가치 (16주차 10~15분 시연) | 통합 리스크 | 검증 비용 | 제거 결정 근거 |
| :--- | :--- | :--- | :--- | :--- |
| **SQLite 영구 DB 및 Excel(`.xlsx`) 서식 리포트 (`photo_storage_manager.py`)** | 시연 동선에 등장하지 않음 | Streamlit Cloud 임시 디스크 환경에서 상태 유실·충돌 위험 | DB 스키마·Excel 서식 테스트 추가 필요 | 웹 기반 CSV 업로드/다운로드로 요구사항을 이미 충족하므로 영구 DB·Excel 계층 제거 |
| **Lightroom XMP 사이드카(`.xmp`) 및 RAW(`.ARW`/`.MPO`) 디코딩** | 웹 브라우저 시연에서 XMP 확인 불가 | `rawpy` 등 OS 종속 네이티브 패키지 빌드 실패 위험 | 카메라별 RAW 샘플 확보·테스트 비용 과다 | JPG/PNG/WEBP 표준 포맷 및 CSV 내보내기로 범위 고정 |
| **브라우저에서 로컬 PC 원본 사진 직접 삭제** | 시연 불가(웹 보안 차단) | 사용자 파일 오삭제 시 치명적 사고 | OS별 파일 권한 검증 불가 | `C컷 정리 후보 CSV 다운로드`로 안전하게 대체 |
| **수백 장 이미지 대량 Vision 배치 분석** | 시연 시간(3~5분) 내 완료 불가 | API RateLimit·타임아웃·크레딧 조기 소진 | 대량 실호출 검증 비용 과다 | 1회 최대 5장 상한 가드 유지, 대량 사진은 CSV로 처리 |
| **직접 픽셀 보정·얼굴 인식·GPS 수집·동영상 분석** | V1부터 범위 외 | PII/개인정보 보안 감사(S1~S10) 위반 위험 | 별도 비전 모델 검증 필요 | V1 제외 원칙 그대로 유지 |

---

## 2장. 최종 모듈 분해도

### 2.1 3계층 아키텍처 및 실제 저장소 구조 일치 확인

```text
ai-studio-week09/
├── app.py                              # [UI 계층] Streamlit 3탭 진입점, 장르별 선별 기준 UI, 탭 1→탭 2 연동, EXIF 회전 보정, session_state 관리, 오류 안내·재시도, 토큰 모니터
│
├── backend.py                          # [백엔드 계층] CSV 검증·정제 어댑터, 세션 묶기, A/B/C컷 등급, 장르별 기준 결합(build_genre_criteria_hint), 대표샷/C컷 추출, Vision 브릿지, CSV 내보내기(format_vision_results_for_csv)
├── prepare_photo/                      # [백엔드 계층] 이미지 리사이즈(JPEG), SHA-256/dHash, EXIF 화이트리스트 7종(GPS/PII 제거)
│   └── prepare_photo.py
├── clean_analysis_dataframe/           # [백엔드 계층] final_score 결측 제거·0~10 클리핑, captured_at 날짜 정규화
│   └── clean_analysis_dataframe.py
├── aggregate_photo_insights/           # [백엔드 계층] 월별 평균 추이(YYYY-MM), 2회 이상 등장 태그 Top5/Bottom5 집계
│   └── photo_analytics.py
├── validate_vlm_response/              # [백엔드 계층] 마크다운 펜스 제거, JSON 파싱, 5대 점수·6대 태그 어휘·초점 5종 스키마 검증
│   └── validate_vlm_response.py
├── pipeline.py / main.py               # [백엔드 보조] 10주차 CLI 배치 파이프라인 (웹 앱 Must 경로에서는 미사용, 기존 통합 테스트 호환 유지)
│
├── llm_service.py                      # [LLM 계층] Claude API 호출(Vision·JSON 리포트·Q&A, max_tokens=4096), 지수 백오프 재시도, ThinkingBlock 제거, 태그 환각 정제(_sanitize_vision_payload), JSON 검증, usage 추출
├── analyze_with_gemini/                # [LLM 계층] VLM 요청 조립·프롬프트 인젝션 분리·validate_vlm_response 호출 경계
│   ├── analyze_with_gemini.py
│   └── llm_client.py                   # USE_MOCK 스위치 (true → Mock JSON / false → llm_service.analyze_photo_with_claude)
├── prompts/
│   └── photo_analysis_prompt.txt       # [LLM 계층] 시스템 지시문 및 hint 데이터 분리 규칙
│
├── .devcontainer/                      # [개발 환경] Python 3.11 Dev Container 및 8501 포트 실행 설정
├── sample_data/                        # [테스트 데이터] UTF-8 정상, CP949, 필수 컬럼 누락 CSV 3종 및 생성 스크립트
├── tests/                              # [자동 테스트] test_backend.py, test_genre_criteria_ui.py, test_llm_service.py, test_llm_client.py, test_csv_scenarios.py, test_integration.py
├── docs/                               # [설계·증빙] final_design_spec.md, week14_presentation.html, week14_post_week13_changes.md, schema.md, session_state_flow.md/.png, screenshots_w12/, screenshots_w13/
├── .env                                # [비밀 설정] 로컬 API 키·USE_MOCK (git 추적 제외)
└── .gitignore                          # .env, .env.*, .streamlit/secrets.toml, secrets.toml 제외
```

### 2.2 모듈별 책임 및 결합도 점검 (‘아는 것 / 모르는 것’)

| 계층 | 모듈 | 핵심 책임 | 아는 것 (의존) | 모르는 것 (격리) |
| :---: | :--- | :--- | :--- | :--- |
| **UI** | `app.py` | 3탭 레이아웃, 장르별 선별 기준 UI, 파일 업로드/다운로드, Vision→탭2 연동, `session_state` 관리, 예외→사용자 안내 변환 | `streamlit`, `Pillow(ImageOps)`, `backend` 공개 함수, `llm_service.is_mock_mode/get_active_model`, `anthropic` 예외 클래스 | pandas 집계/클리핑 구현, Claude 프롬프트 원문, API 키 값 |
| **백엔드** | `backend.py` | CSV 검증·정제 위임, 출사 세션 묶기, A/B/C컷 등급, 장르 기준 문자열 결합, PII 제외 요약 생성, Vision 다건 브릿지, CSV 변환 | `pandas`, 10주차 4개 코어 모듈, `llm_service` 래퍼 호출 | `streamlit` 위젯·`session_state`, Anthropic SDK 클라이언트 구현 |
| **백엔드** | `prepare_photo/` | 이미지 포맷 검증, EXIF 화이트리스트 7종 추출(PII 제거), 리사이즈 JPEG, SHA-256/dHash | `Pillow`, `hashlib`, 파일 경로 | `streamlit`, `pandas`, LLM API |
| **백엔드** | `clean_analysis_dataframe/` | 점수 결측 제거 및 0~10 클리핑, 날짜 정규화 | `pandas` DataFrame | `streamlit`, 파일 I/O, LLM API |
| **백엔드** | `aggregate_photo_insights/` | 월별 추이 및 2회 이상 등장 태그 Top 5 / Bottom 5 집계 | `pandas` DataFrame | `streamlit`, 파일 I/O, LLM API |
| **백엔드** | `validate_vlm_response/` | VLM 응답 JSON 마크다운 제거·파싱·엄격 스키마 검증 | 순수 Python `json`/`re`, 허용 어휘 상수 | `streamlit`, 네트워크, LLM 제공자 |
| **LLM** | `llm_service.py` | `st.secrets`/`.env` 키 조회, Claude Vision·리포트·챗봇 호출, 지수 백오프 재시도, `ThinkingBlock` 제거, `_sanitize_vision_payload()`, JSON 검증, `usage` 반환 | `anthropic` SDK, `dotenv`, `USE_MOCK` 설정, `validate_vlm_response` 어휘 | `pandas` DataFrame 가공, Streamlit UI 렌더링 |
| **LLM** | `analyze_with_gemini/` | `photo` 계약 검증, 프롬프트 JSON 조립(`hint` 분리), `llm_client` 호출, `validate_vlm_response` 연결 | `prompts/photo_analysis_prompt.txt`, `llm_client`, `validate_vlm_response` | `streamlit`, `pandas`, UI 상태 |

### 2.3 실제 저장소와의 불일치 항목 및 15주차 정리 계획 (S-3 점검)

| 불일치 항목 | 현재 저장소 상태 | 15주차 정리 계획 |
| :--- | :--- | :--- |
| **폴더명 `analyze_with_gemini/`** | 9주차 Gemini 설계 명칭이 남아 있으나 실제 호출은 Claude(`llm_service.py`) 사용 | 기존 200+ 테스트 및 import 경로 호환성을 위해 폴더명은 유지하고, 모듈 docstring에 Claude 어댑터 경계임을 명시 |
| **중복 사본 `validate_vlm_response/validate_vlm.py`** | 파이프라인이 쓰지 않는 빈 줄 1개 차이의 구버전 사본 잔존 | 15주차 정리 PR에서 미사용 파일 삭제 및 전체 `pytest` 재확인 |
| **보안 감사 #5 `best_shots.id` 익명화** | 현재 `build_culling_summary()`는 `best_shots.id`를 원본 ID 그대로 전달 | 15주차 PR에서 `anonymize_ids=True` 기본 옵션으로 `"photo_#1"` 치환 보완 |
| **발표 슬라이드 비용 환산 모델 표기** | `docs/week14_presentation.html` 슬라이드 6은 `claude-haiku-5-5` 단가 추정치를 인용했으나, 실제 앱 `llm_service.py` `DEFAULT_MODEL`은 `"claude-haiku-4-5"` 사용 | 실구동 모델은 `claude-haiku-4-5`로 유지하며, 최종 16주차 발표 자료에 실측 기준 모델명을 일관되게 명시 |
| **루트·테스트 임시/미추적 파일 (`api_call.py`, `scripts/`, `tests/test_week12_app.py`)** | `tests/test_week12_app.py`는 구버전 `backend` 함수를 import해 기본 `pytest` 수집 시 `ImportError` 발생 | `tests/test_week12_app.py` 정리(삭제/제외) 및 `api_call.py`·`scripts/` 릴리즈 추적 제외 |

---

## 3장. 함수 명세서

### 3.1 Must(및 선반영 Should 1) 전 함수 명세표

> *(15주차 보완 예정 항목은 `[15주차 보완]`으로 표기하며, 나머지 함수는 `main` `59864b6` 기준 실구현과 일치한다.)*

| 계층 | 함수 시그니처 | 입력 / 반환 타입 | 예외 · 경계 동작 |
| :---: | :--- | :--- | :--- |
| **UI** | `_read_csv_with_cp949_fallback(uploaded_file) -> tuple[pd.DataFrame, str]` | 업로드 파일 객체 / `(df_raw, "utf-8" \| "cp949")` | `seek(0)` 후 UTF-8 시도, `UnicodeDecodeError` 시 `seek(0)` 후 CP949 재시도. 빈 파일(`EmptyDataError`)·파싱 실패 시 `_load_csv`에서 `st.error` 출력 후 탭 2만 안전 중단 |
| **UI** | `_api_error_message(exc: Exception) -> str` | 예외 객체 / 사용자 안내 문구(`str`) | `AuthenticationError`, `RateLimitError`, `APITimeoutError`, `APIConnectionError`, `JSONDecodeError`, `ValueError`, `APIStatusError`, `RuntimeError`를 안전한 한국어 메시지로 변환(원문·키·경로 미노출) |
| **UI** | `_orient_preview_image(raw_bytes: bytes) -> Image.Image` | 원본 이미지 바이트 / 회전 보정된 `PIL.Image.Image` | `ImageOps.exif_transpose()`를 적용해 세로 사진이 눕지 않도록 보정; 손상 시 호출부에서 `(ValueError, OSError, RuntimeError)` 포착 후 경고 표시 |
| **백엔드** | `validate_columns(df: pd.DataFrame) -> list[str]` | 원본 DataFrame / 누락된 필수 컬럼명 리스트(`[]`이면 정상) | `["id", "final_score", "captured_at", "tags"]` 중 누락 열 반환; UI에서 비어 있지 않으면 `st.error` 안내 |
| **백엔드** | `prepare_uploaded_dataframe(df_raw: pd.DataFrame) -> pd.DataFrame` | 원본 DataFrame / 정제 완료 DataFrame | 필수 컬럼 누락 시 `ValueError("필수 컬럼 누락: ...")`, 중첩 태그 배열 시 `ValueError`, `final_score` 결측 행 제거 및 0~10 클리핑 |
| **백엔드** | `count_dropped_rows(df_raw: pd.DataFrame, df_clean: pd.DataFrame) -> int` | 정제 전·후 DataFrame / 제외된 행 수(`>= 0`) | `max(0, len(df_raw) - len(df_clean))` 반환; 1건 이상이면 UI에서 `st.warning` 출력 |
| **백엔드** | `group_photo_sessions(df_clean: pd.DataFrame, gap_days: int = 1) -> pd.DataFrame` | 정제 DataFrame, 간격(일) / `"session_label"` 열이 추가된 복사본 | 날짜 간격 `> gap_days`이면 새 세션 분리(`"YYYY-MM-DD ~ YYYY-MM-DD (N장)"`); `NaT` 행은 `"날짜 미상 (N장)"`으로 별도 묶음 |
| **백엔드** | `filter_by_session(df_with_sessions: pd.DataFrame, selected_session: str = "전체 묶음") -> pd.DataFrame` | 세션 DataFrame, 선택 세션 / 필터링된 복사본 | `"전체 묶음"`이거나 `"session_label"` 열이 없으면 전체 복사본 반환 |
| **백엔드** | `filter_analyses(df_clean: pd.DataFrame, min_score: float = 0.0, selected_tag: str = "전체") -> pd.DataFrame` | 정제 DataFrame, 점수 하한, 태그 / 필터링된 복사본 | 조건 일치 행 0건이어도 원래 컬럼 구조를 유지한 빈 DataFrame 반환(`df.loc[has_tag]`) |
| **백엔드** | `assign_cut_grades(df_clean: pd.DataFrame, a_cutoff: float = 8.0, b_cutoff: float = 6.0) -> pd.DataFrame` | DataFrame, A/B컷 기준 / `"cut_grade"`(`"A컷" \| "B컷" \| "보류"`) 추가 복사본 | `a_cutoff <= b_cutoff` 또는 `0~10` 범위 위반·`bool` 입력 시 `ValueError`; 빈 DataFrame이면 빈 `"cut_grade"` 열 유지 |
| **백엔드** | `summarize_cut_counts(df_graded: pd.DataFrame) -> dict[str, int]` | 등급 DataFrame / `{"A컷": int, "B컷": int, "보류": int}` | 해당 등급 0건이어도 3개 키를 모두 `0`으로 반환 |
| **백엔드** | `summarize_photo_dashboard(df_clean: pd.DataFrame) -> dict[str, Any]` | 정제 DataFrame / `{"total_photos", "avg_score", "valid_date_count", "monthly_df", "tags_df", "insights"}` | 빈 DataFrame이면 `total_photos=0`, `avg_score=0.0`, 빈 `monthly_df`/`tags_df` 반환(예외 미발생) |
| **백엔드** | `get_best_shots(df_graded: pd.DataFrame, top_n: int = 3) -> pd.DataFrame` | 등급 DataFrame, 상위 개수 / 점수 내림차순 상위 `top_n` 복사본 | 빈 DataFrame이거나 점수 열 없으면 원본 복사본 반환 |
| **백엔드** | `get_c_cut_candidates(df_graded: pd.DataFrame) -> pd.DataFrame` | 등급 DataFrame / `cut_grade == "보류"` 행 복사본 | 빈 결과 시 빈 DataFrame 반환(UI 다운로드 버튼 비활성화) |
| **백엔드** | `build_genre_criteria_hint(genre_criteria=None, custom_hint="", max_custom_chars=300) -> str` | 장르별 선택 기준 `dict`, 자유 의도 `str`, 최대 글자 수 / 결합된 프롬프트 의도 문자열(`str`) | `GENRE_CRITERIA_OPTIONS` 화이트리스트 외 항목 필터링·중복 제거; `custom_hint` 공백 제거 및 300자 절단; 둘 다 비면 `""` 반환 |
| **백엔드** | `format_vision_results_for_csv(df_eval: pd.DataFrame) -> pd.DataFrame` | Vision 평가 DataFrame / `REQUIRED_COLUMNS` 호환 DataFrame 복사본 | 빈 입력 시 `REQUIRED_COLUMNS` 빈 DF 반환; `tags` JSON 직렬화 및 중복 `aesthetic_tags` 컬럼 제거로 탭 2 `prepare_uploaded_dataframe()` 왕복 호환 |
| **백엔드** | `build_culling_summary(df_graded, summary, cut_counts, session_label="전체 묶음", culling_criteria="") -> dict[str, Any]` | 등급 DataFrame, 요약, 등급 수, 세션, 장르 기준 문자열 / PII 제외 요약 `dict` | `culling_criteria`가 비어 있지 않을 때만 요약에 포함; `best_shots`는 `id/final_score/tags` 외에 컬럼이 존재할 경우 `cut_grade`, 세부 점수 4종, `subject_summary`, `score_reason`을 조건부 포함(`#58/#53/#50/#41` 하위 호환 확장); **`[15주차 보완]`** `anonymize_ids=True` 인자 검토 |
| **백엔드** | `evaluate_uploaded_photos(uploaded_items, hint="", max_photos=5) -> tuple[pd.DataFrame, list[dict[str, str]], dict[str, int \| str]]` | `(filename, bytes)` 리스트, 의도, 최대 장수 / `(평가 df, 실패 건 errors, 합산 usage)` | 빈 입력 시 `(빈 df, [], mock_usage)`; `len > max_photos` 시 `ValueError`; 손상 이미지(`ValueError`, `OSError`)는 `errors` 기록 후 계속 처리; LLM `captured_at` 누락 시 `safe_exif["captured_at"]` fallback(`YYYY-MM-DD`); `usage`에 `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `model` 합산(`9cd4092`); API 예외는 상위로 전파 |
| **백엔드** | `prepare_photo(image_path: str \| Path) -> dict[str, Any]` | 이미지 경로 / `{"upload_bytes", "sha256", "dhash", "safe_exif", "width", "height"}` | 미존재 시 `FileNotFoundError`, 손상/미지원 포맷 시 `ValueError`; GPS 및 개인 식별 IFD 완전 배제 |
| **백엔드** | `validate_vlm_response(raw_text: str) -> dict[str, Any]` | VLM JSON 텍스트 / 검증된 분석 `dict` | 코드펜스 자동 제거; 깨진 JSON·필수 7키 누락·0~10 범위 위반·미허용 태그/범주/초점 상태 시 `ValueError` |
| **LLM** | `analyze_photo_with_claude(image_bytes: bytes, prompt: str, model: str \| None = None) -> tuple[str, dict[str, int \| str]]` | JPEG/PNG/WEBP 바이트, 요청 JSON 프롬프트, 모델 / `(정규화된 순수 JSON 문자열, usage)` | 빈 입력 시 `ValueError`; 키 미설정 시 `RuntimeError`; `max_tokens=4096`; `RateLimitError`/`APITimeoutError` 1→2→4초 최대 3회 재시도; `ThinkingBlock` 제외; `_sanitize_vision_payload()`로 장르 기준 단어 태그 환각 정제; `stop_reason == "max_tokens"` 절단 시 명시적 `ValueError`; `system` 블록 Prompt Caching(`cache_control: ephemeral`) 및 캐시 토큰(`cache_creation_input_tokens`, `cache_read_input_tokens`) `usage` 추적 적용 완료(`9cd4092`) |
| **LLM** | `generate_culling_report(summary_context: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int \| str]]` | PII 제외 요약 `dict` / `(리포트 dict, usage)` | `USE_MOCK=true` 시 Mock 반환; `dict` 외 입력 시 `TypeError`; `max_tokens=4096`; `RateLimitError`/`APITimeoutError` 최대 3회 재시도; JSON 파싱·필수 5키·`risk_level` 위반 시 `ValueError` |
| **LLM** | `generate_chat_reply(messages: list[dict[str, str]], summary_context: dict[str, Any] \| None = None) -> tuple[str, dict[str, int \| str]]` | 대화 리스트, 선택 요약 / `(응답 텍스트, usage)` | `list` 외 입력 시 `TypeError`; `max_tokens=4096`; 빈 질문이면 API 호출 없이 안내문 반환; 선두 assistant 제거 및 연속 동일 role 병합; 빈 응답 시 `ValueError` |

> **`GENRE_CRITERIA_OPTIONS` 5개 장르 화이트리스트 (실구현 확정)**:
> - `"인물"`: `인생샷(정석)`, `인스타 감성`, `단체 베스트`, `전신/OOTD`, `유머/엽사`
> - `"풍경"`: `선명/수평`, `분위기/색감`, `여행 스냅`, `랜드마크`
> - `"음식"`: `먹음직 클로즈업`, `전체 테이블`, `리뷰/정보용`
> - `"반려동물"`: `아이컨택`, `귀여운 찰나`
> - `"기록/기타"`: `글자 선명도`, `단순 메모 분리`

### 3.2 LLM 함수 출력 JSON 스키마 계약 및 위반 시 방어 동작

#### (1) `analyze_photo_with_claude` (Vision 평가 JSON 계약)
```json
{
  "final_score": 8.4,
  "composition_score": 8.5,
  "lighting_score": 8.8,
  "color_score": 8.2,
  "technique_score": 8.1,
  "aesthetic_tags": {
    "피사체 장르": ["자연풍경"],
    "빛의 조건": ["골든아워"],
    "피사체 동세": ["완전 정지"],
    "카메라 앵글": ["아이레벨"],
    "공간 구성": ["단일피사체 집중"],
    "색채 조화": ["자연스런 뉴트럴"]
  },
  "focus_status": "완벽 칼초점",
  "subject_summary": "노을빛 바다 수평선과 방파제 풍경",
  "score_reason": "수평이 안정적이고 황금빛 역광 대비가 좋으나 하단 그림자가 다소 어두움"
}
```
- **허용값 제약**: 필수 7키의 5개 점수는 `0.0 ~ 10.0` 유한 숫자(`bool` 금지), `aesthetic_tags`는 6개 범주 키 필수·범주당 허용 어휘(29종) 최대 2개(`[]` 허용), `focus_status`는 5종(`완벽 칼초점`, `미세 앞핀`, `미세 뒤핀`, `초점 이탈`, `판별 불가`) 중 하나. 선택 키 `subject_summary`(문자열, 최대 60자)·`score_reason`(문자열, 최대 120자)은 누락·빈 문자열을 허용해 기존 응답/CSV와 하위 호환되며 개인식별 정보(실명·번호판·주소·연락처) 기재를 금지한다(`#58/#53/#50/#41` 교차 테스트 반영).
- **방어 동작**: ① `ThinkingBlock` 건너뛰고 `type == "text"`만 추출 → ② 정규식 `_CODE_FENCE_RE`로 마크다운 코드펜스 제거 → ③ `json.loads` (`stop_reason == "max_tokens"` 절단 감지) → ④ `_sanitize_vision_payload()`로 장르 기준 단어 등 미허용 태그·누락 범주·2개 초과 태그 정제 → ⑤ `validate_vlm_response()` 2중 검증 → ⑥ 실패 시 해당 사진만 `errors`로 격리(`st.warning`에 사유 병기)하고 나머지 정상 사진은 계속 표시; `RateLimitError`/`APITimeoutError`는 1→2→4초 최대 3회 재시도 후 최종 실패 시 UI `st.error` + **`[다시 시도 (사진 평가)]`** 버튼 노출.

#### (2) `generate_culling_report` (묶음 정리 리포트 JSON 계약)
```json
{
  "headline": "2026-02 출사 묶음: 골든아워 자연풍경 강세, 대표샷 3장 선정 가능",
  "best_shot_summary": "상위 대표샷 3장의 평균이 8.8점으로 구도와 빛 표현이 안정적입니다.",
  "cleanup_advice": "6.0점 미만 C컷 2장은 유사 구도 A컷이 있으므로 삭제 후보로 정리하세요.",
  "findings": [
    "대상 묶음 4장 중 A컷 비율 50%",
    "골든아워·자연풍경 태그에서 최고 평균 점수 기록"
  ],
  "risk_level": "low"
}
```
- **허용값 제약**: `headline`, `best_shot_summary`, `cleanup_advice`는 공백 아닌 `str`; `findings`는 공백 아닌 문자열 1개 이상의 `list[str]`; `risk_level`은 `"low" | "medium" | "high"`.
- **방어 동작**: ① `RateLimitError`/`APITimeoutError` 1→2→4초 최대 3회 재시도 → ② `ThinkingBlock` 제외 & 코드펜스 제거 → ③ `json.loads` + 필수 5키·자료형·`risk_level` 검증 → ④ 위반/실패 시 `ValueError` 발생 → UI `_api_error_message()` 변환 후 `st.error` + **`[다시 시도 (AI 리포트)]`** 버튼 노출.

#### (3) `generate_chat_reply` (Q&A 챗봇 계약)
- **방어 동작**: 선두 `assistant` 안내문 제거 + 연속 동일 `role` 병합으로 Anthropic Messages API 역할 교대 규격 준수. API 예외 시 `s.chat_error`에 안내문 저장 + `chat_input` 일시 비활성화 + **`[다시 시도 (챗봇)]`** 버튼으로 마지막 사용자 질문 안전 재전송.
- **`[15주차 보완]` 탭 1 → 탭 3 맥락 fallback**: 탭 2(`_render_dashboard_tab`) `context`가 `None`이더라도 탭 1 `s.vision_eval_df`가 존재하면 `assign_cut_grades` + `build_culling_summary` 기반 요약 맥락을 자동 전달(또는 연동 안내)해 탭 1 평가 직후 챗봇 질문 시 맥락 단절을 방지한다.

---

## 4장. 종합 시퀀스 플로우차트

### 4.1 3계층(UI · 백엔드 · LLM) 정상 및 예외 분기 흐름

```mermaid
flowchart TD
    Start(["[시작] 사용자 웹 앱 접속 (app.py)"]) --> Init["[UI] _init_session_state()\n모드 배지 확인 + 장르별 선별 기준 패널"]
    Init --> ModeSelect{"사용자가 선택한 탭?"}

    %% ===== 탭 1: Vision 사진 평가 =====
    ModeSelect -- "탭 1: 사진 바로 대표샷 뽑기" --> V_Input["[UI] 장르별 선별 기준 선택 (5개 장르)\n+ 촬영 의도 + 사진 파일 업로드"]
    V_Input --> V_Count{"사진 수 <= 5장?"}
    V_Count -- 아니오 --> V_Over["[UI] st.warning('최대 5장 제한')\nsession_state Vision 초기화 후 대기"]
    V_Count -- 예 --> V_Btn["[UI] 'AI 대표샷 평가 실행' 클릭"]
    V_Btn --> V_Prep["[백엔드] build_genre_criteria_hint() +\nevaluate_uploaded_photos() → prepare_photo()"]
    V_Prep --> V_ImgCheck{"이미지 정상?"}
    V_ImgCheck -- "손상/미지원 (OSError/ValueError)" --> V_Skip["[백엔드] errors에 기록 후 다음 사진 진행\n[UI] 해당 파일 st.warning (원인 병기)"]
    V_ImgCheck -- 정상 --> V_LLM["[LLM] analyze_with_gemini → llm_client\n→ analyze_photo_with_claude() (max_tokens=4096)"]
    V_LLM --> V_Retry{"RateLimit / Timeout?"}
    V_Retry -- "재시도 (1→2→4s, 최대 3회)" --> V_LLM
    V_Retry -- "최종 실패 / 네트워크·인증 오류" --> V_Err["[UI] _api_error_message() → st.error\n+ [다시 시도 (사진 평가)] 버튼"]
    V_Retry -- 정상 응답 --> V_Parse{"_sanitize_vision_payload() +\nvalidate_vlm_response() 통과?"}
    V_Parse -- 실패 --> V_Skip
    V_Parse -- 통과 --> V_Rank["[백엔드] assign_cut_grades() + get_best_shots()\n+ EXIF 촬영일 fallback"]
    V_Rank --> V_Save["[UI] session_state 저장:\nvision_eval_df, vision_errors, token_usage_log\n⭐ 1등 대표샷 + 순위별 비교 갤러리(회전 보정) + CSV/탭2 연동"]

    %% ===== 탭 2: CSV 출사 묶음 & AI 리포트 =====
    ModeSelect -- "탭 2: 출사/여행 묶음 & AI 리포트" --> C_Up{"입력 출처?"}
    C_Up -- "탭 1 원클릭 연동 (data_source='vision')" --> C_Filter["[백엔드] group_photo_sessions(gap_days)\n→ filter_by_session → filter_analyses\n→ assign_cut_grades → get_best_shots(3) / get_c_cut_candidates()"]
    C_Up -- "CSV 업로드" --> C_Read["[UI] _read_csv_with_cp949_fallback()\nUTF-8 → 실패 시 seek(0) + CP949"]
    C_Read --> C_ReadOK{"읽기 & 필수 컬럼 4개 통과?"}
    C_ReadOK -- "실패 (빈 파일/파싱/컬럼 누락)" --> C_Err["[UI] st.error 안내 (스택 트레이스 미노출)\n탭 2만 안전 중단 (재업로드 대기)"]
    C_ReadOK -- 통과 --> C_Clean["[백엔드] prepare_uploaded_dataframe()\n+ count_dropped_rows()"]
    C_Clean --> C_Empty{"유효 행 > 0?"}
    C_Empty -- "0행 (빈 CSV)" --> C_EmptyWarn["[UI] st.warning('유효 점수 없음')\n리포트 생성 중단"]
    C_Empty -- "1행 이상" --> C_State["[UI] session_state 캐시 저장:\nprepared_df, uploaded_file_sig,\ndropped_row_count, encoding_used, data_source='csv'"]
    C_State --> C_Filter
    C_Filter --> C_Render["[UI] KPI 6종 · 대표샷 TOP 3 · C컷 CSV 다운로드\n· LLM 전송 요약(culling_criteria 포함, PII 제외) 표시"]
    C_Render --> C_Btn["[UI] 'AI 대표샷·C컷 정리 리포트 생성' 클릭"]
    C_Btn --> C_LLM["[LLM] request_culling_report()\n→ generate_culling_report() (Claude API)"]
    C_LLM --> C_Res{"API 호출 & JSON 스키마 검증?"}
    C_Res -- "RateLimit/Timeout (3회 재시도 후 실패)\n또는 네트워크·인증 오류" --> C_ApiErr["[UI] st.error(안전 안내문)\n+ [다시 시도 (AI 리포트)] 버튼"]
    C_Res -- "JSON 파싱 / 필수 5키 위반" --> C_ApiErr
    C_Res -- 정상 JSON --> C_RepSave["[UI] session_state 저장:\nculling_report, report_signature, token_usage_log\n→ AI 리포트 렌더링 (Rerun 시 재호출 없이 유지)"]

    %% ===== 탭 3: AI Culling Q&A 챗봇 =====
    ModeSelect -- "탭 3: AI Culling Q&A" --> Q_In["[UI] chat_input 질문 입력\n(messages에 user 추가)"]
    Q_In --> Q_LLM["[LLM] request_ai_reply(messages[1:], context)\n→ generate_chat_reply()"]
    Q_LLM --> Q_Res{"API 호출 성공?"}
    Q_Res -- "실패 (RateLimit/Timeout/네트워크/빈 응답)" --> Q_Err["[UI] chat_error 저장 → st.error\n+ [다시 시도 (챗봇)] 버튼 (입력창 잠금)"]
    Q_Res -- 성공 --> Q_Save["[UI] messages에 assistant 추가\n+ token_usage_log 누적 → 대화 렌더링"]

    V_Over --> EndNode(["[대기/종료] 사이드바 토큰 모니터 갱신"])
    V_Err --> EndNode
    V_Save --> EndNode
    C_Err --> EndNode
    C_EmptyWarn --> EndNode
    C_ApiErr --> EndNode
    C_RepSave --> EndNode
    Q_Err --> EndNode
    Q_Save --> EndNode
```

### 4.2 `st.session_state` 저장 항목 정리 (최종본)

| 구분 | 키 이름 | 자료형 | 생성·갱신 시점 | 리셋/소멸 시점 |
| :---: | :--- | :--- | :--- | :--- |
| **CSV/연동 캐시** | `prepared_df`, `uploaded_file_sig`, `dropped_row_count`, `encoding_used`, `data_source` | `DataFrame \| None`, `tuple`, `int`, `str`, `"none" \| "vision" \| "csv"` | 새 CSV 로드·정제 성공 또는 탭 1 결과 연동 시 | 파일 해제·`연동 해제`·오류·새 CSV 교체 시 `_reset_session_data()` |
| **필터 위젯** | `gap_days_filter`, `session_filter`, `a_cutoff_filter`, `b_cutoff_filter`, `min_score_filter`, `tag_filter` | `int`, `str`, `float`, `str \| None` | 사이드바 조작 시 Streamlit 자동 갱신 | 새 CSV 교체 시 기본값 복원 |
| **장르 기준** | `genre_criteria_person`, `genre_criteria_landscape`, `genre_criteria_food`, `genre_criteria_pet`, `genre_criteria_record` (`GENRE_WIDGET_KEYS`) | `list[str]` | 상단 장르별 선별 기준 `st.pills` 선택 시 | `기준 초기화` 버튼 클릭 시 `[]` 초기화 |
| **Vision 상태** | `vision_eval_df`, `vision_signature`, `vision_errors`, `vision_error` | `DataFrame \| None`, `tuple`, `list`, `str \| None` | 사진 평가 완료/실패 시 | 업로드 파일·장르 기준·촬영 의도 변경 시 초기화 |
| **리포트 상태** | `culling_report`, `report_signature`, `report_error` | `dict \| None`, `tuple`, `str \| None` | AI 리포트 생성 완료/실패 시 | 필터·묶음·장르 기준 변경 시 무효화(Rerun 중엔 유지) |
| **챗봇/토큰** | `messages`, `chat_error`, `chat_context_signature`, `token_usage_log` | `list`, `str \| None`, `tuple \| None`, `list[dict]` | 질문/응답 및 API `usage` 반환 시 누적 | `messages`: 대화 초기화 또는 분석 맥락 변경 시 / `token_usage_log`: 세션 종료까지 보존 |

---

## 5장. 통합 테스트 시나리오

### 5.1 자동 테스트 (`pytest`) 함수 명세 ↔ 테스트 케이스 매핑표

> 모든 LLM 테스트는 **모의 응답(정상 JSON · 코드펜스 JSON · `ThinkingBlock` · 깨진 JSON · 스키마 위반 JSON · 태그 환각 · `max_tokens` 절단 · `RateLimitError` · `APITimeoutError`)**을 사용해 API 비용 0원으로 반복 실행한다. (`USE_MOCK=true` 기준 **276 passed** 확인)

| 대상 함수 (3장 명세) | 테스트 파일 | 검증 범주 (정상 / 경계 / 예외) |
| :--- | :--- | :--- |
| `validate_columns`, `prepare_uploaded_dataframe`, `count_dropped_rows` | `tests/test_backend.py`, `tests/test_csv_scenarios.py` | 정상(UTF-8·CP949 14행), 경계(결측 점수 행 제외 카운트·빈 DataFrame), 예외(필수 컬럼 누락 `ValueError`, 중첩 태그 배열) |
| `group_photo_sessions`, `get_available_sessions`, `filter_by_session` | `tests/test_backend.py` | 정상(1일·7일 간격 세션 분할), 경계(날짜 결측 `"날짜 미상"` 분리·단일 날짜), 예외(`session_label` 미존재 시 안전 폴백) |
| `filter_analyses`, `assign_cut_grades`, `summarize_cut_counts`, `summarize_photo_dashboard` | `tests/test_backend.py`, `aggregate_photo_insights/test_photo_analytics.py` | 정상(점수/태그 필터·A/B/보류 집계·월별/태그 차트), 경계(0건 필터 시 컬럼 보존·경계점 `6.0`/`8.0`), 예외(`a_cutoff <= b_cutoff`, `bool`/범위 초과 `ValueError`) |
| `get_best_shots`, `get_c_cut_candidates`, `build_culling_summary` | `tests/test_backend.py` | 정상(상위 3건·보류 행 추출·요약 dict 및 조건부 `culling_criteria` 포함), 경계(빈 DataFrame·보류 0건), 보안(`anonymize_ids=True` 시 `best_shots.id` 익명화 `[15주차 추가]`) |
| `build_genre_criteria_hint`, `format_vision_results_for_csv`, `_render_genre_criteria_panel` | `tests/test_backend.py`, `tests/test_genre_criteria_ui.py` | 정상(장르별 복수 기준+추가 의도 결합·`AppTest` 힌트 전달 및 초기화·CSV 왕복 호환), 경계(빈 입력·미허용 기준 필터링·300자 초과 `custom_hint` 절단·빈 DF CSV) |
| `evaluate_uploaded_photos`, `prepare_photo`, `validate_vlm_response` | `tests/test_backend.py`, `prepare_photo/test_prepare_photo.py`, `validate_vlm_response/validate_vlm_test.py` | 정상(유효 이미지 다건 평가·EXIF 화이트리스트 7종·`safe_exif` 촬영일 fallback·중복 파일명 ID 부여), 경계(0장 빈 입력·손상 이미지 혼재 시 연속 처리), 예외(6장 초과 `ValueError`·GPS 배제·미허용 태그/점수 `ValueError`) |
| `analyze_photo_with_claude`, `generate_culling_report`, `generate_chat_reply`, `llm_client.generate_analysis` | `tests/test_llm_service.py`, `tests/test_llm_client.py` | 정상(Mock 모드·실제 모드 JSON 파싱·`usage` 추출·`max_tokens=4096`), 경계(코드펜스 JSON·`ThinkingBlock` 혼재·장르 기준 단어 태그 환각 정제·선두 assistant 제거·빈 질문), 예외(`RateLimitError`/`APITimeoutError` 3회 재시도 후 전파·`max_tokens` 절단/깨진 JSON·필수 키 누락·잘못된 `risk_level` `ValueError`·키 미설정 `RuntimeError`) |
| 전체 CLI 배치 파이프라인 | `tests/test_integration.py` | 정상 다건, 빈 폴더, 0바이트 손상 이미지, EXIF 결측, 손상+정상 혼재 연속 처리 |

### 5.2 수동 E2E 시나리오 점검표 (15주차 교차 테스트용 — 총 8건)

| 번호 | 시나리오명 | 구체적 입력 | 조작 절차 | 기대 결과 | 확인 |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **E2E-1** | **장르별 선별 기준 + Vision 대표샷 선정 & 탭 2 연동 (정상)** | 실제 JPG/PNG 사진 3장 (세로 사진 포함) | ① 상단 `장르별 선별 기준 설정`에서 인물 `인생샷(정석)`, 음식 `먹음직 클로즈업` 선택 → ② 탭 1에서 사진 3장 업로드 + 촬영 의도 입력 → ③ `AI 대표샷 평가 실행` 클릭 → ④ `이 결과를 출사 묶음 & AI 리포트(탭 2)에 적용` 클릭 | 30초 내 평가 완료, EXIF 회전 보정된 **⭐ 1등 대표샷 카드** + **순위별 비교 3열 갤러리** 표시, 사이드바 토큰 모니터 증가, 탭 2에서 CSV 없이도 동일 결과 즉시 분석 | ☐ |
| **E2E-2** | **출사 묶음 · 대표샷 TOP 3 · AI JSON 리포트 (정상)** | `sample_data/sample_photos.csv` (14행, UTF-8) | ① 탭 2에 업로드 → ② 사이드바 `묶음 기준 간격(일)` 조절 및 특정 출사 묶음 선택 → ③ `LLM 전송 내용 확인` 펼치기 → ④ `✨ AI 대표샷·C컷 정리 리포트 생성` 클릭 → ⑤ `C컷 정리 후보 CSV 다운로드` 클릭 | 6열 KPI 일치(`A+B+C=총 사진 수`), 전송 요약에 익명화 ID·집계 수치(`culling_criteria` 포함)만 표시, 30초 내 JSON 리포트 5요소 렌더링, `c_cut_candidates.csv` 정상 다운로드 | ☐ |
| **E2E-3** | **CP949 인코딩 폴백 & 12주차 피드백 반영 확인** | `sample_data/sample_photos_cp949.csv` | ① 탭 2에 업로드 → ② 사이드바 `감성 태그 선택`(`pills`)에서 `"건축도시"` 1클릭 → ③ `감성 태그 의미 가이드` 펼치기 → ④ A컷 기준을 `5.0`, B컷 기준을 `6.0`으로 역전 조작 | CP949 `st.warning` 배너 표시 및 한글 깨짐 없이 정상 집계(`14장`, `7.66점`), `"건축도시"` 선택 시 `3장`·`7.83점` 즉시 갱신 및 태그 의미 표시, A≤B 역전 시 경고 후 기본값(`8.0/6.0`) 안전 적용 | ☐ |
| **E2E-4** | **필수 컬럼 누락 CSV 방어 (오입력)** | `sample_data/sample_photos_broken.csv` (`final_score` 누락) | ① 탭 2에 업로드 | 앱 크래시·스택 트레이스 없이 `st.error("필수 컬럼이 없습니다: final_score...")` 출력 후 탭 2만 중단(탭 1·3은 정상 유지) | ☐ |
| **E2E-5** | **빈 CSV(0행) & 5장 초과 업로드 방어 (경계/오입력)** | 헤더만 있는 0행 CSV / 사진 파일 6장 | ① 탭 2에 0행 CSV 업로드 → ② 탭 1에 사진 6장 동시 선택 | ① 탭 2에서 `st.warning("유효한 점수 데이터가 없습니다")` 표시 및 리포트 버튼 미노출 ② 탭 1에서 `st.warning("한 번에 최대 5장까지 평가할 수 있습니다")` 출력 및 API 미호출 | ☐ |
| **E2E-6** | **네트워크 차단 / API 오류 방어 & 재시도 (예외)** | `sample_photos.csv` 업로드 완료 상태 | ① 네트워크 차단(비행기 모드) 또는 잘못된 키 설정 → ② `AI 대표샷·C컷 정리 리포트 생성` 클릭 → ③ 오류 확인 후 네트워크 복구 → ④ `다시 시도 (AI 리포트)` 클릭 | 스택 트레이스·API 키 미노출, `st.error`로 연결/인증 오류 안내 및 `[다시 시도]` 버튼 노출, 복구 후 재시도 클릭 시 정상 리포트 렌더링 | ☐ |
| **E2E-7** | **Rerun 시 `session_state` 결과 유지** | E2E-2 리포트 생성 완료 상태 | ① 탭 3(`AI Culling Q&A`)으로 이동해 질문 1회 입력 → ② 다시 탭 2로 복귀 | 탭 전환 및 Rerun이 발생해도 기존 `prepared_df`와 생성된 `culling_report`가 API 재호출 없이 그대로 유지됨 | ☐ |
| **E2E-8** | **손상 이미지 혼재 업로드 & 챗봇 맥락 연동** | 정상 JPG 2장 + 0바이트 `.jpg` 1장 | ① 탭 1에 3장 함께 업로드 후 평가 실행 → ② 탭 3에서 `"보류 사진 정리 기준 알려줘"` 입력 | 손상 파일 1건만 `st.warning`으로 제외되고 나머지 2장은 정상 평가 완료; 탭 3에서 현재 묶음 맥락을 인용한 Claude 답변 출력 | ☐ |

---

## 부록

### 부록 A. 15주차 역할 분담표 (Must 단위) · PR 규칙 · Plan B

> 수직 분할(UI/백엔드 분리) 대신 **Must 기능·검증 단위**로 소유하고 모듈 경계에서 교차 리뷰하는 구조를 따른다.  
> **15주차 PR 규칙**: `main` 직접 커밋 금지 → 기능 브랜치 → PR 본문에 프롬프트 이력(`ai_log/15주차_<이름>.md`) 링크 포함 → 타 팀원 1인 이상 리뷰 승인 후 병합.

| 담당자 | 담당 영역 | 주요 작업 범위 | 교차 리뷰 담당 |
| :---: | :--- | :--- | :---: |
| **박상현** | **Must 1 실사진·가이드 정합성 검증** | 다양한 장르 실사진(인물·풍경·음식·반려동물·기록) 기준 `build_genre_criteria_hint()` 및 Vision 점수 변별력 점검, 경계 테스트 보완 | 하정윤 |
| **하정윤** | **Must 1·2·3 캐싱 · 맥락 연동 · UI/LLM 안정화** | Prompt Caching(`cache_control`) 검토·반영, 탭 1→탭 3 챗봇 맥락 fallback, `app.py`·`llm_service.py` LIVE API 안정화 및 최종 설계 문서·발표 자료 동기화 | 김도혁 |
| **김도혁** | **Must 2 보안 보완 · 코드 정리 · 배포** | `build_culling_summary()` `anonymize_ids=True` PII 마스킹 보완, 미사용 `validate_vlm.py` 및 구 테스트 정리, Streamlit Cloud 최종 재배포 및 보안 체크리스트 최종 마킹 | 박상현 |
| **류시향** | **Must 3 (챗봇·예외 경로 검증) & 자동 테스트 통합** | `pytest` 전체 일괄 구동(모의 응답 기반), 빈 CSV·네트워크 차단·손상 이미지 예외 경로 검증 및 `tests/pytest_week15_log.txt` 확보 | 신비 |
| **신비** | **E2E 교차 테스트 총괄 & 최종 발표 증적** | 5.2절 E2E-1~8 실전 완주 검증, 타 팀 상호 교차 테스트 진행 및 결함 추적, 16주차 발표용 7주·14주 설계 비교 및 토큰 리포트 정리 | 류시향 |

#### Plan B (팀 결원 · 일정 지연 · API 한도 소진 시 축소 계획)
1. **장르별 기준 추가 고도화 지연 시**: 14주차에 이미 `main` 병합 완료된 `GENRE_CRITERIA_OPTIONS` + `build_genre_criteria_hint()` + `Should 1` 연동을 그대로 동결해 동작 앱의 안정성을 100% 보존한다.
2. **Claude API 한도 소진 / 장애 시**: 개발·반복 테스트는 전량 `USE_MOCK=true` 모의 응답 pytest로 수행하고, 16주차 발표 직전 리허설 1회 + 본 시연분 토큰만 보존한다. 비상 시 13·15주차 `USE_MOCK=false` 라이브 녹화 백업 영상으로 대체 시연한다.

### 부록 B. 보안 체크리스트 반영 확인 (5주차 S1~S10 · 13주차 9항목 연동)

- 기준 문서: [SECURITY_CHECKLIST.md](../SECURITY_CHECKLIST.md) (13주차 `4cc8f41` 점검 완료)
- **설계 반영 완료 항목**:
  - **API 키 분리 관리**: `.env`, `.env.*`, `.streamlit/secrets.toml`, `secrets.toml` `.gitignore` 등록 및 `git log --all --full-history -- "**.env*" "**secrets.toml*"` 이력 0건 확인([docs/screenshots_w13/security_git_history.png](screenshots_w13/security_git_history.png)).
  - **PII 전처리 격리**: `prepare_photo()`가 EXIF 화이트리스트 7종만 추출하고 GPS·기기 시리얼·아티스트 IFD 배제.
  - **프롬프트 인젝션 방어**: `prompts/photo_analysis_prompt.txt` 및 `llm_service.py`에서 `hint`와 `<데이터>`를 지시문이 아닌 참고 데이터로 격리([docs/screenshots_w13/security_prompt_injection.png](screenshots_w13/security_prompt_injection.png)).
  - **예외·비용 방어**: UI `_api_error_message()`로 스택 트레이스·키 미노출, Vision 1회 최대 5장 상한 가드 및 세션 토큰 모니터 적용.
- **15주차 보완 확정 항목 (13주차 감사 #5 연계)**:
  - 13주차 감사에서 확인된 `best_shots.id` 내 가상 이름 노출 가능성을 차단하기 위해, 15주차 `build_culling_summary(..., anonymize_ids=True)` 기본값으로 LLM 전송 전 ID를 `"photo_#1"` 형태로 익명화한다.

### 부록 C. 14주차 발표·리뷰 Sign-off 보완 사항 반영 내역 & 변경 이력

> *현재 상태: 14주차 중간 리뷰 발표 진행 완료 (`2026-12-03`) 및 14주차 최종 설계 마감 보완(`v2.2`, `2026-12-08`) 반영 완료.*

- **발표 / 리뷰 일시 · 판정**: `2026-12-03` 14주차 중간 리뷰 발표 완료 *(세부 조건부 보완 사항 확인 시 아래 표에 추가 기입)*

| 버전 | 일자 | 변경 / Sign-off 보완 항목 | 반영 위치 (장·절) | 반영 커밋 해시 |
| :---: | :---: | :--- | :--- | :---: |
| **v2.0** | 2026-12-01 | 7주차 V1 및 13주차 실구현(`87c48dc`) 기반 최종 상세 설계 문서 초안 작성 (Scope Lock 반영) | 전 장 | *(미추적 초안)* |
| **v2.1** | 2026-12-03 | 14주차 발표 완료 후 방향 A 기준 코드-문서 1차 동기화: 선반영된 장르별 선별 기준 UI(`build_genre_criteria_hint`), `Should 1` 원클릭 연동(`format_vision_results_for_csv`), EXIF 보정·비교 갤러리·`_sanitize_vision_payload()`·`max_tokens=4096` 반영, 7주차 V1 원본([설계문서_V1_최종완성본.md](설계문서_V1_최종완성본.md)) 보관·비교 표 보완 및 역할 분담 현행화 | 전 장 | `b7c2c9e`, `ac1d4b6` |
| **v2.3** | 2026-12-19 | Vision Prompt Caching(`cache_control: ephemeral`) 및 캐시 토큰 추적(`cache_creation_input_tokens`, `cache_read_input_tokens`), `v7_hint_boost`·`1568px`·`effort=low` 실구현 반영 | 1.3절, 3.1절, 부록 C | `823b61c`, `9cd4092` |

### 부록 D. 14주차 제출 전 자가 점검 체크리스트 (강의노트 4.3절 기준)

| 번호 | 확인 항목 | 확인 |
| :---: | :--- | :---: |
| 1 | 스코프 락 선언문: Must 3개 이내 + 제거 목록과 근거 (3대 기준 명시) | ☑ |
| 2 | V1 대비 변경 이력 표 포함 | ☑ |
| 3 | 모듈 분해도가 실제 GitHub 저장소 구조와 일치 (불일치 정리 계획 포함) | ☑ |
| 4 | Must 기능의 전 함수 명세 (예외·경계 동작 포함) | ☑ |
| 5 | LLM 함수의 JSON 스키마 계약과 방어 동작 명시 | ☑ |
| 6 | 플로우차트에 예외 경로 분기 표현 (`session_state` 병기) | ☑ |
| 7 | 함수 명세 ↔ 테스트 케이스 매핑표 | ☑ |
| 8 | E2E 시나리오 5건 이상 (8건, 입력·조작·기대 결과 구체 기술) | ☑ |
| 9 | 15주차 역할 분담표(기능 단위)와 Plan B | ☑ |
| 10 | 발표/리뷰 보완 사항 반영 내역 (v2.1 초안 기록 완료, 추가 피드백 시 갱신) | ☑ |
| 11 | `docs/` 폴더 커밋 및 저장소 링크 LMS 제출 | ☐ |
