# 13주차 과제 이후 단독 수정 내역 및 브랜치 정리

> **기준 시점**: 13주차 제출 완료 (`main` `c482fa6` PR #34 병합 / `6c17464` 13주차 체크리스트 커밋, 2026-12-01)  
> **정리 대상 범위**: `6c17464` 이후 ~ `main` `59864b6` (`HEAD`, 2026-12-02 22:39 ~ 2026-12-03 10:45)  
> **작성/수정자**: `hongjung37` (GitHub 웹 커밋 계정 `dldl2_` 포함)

---

## 1. 한눈에 보는 요약

14주차 중간 리뷰 발표 및 라이브 시연 품질 확보를 위해, 13주차 과제 완료 이후 `main` 기준 **총 7개의 작업 커밋(병합 커밋 2건 포함 총 9개 커밋)** 을 단독으로 반영했습니다.

- **핵심 기능 선반영**: 14주차 Scope Lock 및 발표안에서 다룬 **장르별 선별 기준 UI/프롬프트 연동**과 **탭 1(Vision) → 탭 2(대시보드) 원클릭 연동·CSV 내보내기**를 구현 및 테스트했습니다.
- **발표 자료 작성**: 9장 구성의 인터랙티브 HTML 발표 슬라이드(`docs/week14_presentation.html`)를 작성했습니다.
- **라이브 시연 안정화**: 실제 사진 업로드 시 발생한 **EXIF 촬영일 누락**, **세로 사진 회전(Orientation) 문제**, **Claude 응답 `max_tokens` 절단 및 태그 환각**을 수정하고, **전체 평가 사진 순위별 비교 갤러리**를 추가했습니다.
- **브랜치 상태**: 작업에 사용된 로컬·원격 브랜치는 **모두 `main`에 병합 완료**(`git branch -a --no-merged main` 0건) 상태입니다.

---

## 2. 커밋 타임라인

| 순서 | 커밋 해시 | 시각 (KST) | 브랜치 / 병합 경로 | 커밋 메시지 |
| :-: | :--- | :--- | :--- | :--- |
| 기준 | `6c17464` | 2026-12-01 22:13 | `main`, `feat/week14-genre-criteria-ui` | `docs: 13주차 제출 체크리스트 작성` |
| 1 | `72408e5` | 2026-12-02 22:39 | `feat/vision-to-dashboard-bridge` | `feat(ui): add Vision CSV export and one-click send to dashboard tab` *(장르별 선별 기준 UI/백엔드 포함)* |
| 2 | `42b8cbf` | 2026-12-02 23:00 | `feat/vision-to-dashboard-bridge` | `test(ui): 장르별 선별 기준 AppTest 통합 테스트 추가` |
| 3 | `d7fbc55` | 2026-12-02 23:00 | `feat/vision-to-dashboard-bridge` | `docs: 14주차 중간 리뷰 발표 슬라이드 추가` |
| - | `20ee940` | 2026-12-02 23:00 | `main` (merge commit) | `merge: 장르별 선별 기준 UI, Vision→대시보드 연동 및 14주차 발표자료 병합` |
| 4 | `5444c1d` | 2026-12-02 23:06 | `main` (GitHub UI 직접 커밋) | `Added Dev Container Folder` |
| 5 | `a9fe7fa` | 2026-12-02 23:23 | `main` (rebase 반영) | `fix(vision): EXIF 촬영일 추출 수정 및 전체 평가 사진 순위별 비교 갤러리 추가` |
| 6 | `7b400f2` | 2026-12-02 23:39 | `origin/fix/exif-preview-orientation` → **PR #35** (`453c705`) | `fix(ui): EXIF Orientation 회전 보정을 대표샷 미리보기에 적용` |
| 7 | `59864b6` | 2026-12-03 10:45 | `main` (rebase 반영, `HEAD`) | `fix(llm): increase Claude max_tokens to 4096 and harden Vision JSON validation` |

---

## 3. 수정 내용 상세 정리

### 3.1 장르별 선별 기준 설정 UI 및 프롬프트·요약 연동 (`72408e5`, `42b8cbf`)
> 교수님 피드백(*"의도 파악 질문 기반 선별"*) 및 혼합 앨범(인물·풍경·음식·반려동물·기록) 대응 설계를 실제 앱에 구현

- **`backend.py`**
  - `GENRE_CRITERIA_OPTIONS` 상수 정의 (5개 장르별 복수 선택 옵션):
    - `인물`: 인생샷(정석), 인스타 감성, 단체 베스트, 전신/OOTD, 유머/엽사
    - `풍경`: 선명/수평, 분위기/색감, 여행 스냅, 랜드마크
    - `음식`: 먹음직 클로즈업, 전체 테이블, 리뷰/정보용
    - `반려동물`: 아이컨택, 귀여운 찰나
    - `기록/기타`: 글자 선명도, 단순 메모 분리
  - `build_genre_criteria_hint(genre_criteria, custom_hint, max_custom_chars=300)` 추가: 허용 목록 기반 화이트리스트 필터링·중복 제거 후 `[장르별 선별 기준] ...` 및 `[추가 촬영 의도] ...` 문자열 생성
  - `build_culling_summary(..., culling_criteria="")` 확장: 선별 기준이 비어있지 않을 때만 요약 JSON에 `culling_criteria` 필드 포함
- **`app.py`**
  - `GENRE_TAB_LABELS`, `GENRE_WIDGET_KEYS`, `_reset_genre_criteria()`, `_get_selected_genre_criteria()`, `_render_genre_criteria_panel()` 구현
  - 상단 3탭 위 `⚙️ 장르별 선별 기준 설정 (선택 · 혼합 앨범 대응)` expander + 5개 장르 탭 + `st.pills(selection_mode="multi")` + `기준 초기화` 버튼 배치
  - 탭 1에서 `combined_hint = build_genre_criteria_hint(selected_criteria, custom_hint=hint)`를 생성해 Vision 평가 및 `vision_signature`에 반영
  - 탭 2에서 `criteria_summary`를 `build_culling_summary()`와 `report_signature`에 반영해 선별 기준 변경 시 리포트 재생성 유도
- **`tests/test_genre_criteria_ui.py` & `tests/test_backend.py`**
  - Streamlit `AppTest` 통합 테스트(`test_app_renders_genre_criteria_and_passes_hint`) 및 `build_genre_criteria_hint`·`culling_criteria` 단위 테스트 4종 추가

### 3.2 탭 1(Vision) → 탭 2(대시보드) 원클릭 연동 & CSV 내보내기 (`72408e5`)
> 14주차 Scope Lock의 `Should 1` 항목 선반영

- **`backend.py`**
  - `format_vision_results_for_csv(df_eval)` 추가: 탭 1 Vision 평가 결과를 탭 2 `REQUIRED_COLUMNS` (`id`, `final_score`, `captured_at`, `tags`) 호환 형식으로 정규화, `tags` JSON 직렬화 및 중복 `aesthetic_tags` 컬럼 제거
- **`app.py`**
  - `st.session_state.data_source` (`"none"` / `"vision"` / `"csv"`) 상태 추가
  - 탭 1 하단에 `📥 평가 결과 CSV 다운로드`(`vision_eval_results.csv`)와 `📊 이 결과를 출사 묶음 & AI 리포트(탭 2)에 적용` 버튼 추가
  - 탭 2 `_load_csv()`에서 `data_source == "vision"`일 때 CSV 업로드 없이도 연동된 결과를 바로 분석할 수 있도록 지원하고 `연동 해제` 버튼 제공
- **`tests/test_backend.py`**
  - `test_format_vision_results_for_csv_empty_and_roundtrip` 추가 (CSV 직렬화 → 재로드 → `validate_columns`·`prepare_uploaded_dataframe` 왕복 검증)

### 3.3 14주차 중간 리뷰 발표 슬라이드 작성 (`d7fbc55`)
- **`docs/week14_presentation.html`** (1,703줄, 9슬라이드 인터랙티브 HTML 덱)
  1. 표지 (`사진 Culling AI 대시보드 — 진행 경과 · 시연 · Scope Lock`)
  2. 9~13주차 진화 여정 (키보드/클릭 단계별 카드 확대 인터랙션)
  3. UI · 백엔드 · LLM 3계층 아키텍처 및 보안 가드
  4. Streamlit Cloud LIVE 3탭 시연 화면 (`screenshots_w13/` 라이트박스 확대 지원)
  5. 오입력 방어 UX & 13주차 실측 토큰(8,693토큰) 분석
  6. `Claude Haiku 5.5` 예상 운영비 환산 및 Prompt Caching(512 tok 기준, 996 tok system 블록) 절감 전략
  7. 14주차 Scope Lock (`Must 3개` 확정 · `Won't Have 5개` 제거 근거)
  8. 의도 파악 UX 발전안 (`장르별 기준 설정 탭` 클릭 가능한 UI 목업)
  9. 15주차 역할 분담 · 교차 검증 계획 & Q&A

### 3.4 시연 품질 및 EXIF/갤러리 UX 개선 (`a9fe7fa`, `7b400f2` / PR #35)
- **EXIF 촬영일 추출 복구 (`a9fe7fa`, `backend.py`)**: `evaluate_uploaded_photos()`에서 LLM 응답에 `captured_at`이 없는 경우 `prepared["safe_exif"]["captured_at"]`을 fallback으로 추출해 `YYYY-MM-DD` 형식으로 정규화 (`test_evaluate_uploaded_photos_reads_captured_at_from_safe_exif` 추가)
- **전체 평가 사진 순위별 비교 갤러리 (`a9fe7fa`, `app.py`)**: `_match_uploaded_image()` 헬퍼로 분리하고 `ranked = get_best_shots(graded, top_n=len(graded))` 기준으로 2장 이상 평가 시 `🖼️ 전체 평가 사진 순위별 비교` 3열 카드 뷰(순위·등급·점수·미리보기·초점·세부 점수·태그) 렌더링
- **EXIF Orientation 회전 보정 (`7b400f2` → PR #35 `453c705`, `app.py`)**: `PIL.ImageOps.exif_transpose()` 기반 `_orient_preview_image()` 추가, 1등 대표샷 및 순위별 비교 갤러리 미리보기에서 세로 사진이 눕는 현상 해결

### 3.5 LIVE API 안정화 및 Vision JSON 검증 강화 (`59864b6`)
- **`llm_service.py`**
  - `generate_culling_report`, `generate_chat_reply`, `analyze_photo_with_claude` 3경로의 `max_tokens`를 `1024` → **`4096`** 으로 상향 (Thinking 토큰 포함 시 JSON 응답 절단 방지)
  - `analyze_photo_with_claude()`에서 `stop_reason == "max_tokens"`로 JSON이 잘린 경우 명시적 안내 `ValueError` 발생
  - `_sanitize_vision_payload()` 추가: `validate_vlm_response.py`의 `_TAG_VOCABULARY`를 참조하여 미허용 범주/태그(장르 기준 단어 혼입 등)·중복·2개 초과 태그를 정제하고 누락 범주를 `[]`로 보완, `focus_status` 앞뒤 공백 제거
  - Vision 시스템 프롬프트에 `[장르별 선별 기준]` 점수 적극 반영 지시와 허용 어휘 29종 외 태그 생성 금지 가드 추가
- **`app.py`**
  - `vision_errors` 경고 문구에 실제 예외 사유(`error["error"]`)를 함께 노출해 LIVE 디버깅 가시성 확보
- **`tests/test_llm_service.py`**
  - `test_vision_sanitizes_hallucinated_tags_and_guides_genre_criteria`, `test_real_calls_provide_headroom_for_thinking_and_report_truncation` 추가

### 3.6 개발 컨테이너 설정 추가 (`5444c1d`)
- **`.devcontainer/devcontainer.json`**: Python 3.11 Dev Container, `requirements.txt`·`streamlit` 설치 및 8501 포트 포워딩·자동 실행 구성 추가

---

## 4. 브랜치 및 로컬 작업물 현황

### 4.1 13주차 이후 생성/사용된 브랜치
| 브랜치 | 위치 | 가리키는 커밋 | `main` 병합 여부 | 비고 |
| :--- | :--- | :--- | :---: | :--- |
| `main` | 로컬 + `origin` | `59864b6` | 기준 브랜치 | 최신 상태 (`origin/main`과 동기화) |
| `feat/week14-genre-criteria-ui` | 로컬 전용 | `6c17464` | ✅ 포함됨 | 생성 후 커밋 없이 `feat/vision-to-dashboard-bridge`로 전환됨 |
| `feat/vision-to-dashboard-bridge` | 로컬 전용 | `d7fbc55` | ✅ 병합됨 (`20ee940`) | `72408e5`, `42b8cbf`, `d7fbc55` 포함 |
| `origin/fix/exif-preview-orientation` | 원격 전용 | `7b400f2` | ✅ 병합됨 (PR #35 `453c705`) | GitHub PR #35 병합 후 원격 브랜치 잔존 |

### 4.2 과거 주차 잔존 브랜치·스태시·미추적(Untracked) 파일
- **과거 로컬 브랜치**: `feat/week12-app-extension` (`bd1d17d`, 11주차 완료 시점 브랜치 — `main`에 이미 병합됨)
- **과거 원격 브랜치**: `origin/chore/*`, `origin/docs/*`, `origin/feat/*`, `origin/fix/*`, `origin/refactor/*`, `origin/test/*` 다수 — 확인 결과 **`git branch -a --no-merged main` 0건** (모두 `main`에 병합 완료)
- **Git Stash**: `stash@{0}: On main: backup-local-week12-draft-2026-11-24` (12주차 백업 스태시)
- **미추적(Untracked) 로컬 파일** (`git status` 기준):
  - `11주차_TEAM_TASK_GUIDE.md`, `13주차_TEAM_TASK_GUIDE.md` (주차별 팀 과제 가이드)
  - `docs/final_design_spec.md` (14주차 최종 상세 설계 문서 v2.0 초안, 2026-12-01)
  - `scripts/` (`claude_api_check.py`, `hello_claude.ipynb`, `hello_claude.py`)
  - `tests/test_week12_app.py` (2026-11-19 작성 구버전 테스트 초안 — 현재 `backend.py`에서 제거된 `evaluate_uploaded_photo`, `get_ai_coaching_reply`를 import하여 기본 `pytest` 수집 시 `ImportError` 발생)

### 4.3 브랜치 정리 권장 명령어 (필요 시 직접 실행)
> 아래 명령은 정리용 참고 명령어이며, 현재 저장소에서는 브랜치를 삭제하지 않고 그대로 두었습니다.

```bash
# 1. main에 이미 병합된 이번 작업 로컬 브랜치 삭제
git branch -d feat/week14-genre-criteria-ui feat/vision-to-dashboard-bridge

# (선택) 과거 12주차 로컬 브랜치도 함께 정리
git branch -d feat/week12-app-extension

# 2. PR #35로 이미 병합된 원격 브랜치 정리 (원격 반영 시)
git push origin --delete fix/exif-preview-orientation
```

---

## 5. 테스트 검증 현황 및 팀 공유 시 유의사항

1. **자동 테스트 실행 결과 (`2026-12-03` 점검)**
   - 로컬 `.env`에 `USE_MOCK=false`가 설정되어 있으면, `USE_MOCK`을 명시적으로 mock 처리하지 않은 일부 구 테스트(`analyze_with_gemini/test_analyze_with_gemini.py` 3건, `tests/test_backend.py`의 week12 mock 테스트 2건)가 실제 API를 호출해 실패합니다.
   - 미추적 파일 `tests/test_week12_app.py`를 제외하고 `USE_MOCK=true`로 실행 시 **전체 276 passed (13 warnings, 14.45s)** 통과를 확인했습니다.
     ```powershell
     $env:USE_MOCK="true"; .\.venv\Scripts\python.exe -m pytest --ignore=tests/test_week12_app.py -q
     ```
2. **발표 자료 / 설계 문서와 `main` 코드 간 차이 동기화 필요**
   - `docs/week14_presentation.html` 및 미추적 초안 `docs/final_design_spec.md`에는 **"15주차 구현 예정"** 으로 적힌 항목 중 아래 두 가지가 `main`에 이미 선반영되어 있습니다:
     - 장르별 선별 기준 UI 및 프롬프트·요약 연동 (Must 1·2 일부)
     - 탭 1(Vision) 결과 CSV 내보내기 및 탭 2 원클릭 연동 (Should 1)
   - 반면 아래 항목은 아직 **15주차 작업 대상**으로 남아 있습니다:
     - `best_shots.id` 익명화(`anonymize_ids`) 등 보안 감사 #5 보완
     - 장르별 가중치 기반 점수 재계산(`weighted_score`) 여부 확정 및 반영
     - 8대 E2E 시나리오 교차 테스트 및 `pytest` 로그/체크리스트 갱신 (기존 267 → 현재 276 테스트)
3. **미추적 파일 정리 여부 결정**
   - `tests/test_week12_app.py`는 팀원이나 본인이 `pytest`만 단독 실행할 때 컬렉션 에러를 유발하므로 삭제하거나 아카이브 여부를 결정하는 것이 좋습니다.
   - `docs/final_design_spec.md`는 14주차 최종 설계 문서로 커밋할지, 혹은 선반영된 `Should 1`·`Must 1` 상태를 반영해 업데이트 후 커밋할지 확인이 필요합니다.
