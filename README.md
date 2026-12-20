# 사진 평가 AI (아트서강) — Photo Culling AI

> **AI 오케스트레이션 스튜디오 최종 MVP** · 장르별 선별 기준 기반 Vision 대표샷 평가 · 출사/여행 묶음 리포트 · 맥락 연동 Q&A · **누적 924회 실 API 벤치마크 (`v8_4_universal`) & Vision Prompt Caching 적용**

- **공식 배포 URL (Streamlit Community Cloud)**: https://photo-grader.streamlit.app/
- **발표 자료**: [16주차 최종 발표 슬라이드 (HTML)](docs/week16_presentation.html)
- **이전 주차 README 원본 보관 (9~13주차)**: [README_old.md](README_old.md)

---

## 주요 기능 (3개 탭 워크플로우)

1. **탭 1 · 사진 평가 (Vision 대표샷)**
   - 장르별 선별 기준과 촬영 의도(`hint`)를 반영해 업로드한 사진(1회 최대 5장)을 채점하고 **1등 대표샷 카드·순위별 비교 갤러리**로 표시
   - `subject_summary`(피사체 1줄 요약) · `score_reason`(판정 근거 1줄) · 세부 점수(구도·빛·색·기술) · 6대 범주 29종 감성 태그 제공
   - EXIF 회전 보정(`exif_transpose`), **GPS·시리얼 제거 EXIF 7종**만 추출, `1568px` 자동 리사이즈
   - **원클릭 탭 2 연동**: CSV 없이 탭 1 평가 결과를 바로 대시보드 & 리포트로 전달
2. **탭 2 · 결과 보기 (대시보드 & AI 리포트)**
   - CSV 업로드(UTF-8 실패 시 `seek(0)` 후 CP949 자동 복구), 필수 컬럼 누락/오류 시 Traceback 없이 안전 중단
   - 날짜 간격 기반 **출사·여행 묶음(세션)** 자동 그룹핑, 최소 점수·태그·묶음 필터
   - 추천 **대표샷 TOP 3**, **C컷 정리 후보** 및 CSV 다운로드, 월별 평균 점수 추이·상위 감성 태그 차트
   - PII 제외 요약만 전달해 **출사 묶음 AI 정리 리포트** 생성 + `AI에 전달되는 요약 데이터 확인` 미리보기
3. **탭 3 · 결과 Q&A (평가 요약 기반 AI Culling Q&A)**
   - 앞 탭의 익명화된 평가 **요약 데이터**(집계·등급·태그·대표샷 TOP 3·C컷 샘플) 해석과 사진 선별·촬영 팁 Q&A 전용
   - 추천 질문 버튼, 주제 가드레일·인젝션 방어 적용 (원본 이미지·전체 개별 사진/파일명·**앱 기능/사용법 안내**는 범위 외로 명시)

---

## 실행 방법 및 환경 설정

### 1. 로컬 실행

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

- macOS/Linux는 `source .venv/bin/activate` 사용
- 루트 `.env` 파일 예시 (Git 커밋 금지):

```dotenv
ANTHROPIC_API_KEY=<발급받은_API_키>
USE_MOCK=false
LLM_MODEL=claude-haiku-5-5
```

- `USE_MOCK=true`로 두면 API 키 없이 Mock 모드로 모든 UI 흐름을 테스트할 수 있습니다.
- 코드 기본값(`DEFAULT_MODEL`)은 `claude-haiku-4-5`이며, `LLM_MODEL=claude-haiku-5-5` 설정 시 `output_config={"effort": "low"}` 적응형 추론 최적화가 활성화됩니다.

### 2. Streamlit Community Cloud 배포 설정

**Settings → Secrets**에 아래 TOML 항목을 등록합니다.

```toml
ANTHROPIC_API_KEY = "<발급받은_API_키>"
USE_MOCK = "false"
LLM_MODEL = "claude-haiku-5-5"
```

설정 조회 우선순위: **OS 환경 변수 → Streamlit `st.secrets` → 로컬 `.env` → 기본값**

### 3. 샘플 데이터 & 테스트

| 샘플 파일 | 용도 / 기대 동작 |
|---|---|
| [sample_photos.csv](sample_data/sample_photos.csv) | UTF-8 정상 CSV (14장, 평균 7.66점, 유효 촬영일 12건) |
| [sample_photos_100.csv](sample_data/sample_photos_100.csv) | UTF-8 출사 묶음 시연용 CSV (100장, 평균 6.79점, A 28 / B 43 / C 29, 날짜 미상 5건) |
| [sample_photos_cp949.csv](sample_data/sample_photos_cp949.csv) | CP949 인코딩 자동 복구 검증 (정상 CSV와 동일 결과) |
| [sample_photos_broken.csv](sample_data/sample_photos_broken.csv) | 필수 컬럼(`final_score`) 누락 시 안전 중단 검증 |
| [sample_photos_pii_test.csv](sample_data/sample_photos_pii_test.csv) | PII 미전송 점검용 합성 샘플 |

```powershell
# 전체 테스트 수집 확인 (301 tests collected)
python -m pytest --collect-only -q -o addopts=""

# 전체 테스트 실행
python -m pytest -q -o addopts=""
```

- 기존 `addopts` 옵션을 비워 모듈 단위 테스트와 통합 테스트를 함께 수집합니다.

---

## 시스템 아키텍처

```text
app.py (Streamlit UI · Light Studio 테마)
  │  업로드 검증(최대 5장 / UTF-8→CP949), 탭·필터·상태·썸네일·토큰 모니터
  │  ※ pandas 데이터 가공 코드 없음
  ▼
backend.py (비즈니스 로직 · 어댑터 계층)
  │  컬럼 검증, 태그 파싱, 출사 묶기, A/B/C 등급 판정, KPI/차트/요약 구성
  │  ※ Streamlit 의존성 없음
  ▼
llm_service.py / Core Pipeline
  ├─ prepare_photo/             이미지 전처리, EXIF 화이트리스트 7종, 1568px 리사이즈
  ├─ analyze_with_gemini/       VLM 요청 구성 및 Mock/Real 전환 래퍼
  ├─ validate_vlm_response/     응답 JSON·점수·태그·선택 텍스트 검증
  ├─ clean_analysis_dataframe/  점수 클리핑, 날짜 정규화
  ├─ aggregate_photo_insights/  건수·월별 추이·상/하위 태그 집계
  └─ llm_service.py             Claude API 연동, Prompt Caching, effort="low", 2중 정제
```

### session_state를 사용하는 이유

필터·탭·질문을 조작할 때마다 Streamlit이 스크립트를 다시 실행하므로, 정제된 DataFrame과 평가 결과를 `st.session_state`(`prepared_df`, `uploaded_file_sig`, 탭 1 Vision 평가 결과, 리포트·대화 상태 등)에 보관해 같은 업로드를 반복 파싱하거나 불필요한 LLM API를 재호출하지 않습니다. `uploaded_file_sig`에 파일 ID·이름·크기를 저장해 파일 교체를 판별하고, 교체·업로드 해제·오류 시 관련 상태를 초기화합니다. 전체 흐름도는 [session_state_flow.md](docs/session_state_flow.md) / [session_state_flow.png](docs/session_state_flow.png)를 참고하세요.

---

## 한눈에 보는 핵심 성과

### 사물·전시 19장 · `V1/V2 → V7` 개선 요약

| 지표 | 이전 (`v1_basic` / `v2_current`) | `V7` 스윗스팟 (`v7_hint_boost` · `1568px` · `effort=low`) |
|---|---:|---:|
| **1차 스키마 통과율 / 환각 태그** | `0%` / **335개** (`v1`) → `100%` / `0개` (`v2`) | **`100%` / `0개`** |
| **A−C 점수 격차 (사물·전시 19장)** | `+1.00` (`v1`) / `+0.97` (`v2`, C컷 재현율 0%) | **`+2.30`** *(2.4배 확대)* |
| **A>C 순위 정확도** | `98%` (`v1`) | **`100%` (49/49쌍)** |
| **평균 지연시간 / 입력·출력 토큰** | `7.15s` / `6,431` · `1,461 tok` (`3072px` 기본) | **`4.13s (-42%)`** / **`3,939 (-39%)` · `757 (-48%)`** |
| **19장 평가 비용 (`Haiku 5.5`)** | `$0.2080` (동일 조건 `Sonnet 5.5`) | **`$0.0147` (장당 약 1.1원, 1/14 비용)** |

### 최종 앱 반영본 `v8_4_universal` 실서비스 원문 비교 (Phase 18 · `1568px` · Prompt Cache)

| 데이터셋 | 모델 | A−C 격차 | A>C 순위 | C컷 재현율 | 지연(s) | 비용 (1장당) |
|---|---|---:|---:|---:|---:|---:|
| `인물 20` | `Haiku 5.5` (`effort=low`) | `+2.76` | **`100%`** | `62.5%` | `5.78` | **`$0.0175`** (~1.2원) |
| `인물 20` | **`Sonnet 5.5`** | **`+3.65`** | **`100%`** | **`87.5%`** | **`3.51`** | `$0.1770` (~12.4원) |
| `사물·전시 19` | **`Haiku 5.5`** (`effort=low`) | **`+1.61`** | **`94.9%`** | **`28.6%`** *(보호 설계)* | `7.10` | **`$0.0194`** (~1.4원) |
| `사물·전시 19` | `Sonnet 5.5` | `+0.79` | `85.7%` | `0.0%` | **`3.81`** | `$0.1774` (~13.1원) |

- **실측 규모**: 1차(V1~V7) **379회(`$1.3958`)** + 2차(V7.1~V8.5) **506회(`$0.4364`)** + 3차(Phase 18, `v8_4_universal` `Sonnet 5.5` 1:1 비교) **39회(`$0.3544`)** = **누적 924회, 총 `$2.1865`**. 현재 앱(`llm_service.py`)에는 **`v8_4_universal`** 프롬프트(PR #66)가 반영되어 있으며, 기본 모드(`hint=""`)에서는 전시·서코·거리 배경을 보호하고 `hint` 입력 시 감점·보호 방향을 전환합니다 → [최종 벤치마크 리포트](docs/vision_benchmark_report.md)
- **모델 전략**: 배경 잡동사니·유리반사·역광 플레어와 가성비는 `Haiku 5.5` 우세(캐시 기준 비용 약 **1/9~1/10**), 인물 모션 블러·속도는 `Sonnet 5.5` 우세 → **"기본 Haiku · 정밀 모드 Sonnet"** 2단 하이브리드 라우팅 제안
- **Prompt Caching**: Vision 시스템 프롬프트(29종 어휘 계약 포함)에 `cache_control: ephemeral` 적용 및 `cache_creation_input_tokens` / `cache_read_input_tokens` 추적 구현

---

## 보안 및 AI 통제 요약

- **PII 차단**: `prepare_photo()`가 GPS·기기 시리얼 등을 제외한 EXIF 7종만 추출하며, 탭 2 AI 리포트에는 집계 요약과 익명화된 `best_shots.id`(`photo_#1~#3`, PR #64 완료)만 전송(`AI에 전달되는 요약 데이터 확인` UI로 검증 가능)
- **프롬프트 인젝션 및 출력 검증**: 사용자 촬영 의도(`hint`)와 요약을 JSON 데이터로 격리하고, `ThinkingBlock`·코드펜스 제거, `stop_reason == "max_tokens"` 절단 감지, `_sanitize_vision_payload()`(29종 외 태그 제거·최대 2개 제한), `validate_vlm_response()` 재검증을 2중 적용. 구버전 `validate_vlm.py`는 PR #64에서 제거 완료
- **시크릿 관리**: `.env` 및 API 키는 `.gitignore`로 제외, Git 추적/커밋 이력 0건 → [SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md)
- **남은 개선 과제**: 대량 배치 비동기 Batch API(1,000장 규모), Haiku→Sonnet 2단 자동 라우팅, 로컬 RAW/XMP 연동

---

## 주요 문서 및 저장소 구조

### 1. 15주차 최종 제출 · 검증 증빙
| 문서 | 설명 |
|---|---|
| [15주차_체크리스트.md](15주차_체크리스트.md) | 15주차 제출물·팀원별 Task·최종 점검 요약 |
| [docs/week15_report.md](docs/week15_report.md) | 배포 스모크 테스트 · E2E 9건 실행 기록 · 토큰 실측 · 재확인 결과 |
| [docs/week15/CROSS_TEST_W15.md](docs/week15/CROSS_TEST_W15.md) | 교차 테스트 이슈 20건(`#13`, `#40`~`#58` 전원 Closed) 및 조치 내역 |
| [SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md) | 최종 보안 체크리스트 마킹본 (15주차 8/8 완료 · Git 이력 검사) |
| [docs/week15/SECURITY_CHECKLIST_W15.md](docs/week15/SECURITY_CHECKLIST_W15.md) | 15주차 1차 보안 점검 상세 ([Git 이력 검사 원기록](docs/week15/evidence/SECURITY_HISTORY_W15.md)) |
| [docs/week15/VERIFICATION_W15.md](docs/week15/VERIFICATION_W15.md) | 15주차 1차 통합 검증 원기록 |
| [tests/pytest_week15_log.txt](tests/pytest_week15_log.txt) | `pytest` 전체 통과 원본 로그 ([296건 캡처](docs/screenshots_w15/pytest_week15_pass.png) · [301건 재확인 캡처](docs/screenshots_w15/pytest_week15_301_recheck.png)) |
| [FEEDBACK_LOG.md](FEEDBACK_LOG.md) | 주차별 교차 테스트 피드백 및 조치 기록 |

### 2. 16주차 발표 · 벤치마크
| 문서 | 설명 |
|---|---|
| [docs/week16_presentation.html](docs/week16_presentation.html) | 16주차 최종 발표 슬라이드 (14장, `P` 키 발표 노트 지원) |
| [docs/vision_benchmark_report.md](docs/vision_benchmark_report.md) | 누적 924회 실 API 벤치마크 최종 리포트 (1차 379 + 2차 506 + Phase 18 39) |
| [scripts/benchmark_vision.py](scripts/benchmark_vision.py) | Vision 모델·프롬프트 벤치마크 스크립트 ([원본 로그](scripts/benchmark_results/)) |

### 3. 설계 · 아키텍처 · 계약
| 문서 | 설명 |
|---|---|
| [docs/final_design_spec.md](docs/final_design_spec.md) | 최종 상세 설계 문서 |
| [docs/schema.md](docs/schema.md) | 모듈 간 입출력 데이터 계약 |
| [docs/session_state_flow.md](docs/session_state_flow.md) | `st.session_state` 상태 흐름 ([다이어그램 PNG](docs/session_state_flow.png)) |
| [prompts/README.md](prompts/README.md) | 프롬프트 템플릿 안내 |

### 4. AI 협업 기록 (`ai_log/`)
- **15주차 개인 기록**: [김도혁](ai_log/15주차_김도혁.md) · [류시향](ai_log/15주차_류시향.md) · [박상현](ai_log/15주차_박상현.md) · [신비](ai_log/15주차_신비.md) · [하정윤](ai_log/15주차_하정윤.md)
- **전체 폴더**: [ai_log/](ai_log/) *(10~16주차 아카이브)*

---

## 팀원 및 역할 (아트서강)

| 팀원 | 핵심 담당 영역 |
|---|---|
| **하정윤** | LLM 어댑터·장르별 선별 기준 UI·15주차 리디자인·AI 통제/벤치마크 |
| **류시향** | `prepare_photo` 전처리·출사 세션 묶기·탭 1→2 Vision 브릿지 |
| **신비** | `validate_vlm_response` 응답 검증·3탭 E2E UI·오류 UX |
| **박상현** | `clean_analysis_dataframe` 정제·LIVE 검증·토큰 리포트 |
| **김도혁** | Streamlit Cloud 배포·Secrets 관리·보안 감사 |

---

## 이전 주차 기록

- **주차별 체크리스트**: [9주차](9주차_체크리스트.md) · [10주차](10주차_체크리스트.md) · [11주차](11주차_체크리스트.md) · [12주차](12주차_체크리스트.md) · [13주차](13주차_체크리스트.md) · [15주차](15주차_체크리스트.md)
- **이전 주차 리포트 · 발표자료**: [10주차 Task 5](docs/week10_task5.md) · [11주차 검증](docs/week11_verification.md) · [13주차 리포트](docs/week13_report.md) · [14주차 변경 정리](docs/week14_post_week13_changes.md) · [14주차 발표 HTML](docs/week14_presentation.html) · [설계문서 V1](docs/설계문서_V1_최종완성본.md)
- **모듈별 보안 점검표 · README**: [prepare_photo](prepare_photo/SECURITY_CHECKLIST.md) · [analyze_with_gemini](analyze_with_gemini/SECURITY_CHECKLIST.md) · [validate_vlm_response](validate_vlm_response/security_checklist.md) · [clean_analysis_dataframe (README](clean_analysis_dataframe/README.md) / [보안)](clean_analysis_dataframe/SECURITY_CHECKLIST.md) · [aggregate_photo_insights](aggregate_photo_insights/SECURITY_CHECKLIST.md)
- **9~13주차 원본 README (CLI 파이프라인 및 구버전 실행 안내)**: [README_old.md](README_old.md)
