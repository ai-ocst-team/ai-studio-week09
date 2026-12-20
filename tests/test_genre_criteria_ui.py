"""장르별 선별 기준 UI(AppTest) 통합 동작 검증."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from PIL import Image
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


class _FakeUploadedImage(io.BytesIO):
    def __init__(self, data: bytes, name: str) -> None:
        super().__init__(data)
        self.name = name
        self.size = len(data)


def _sample_jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), (80, 140, 200)).save(buf, format="JPEG")
    return buf.getvalue()


def test_app_renders_genre_criteria_and_passes_hint(monkeypatch):
    monkeypatch.setenv("USE_MOCK", "true")
    captured_hints: list[str] = []
    fake_img = _FakeUploadedImage(_sample_jpeg_bytes(), "trip.jpg")

    def fake_evaluate(uploaded_items, hint="", max_photos=5):
        captured_hints.append(hint)
        df = pd.DataFrame([
            {
                "id": "trip.jpg",
                "final_score": 8.5,
                "composition_score": 8.5,
                "lighting_score": 8.5,
                "color_score": 8.5,
                "technique_score": 8.5,
                "tags": ["자연풍경"],
                "focus_status": "완벽 칼초점",
            }
        ])
        return df, [], {"input_tokens": 0, "output_tokens": 0, "model": "mock"}

    def fake_uploader(label, *args, **kwargs):
        if kwargs.get("accept_multiple_files"):
            return [fake_img]
        return None

    with patch("streamlit.file_uploader", side_effect=fake_uploader), patch(
        "backend.evaluate_uploaded_photos", side_effect=fake_evaluate
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception
        assert at.session_state["genre_criteria_person"] == []

        at.session_state["genre_criteria_person"] = ["인생샷(정석)", "인스타 감성"]
        at.session_state["genre_criteria_food"] = ["먹음직 클로즈업"]
        at.text_input[0].set_value("제주 여행 첫날").run()
        assert not at.exception

        run_btn = next(b for b in at.button if b.label == "AI 대표샷 평가 실행")
        run_btn.click().run()
        assert not at.exception
        assert len(captured_hints) == 1
        assert "[장르별 선별 기준] 인물: 인생샷(정석), 인스타 감성 | 음식: 먹음직 클로즈업" in captured_hints[0]
        assert "[추가 촬영 의도] 제주 여행 첫날" in captured_hints[0]

        reset_btn = next(b for b in at.button if b.label == "기준 초기화")
        reset_btn.click().run()
        assert not at.exception
        assert at.session_state["genre_criteria_person"] == []
        assert at.session_state["genre_criteria_food"] == []


def test_tab1_vision_fallback_reaches_chat_context_and_preserves_history(monkeypatch):
    """#57 탭 1→탭 3 fallback 맥락 전달 및 #54 맥락 변경 시 대화 보존 확인."""
    monkeypatch.setenv("USE_MOCK", "true")
    captured_contexts: list[dict | None] = []
    fake_img = _FakeUploadedImage(_sample_jpeg_bytes(), "trip.jpg")

    def fake_evaluate(uploaded_items, hint="", max_photos=5):
        df = pd.DataFrame([
            {
                "id": "trip.jpg",
                "filename": "trip.jpg",
                "final_score": 8.6,
                "composition_score": 9.0,
                "lighting_score": 8.5,
                "color_score": 8.2,
                "technique_score": 8.7,
                "tags": ["자연풍경"],
                "focus_status": "완벽 칼초점",
                "captured_at": "2026-12-01",
            }
        ])
        return df, [], {"input_tokens": 0, "output_tokens": 0, "model": "mock"}

    def fake_reply(messages, summary_context=None):
        captured_contexts.append(summary_context)
        return "테스트 답변", {"input_tokens": 0, "output_tokens": 0, "model": "mock"}

    def fake_uploader(label, *args, **kwargs):
        if kwargs.get("accept_multiple_files"):
            return [fake_img]
        return None

    with patch("streamlit.file_uploader", side_effect=fake_uploader), patch(
        "backend.evaluate_uploaded_photos", side_effect=fake_evaluate
    ), patch("backend.request_ai_reply", side_effect=fake_reply):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception

        run_btn = next(b for b in at.button if b.label == "AI 대표샷 평가 실행")
        run_btn.click().run()
        assert not at.exception

        # 탭 2 적용 버튼 없이 바로 탭 3 추천 질문 클릭 → fallback 맥락이 전달되어야 함
        starter_btn = next(b for b in at.button if b.label == "A컷 대표샷이 선정된 이유는?")
        starter_btn.click().run()
        assert not at.exception
        assert len(captured_contexts) == 1
        assert captured_contexts[0] is not None
        assert captured_contexts[0]["session_label"] == "사진 평가(Vision) 결과"
        assert captured_contexts[0]["total_photos"] == 1

        # 맥락(장르 기준) 변경 시 기존 대화가 바로 사라지지 않고 경고 상태로 유지되어야 함
        at.session_state["genre_criteria_person"] = ["인생샷(정석)"]
        at.run()
        assert not at.exception
        assert len(at.session_state["messages"]) >= 3
        assert at.session_state["chat_context_changed"] is True


def test_representative_shot_filter_and_display_table_helpers():
    """#40 C컷 중복 제외 및 #43 한글 컬럼 매핑/중복 열 제거 검증."""
    import app as photo_app

    df_all_hold = pd.DataFrame([
        {
            "id": "chart.png",
            "filename": "chart.png",
            "final_score": 2.5,
            "composition_score": 3.0,
            "lighting_score": 4.0,
            "color_score": 3.5,
            "technique_score": 2.0,
            "tags": ["단순기록"],
            "focus_status": "판별 불가",
            "cut_grade": "보류",
        }
    ])
    assert photo_app._filter_representative_shots(df_all_hold, top_n=3).empty

    reason = photo_app._build_best_shot_reason(df_all_hold.iloc[0], total_count=1, criteria_summary="")
    assert "C컷(보류)" in reason
    assert "빛(4.0점)" in reason
    assert "기술(2.0점)" in reason

    df_mixed = pd.concat([
        df_all_hold,
        pd.DataFrame([{
            "id": "good.jpg",
            "filename": "good.jpg",
            "final_score": 8.4,
            "composition_score": 8.5,
            "lighting_score": 8.0,
            "color_score": 8.2,
            "technique_score": 8.8,
            "tags": ["자연풍경"],
            "focus_status": "완벽 칼초점",
            "cut_grade": "A컷",
        }]),
    ], ignore_index=True)
    reps = photo_app._filter_representative_shots(df_mixed, top_n=3)
    assert list(reps["id"]) == ["good.jpg"]

    view = photo_app._format_table_for_display(df_mixed)
    assert "파일명" not in view.columns  # id와 동일한 중복 filename 제거
    assert "점수" in view.columns
    assert "등급" in view.columns
    assert "C컷(보류)" in view["등급"].tolist()


def test_tab1_to_tab2_thumbnails_link_render_and_clear(monkeypatch):
    """탭 1→탭 2 연동 시 썸네일 생성/표시/연동 해제 및 RGBA 변환 검증."""
    import app as photo_app

    monkeypatch.setenv("USE_MOCK", "true")

    # RGBA PNG도 오류 없이 JPEG data URL로 변환되는지 확인
    rgba_buf = io.BytesIO()
    Image.new("RGBA", (320, 180), (20, 120, 220, 200)).save(rgba_buf, format="PNG")
    data_url = photo_app._make_thumbnail_data_url(rgba_buf.getvalue(), max_side=120)
    assert data_url is not None and data_url.startswith("data:image/jpeg;base64,")

    img_a = _FakeUploadedImage(_sample_jpeg_bytes(), "a_shot.jpg")
    img_c = _FakeUploadedImage(rgba_buf.getvalue(), "c_shot.png")

    def fake_evaluate(uploaded_items, hint="", max_photos=5):
        df = pd.DataFrame([
            {
                "id": "a_shot.jpg",
                "filename": "a_shot.jpg",
                "final_score": 8.8,
                "composition_score": 9.0,
                "lighting_score": 8.5,
                "color_score": 8.8,
                "technique_score": 8.9,
                "tags": ["자연풍경"],
                "focus_status": "완벽 칼초점",
                "captured_at": "2026-12-05",
            },
            {
                "id": "c_shot.png",
                "filename": "c_shot.png",
                "final_score": 4.2,
                "composition_score": 4.0,
                "lighting_score": 4.5,
                "color_score": 4.2,
                "technique_score": 4.0,
                "tags": ["단순기록"],
                "focus_status": "초점 이탈",
                "captured_at": None,
            },
        ])
        return df, [], {"input_tokens": 0, "output_tokens": 0, "model": "mock"}

    def fake_uploader(label, *args, **kwargs):
        if kwargs.get("accept_multiple_files"):
            return [img_a, img_c]
        return None

    with patch("streamlit.file_uploader", side_effect=fake_uploader), patch(
        "backend.evaluate_uploaded_photos", side_effect=fake_evaluate
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception

        run_btn = next(b for b in at.button if b.label == "AI 대표샷 평가 실행")
        run_btn.click().run()
        assert not at.exception

        apply_btn = next(b for b in at.button if b.label == "📊 이 결과를 '결과 보기'에 적용하고 이동")
        apply_btn.click().run()
        assert not at.exception
        assert at.session_state["main_active_tab"] == "📊 결과 보기"
        thumbs = at.session_state["linked_vision_thumbnails"]
        assert set(thumbs.keys()) == {"a_shot.jpg", "c_shot.png"}
        assert all(val.startswith("data:image/jpeg;base64,") for val in thumbs.values())

        unlink_btn = next(b for b in at.button if b.label == "연동 해제")
        unlink_btn.click().run()
        assert not at.exception
        assert at.session_state["linked_vision_thumbnails"] == {}


def test_vision_summary_and_reason_display_helpers_and_tab_render(monkeypatch):
    """#58/#53/#50 피사체 요약·평가 이유가 표·카드에 XSS-safe하게 표시되고 없을 때는 생략되는지 검증."""
    import app as photo_app

    monkeypatch.setenv("USE_MOCK", "true")

    # 1) 헬퍼: 누락/NaN이면 빈 문자열, 값 있으면 escape 포함 렌더링
    assert photo_app._vision_note_html(pd.Series({"id": "old.jpg"})) == ""
    assert photo_app._vision_note_html(
        pd.Series({"subject_summary": float("nan"), "score_reason": "  "})
    ) == ""
    escaped_html = photo_app._vision_note_html(
        pd.Series({"subject_summary": "<script>alert(1)</script>", "score_reason": "수평 안정 & 역광 대비"})
    )
    assert "<script>" not in escaped_html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in escaped_html
    assert "피사체:" in escaped_html
    assert "평가 이유:" in escaped_html
    assert "수평 안정 &amp; 역광 대비" in escaped_html

    # 2) 표 한글 헤더 매핑
    view = photo_app._format_table_for_display(
        pd.DataFrame([
            {
                "id": "sunset.jpg",
                "final_score": 8.7,
                "tags": ["자연풍경"],
                "subject_summary": "노을빛 바다 방파제",
                "score_reason": "수평이 안정적이고 색 대비가 뛰어남",
            }
        ])
    )
    assert "피사체 요약" in view.columns
    assert "평가 이유" in view.columns

    # 3) 탭 1 하이라이트/비교 갤러리 및 탭 2 썸네일 카드 렌더링 확인
    img_a = _FakeUploadedImage(_sample_jpeg_bytes(), "sunset.jpg")
    img_b = _FakeUploadedImage(_sample_jpeg_bytes(), "indoor.jpg")

    def fake_evaluate(uploaded_items, hint="", max_photos=5):
        df = pd.DataFrame([
            {
                "id": "sunset.jpg",
                "filename": "sunset.jpg",
                "final_score": 8.7,
                "composition_score": 9.0,
                "lighting_score": 8.8,
                "color_score": 8.6,
                "technique_score": 8.4,
                "tags": ["자연풍경"],
                "focus_status": "완벽 칼초점",
                "captured_at": "2026-12-05",
                "subject_summary": "노을빛 바다 방파제",
                "score_reason": "수평이 안정적이고 색 대비가 뛰어남",
            },
            {
                "id": "indoor.jpg",
                "filename": "indoor.jpg",
                "final_score": 5.2,
                "composition_score": 5.0,
                "lighting_score": 5.5,
                "color_score": 5.2,
                "technique_score": 5.1,
                "tags": ["단순기록"],
                "focus_status": "미세 앞핀",
                "captured_at": "2026-12-05",
                "subject_summary": "실내 책상 위 컵",
                "score_reason": "배경이 산만하고 빛이 약함",
            },
        ])
        return df, [], {"input_tokens": 0, "output_tokens": 0, "model": "mock"}

    def fake_uploader(label, *args, **kwargs):
        if kwargs.get("accept_multiple_files"):
            return [img_a, img_b]
        return None

    with patch("streamlit.file_uploader", side_effect=fake_uploader), patch(
        "backend.evaluate_uploaded_photos", side_effect=fake_evaluate
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception

        run_btn = next(b for b in at.button if b.label == "AI 대표샷 평가 실행")
        run_btn.click().run()
        assert not at.exception

        markdown_blob = "\n".join(m.value for m in at.markdown)
        assert "노을빛 바다 방파제" in markdown_blob
        assert "수평이 안정적이고 색 대비가 뛰어남" in markdown_blob
        assert "실내 책상 위 컵" in markdown_blob
        assert "배경이 산만하고 빛이 약함" in markdown_blob

        apply_btn = next(b for b in at.button if b.label == "📊 이 결과를 '결과 보기'에 적용하고 이동")
        apply_btn.click().run()
        assert not at.exception

        tab2_blob = "\n".join(m.value for m in at.markdown)
        assert tab2_blob.count("노을빛 바다 방파제") >= 2
        assert tab2_blob.count("배경이 산만하고 빛이 약함") >= 2


def test_tab1_apply_overrides_existing_csv_and_reset_clears_linked_state(monkeypatch):
    """🔴 높음 1·3 회귀: 기존 CSV가 있어도 탭 1 적용 시 덮어쓰기 되고, 외부 전체 삭제 시 하위 상태가 모두 정리된다."""
    monkeypatch.setenv("USE_MOCK", "true")
    sample_csv_bytes = (Path(__file__).resolve().parents[1] / "sample_data" / "sample_photos.csv").read_bytes()
    csv_file = _FakeUploadedImage(sample_csv_bytes, "sample_photos.csv")
    img_a = _FakeUploadedImage(_sample_jpeg_bytes(), "a.jpg")
    img_b = _FakeUploadedImage(_sample_jpeg_bytes(), "b.jpg")

    def fake_evaluate(uploaded_items, hint="", max_photos=5):
        df = pd.DataFrame([
            {
                "id": "a.jpg",
                "filename": "a.jpg",
                "final_score": 8.7,
                "composition_score": 9.0,
                "lighting_score": 8.6,
                "color_score": 8.5,
                "technique_score": 8.7,
                "tags": ["자연풍경"],
                "focus_status": "완벽 칼초점",
                "captured_at": "2026-12-05",
            },
            {
                "id": "b.jpg",
                "filename": "b.jpg",
                "final_score": 4.3,
                "composition_score": 4.0,
                "lighting_score": 4.5,
                "color_score": 4.2,
                "technique_score": 4.4,
                "tags": ["거리스냅"],
                "focus_status": "초점 이탈",
                "captured_at": None,
            },
        ])
        return df, [], {"input_tokens": 120, "output_tokens": 45, "model": "mock"}

    def fake_uploader(label, *args, **kwargs):
        key = kwargs.get("key", "")
        if kwargs.get("accept_multiple_files"):
            # nonce 0일 때만 업로드된 상태(전체 삭제 후 nonce 1이 되면 비워짐)
            return [img_a, img_b] if key == "vision_uploader_0" else []
        # 탭 2 CSV 업로더: nonce 0일 때만 기존 CSV 존재, nonce 1 이후에는 비워짐
        return csv_file if key == "csv_uploader_0" else None

    with patch("streamlit.file_uploader", side_effect=fake_uploader), patch(
        "backend.evaluate_uploaded_photos", side_effect=fake_evaluate
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception
        # 초기 상태: 탭 2는 기존 CSV(14장)를 로드한 상태
        assert at.session_state["data_source"] == "csv"
        assert len(at.session_state["prepared_df"]) == 14

        at.text_input[0].set_value("여행 풍경 중심").run()
        run_btn = next(b for b in at.button if b.label == "AI 대표샷 평가 실행")
        run_btn.click().run()
        assert not at.exception

        # 탭 1 결과를 탭 2에 적용하면 기존 CSV가 비워지고 Vision 결과(2장)로 실제 교체되어야 함
        apply_btn = next(b for b in at.button if b.label == "📊 이 결과를 '결과 보기'에 적용하고 이동")
        apply_btn.click().run()
        assert not at.exception
        assert at.session_state["main_active_tab"] == "📊 결과 보기"
        assert at.session_state["csv_uploader_nonce"] == 1
        assert at.session_state["data_source"] == "vision"
        assert len(at.session_state["prepared_df"]) == 2
        assert any("사진 평가 결과(2장)" in s.value for s in at.success)

        # 평가 결과 영역 바깥의 전체 삭제 버튼 클릭 시 촬영 의도·탭 1·탭 2 연동 상태 모두 정리되어야 함
        reset_btn = next(b for b in at.button if b.label == "🗑️ 전체 삭제 / 새로 평가")
        reset_btn.click().run()
        assert not at.exception
        assert at.session_state["vision_eval_df"] is None
        assert at.session_state["vision_custom_hint"] == ""
        assert at.session_state["data_source"] == "none"
        assert at.session_state["prepared_df"] is None
        assert at.session_state["linked_vision_thumbnails"] == {}


def test_static_expander_labels_and_disabled_run_button_when_empty(monkeypatch):
    """🔴 높음 2 & 🟡 실행 버튼 상시 노출 회귀: 동적 카운트 변경에도 expander 라벨이 고정되고 빈 상태에서 비활성 실행 버튼이 표시된다."""
    monkeypatch.setenv("USE_MOCK", "true")

    with patch("streamlit.file_uploader", return_value=None):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception

        # 0장일 때도 실행 버튼이 disabled 상태로 존재해야 함
        run_btn = next(b for b in at.button if b.label == "AI 대표샷 평가 실행")
        assert run_btn.disabled is True

        initial_labels = [e.label for e in at.expander]
        assert "⚙️ 장르별 선별 기준 (선택 · 혼합 앨범 대응)" in initial_labels
        assert "📊 세션 토큰 모니터" in initial_labels

        # 장르 기준 2개 선택 + 토큰 로그 1건 추가 후에도 expander 라벨이 변하지 않아야 함
        at.session_state["genre_criteria_person"] = ["인생샷(정석)", "인스타 감성"]
        at.session_state["token_usage_log"] = [
            {
                "feature": "Vision",
                "model": "claude-haiku-5-5",
                "input_tokens": 500,
                "cache_creation_input_tokens": 200,
                "cache_read_input_tokens": 0,
                "output_tokens": 120,
            }
        ]
        at.run()
        assert not at.exception

        updated_labels = [e.label for e in at.expander]
        assert "⚙️ 장르별 선별 기준 (선택 · 혼합 앨범 대응)" in updated_labels
        assert "📊 세션 토큰 모니터" in updated_labels
        sidebar_md = "\n".join(m.value for m in at.sidebar.markdown)
        assert "Vision" in sidebar_md
        assert "입력 500 · 출력 120" in sidebar_md


def test_best_shot_reason_branches_and_display_table_column_priority():
    """🟠 중간 1·4 회귀: 기준/촬영 의도 문구 분기 및 상세 표 핵심 컬럼 우선 정렬 검증."""
    import app as photo_app

    row = pd.Series({
        "id": "sunset.jpg",
        "cut_grade": "A컷",
        "final_score": 8.6,
        "composition_score": 9.0,
        "lighting_score": 8.5,
        "color_score": 8.6,
        "technique_score": 8.3,
        "focus_status": "완벽 칼초점",
    })

    none_reason = photo_app._build_best_shot_reason(row, 3, criteria_summary="", custom_hint="")
    assert "장르별 선별 기준" not in none_reason
    assert "촬영 의도" not in none_reason

    hint_only = photo_app._build_best_shot_reason(row, 3, criteria_summary="", custom_hint="여행 풍경")
    assert "입력하신 촬영 의도가" in hint_only
    assert "장르별 선별 기준" not in hint_only

    criteria_only = photo_app._build_best_shot_reason(row, 3, criteria_summary="[장르별 선별 기준] 풍경: 선명/수평", custom_hint="")
    assert "선택하신 장르별 선별 기준이" in criteria_only
    assert "입력하신 촬영 의도" not in criteria_only

    both = photo_app._build_best_shot_reason(row, 3, criteria_summary="[장르별 선별 기준] 풍경: 선명/수평", custom_hint="여행 풍경")
    assert "선택하신 장르별 선별 기준과 입력하신 촬영 의도가" in both

    # Vision JSON 키 순서(subject_summary, score_reason 선두)로 들어와도 핵심 열이 먼저 배치되어야 함
    vision_df = pd.DataFrame([{
        "subject_summary": "노을 바다",
        "score_reason": "수평 안정",
        "composition_score": 9.0,
        "lighting_score": 8.5,
        "color_score": 8.6,
        "technique_score": 8.3,
        "final_score": 8.6,
        "tags": ["자연풍경"],
        "focus_status": "완벽 칼초점",
        "captured_at": "2026-12-05",
        "id": "sunset.jpg",
        "cut_grade": "A컷",
    }])
    full_view = photo_app._format_table_for_display(vision_df)
    assert list(full_view.columns[:3]) == ["사진 ID", "등급", "점수"]
    assert full_view.columns[-2:].tolist() == ["피사체 요약", "평가 이유"]

    compact_view = photo_app._format_table_for_display(vision_df, columns=photo_app.COMPACT_DASHBOARD_COLUMNS)
    assert list(compact_view.columns) == ["사진 ID", "등급", "점수", "촬영일", "감성 태그"]


def test_tab2_sample_csv_load_and_clear(monkeypatch):
    """🟠 중간 3 회귀: 탭 2에서 샘플 CSV 바로 불러오기 및 해제 동작 검증."""
    monkeypatch.setenv("USE_MOCK", "true")

    with patch("streamlit.file_uploader", return_value=None):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception
        assert at.session_state["data_source"] == "none"

        load_sample_btn = next(b for b in at.button if b.label == "📂 샘플 CSV 바로 불러오기 (14장)")
        load_sample_btn.click().run()
        assert not at.exception
        assert at.session_state["data_source"] == "sample_csv"
        assert len(at.session_state["prepared_df"]) == 14

        clear_sample_btn = next(b for b in at.button if b.label == "샘플 해제")
        clear_sample_btn.click().run()
        assert not at.exception
        assert at.session_state["data_source"] == "none"
        assert at.session_state["prepared_df"] is None


def test_cutoff_inversion_resets_sliders_and_warns(monkeypatch):
    """E2E-3 회귀: A컷 기준을 B컷 이하로 역전시키면 슬라이더 값도 8.0/6.0으로 동기화된다."""
    monkeypatch.setenv("USE_MOCK", "true")

    with patch("streamlit.file_uploader", return_value=None):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception

        load_sample_btn = next(b for b in at.button if b.label == "📂 샘플 CSV 바로 불러오기 (14장)")
        load_sample_btn.click().run()
        assert not at.exception

        # '사진 평가' 탭에서는 사이드바 필터가 숨겨져야 함 (토큰 모니터만 유지)
        assert at.session_state["main_active_tab"] == "📷 사진 평가"
        assert len(at.sidebar.slider) == 0

        # '결과 보기' 탭으로 전환하면 사이드바 필터가 표시됨
        at.session_state["pending_active_tab"] = "📊 결과 보기"
        at.run()
        assert not at.exception
        assert at.session_state["main_active_tab"] == "📊 결과 보기"

        a_slider = next(sl for sl in at.sidebar.slider if sl.label == "A컷 기준 점수 (이상)")
        a_slider.set_value(5.0).run()
        assert not at.exception
        assert at.session_state["a_cutoff_filter"] == 8.0
        assert at.session_state["b_cutoff_filter"] == 6.0
        assert any("기본값(8.0 / 6.0)으로 되돌렸습니다" in w.value for w in at.sidebar.warning)

        tag_select = next(sb for sb in at.sidebar.selectbox if sb.label == "감성 태그 선택")
        assert "전체" in tag_select.options

        # 정상 범위로 변경 시 경고 해제
        a_slider = next(sl for sl in at.sidebar.slider if sl.label == "A컷 기준 점수 (이상)")
        a_slider.set_value(8.5).run()
        assert not at.exception
        assert at.session_state["a_cutoff_filter"] == 8.5
        assert not any("기본값(8.0 / 6.0)으로 되돌렸습니다" in w.value for w in at.sidebar.warning)

        # '적용 기준 변경 바로가기' 클릭 시 '사진 평가' 탭으로 이동하고, 필터는 숨겨지되 값은 보존됨
        jump_btn = next(b for b in at.button if b.key == "criteria_jump_results")
        jump_btn.click().run()
        assert not at.exception
        assert at.session_state["main_active_tab"] == "📷 사진 평가"
        assert len(at.sidebar.slider) == 0
        assert at.session_state["a_cutoff_filter"] == 8.5

        # 다시 '결과 보기' 탭으로 돌아오면 이전 필터 값이 그대로 복원됨
        at.session_state["pending_active_tab"] = "📊 결과 보기"
        at.run()
        assert not at.exception
        a_slider = next(sl for sl in at.sidebar.slider if sl.label == "A컷 기준 점수 (이상)")
        assert a_slider.value == 8.5


def test_build_chat_starter_prompts_reflects_evaluation_context():
    import app as photo_app

    # 맥락 없음/빈 데이터 → 기본 질문 유지
    assert photo_app._build_chat_starter_prompts(None) == photo_app.CHAT_STARTER_PROMPTS
    assert photo_app._build_chat_starter_prompts({"total_photos": 0}) == photo_app.CHAT_STARTER_PROMPTS

    # A컷 복수 + 초점 이탈 보류 + 상위 태그
    prompts = photo_app._build_chat_starter_prompts({
        "total_photos": 5,
        "a_cut_count": 3,
        "b_cut_count": 1,
        "c_cut_count": 1,
        "top_tags": ["자연풍경", "노을"],
        "c_cut_samples": [{"id": "c_cut_#1", "final_score": 4.1, "focus_status": "초점 이탈"}],
    })
    assert len(prompts) == 3
    assert prompts[0] == "A컷 3장 중 대표로 올릴 첫 장을 추천해 줘"
    assert prompts[1] == "초점 이탈로 보류된 사진은 왜 점수가 낮았나요?"
    assert prompts[2] == "'#자연풍경' 태그 사진의 강점을 살리는 촬영 팁은?"

    # A컷 0장 + B컷만 있음 + dict 형태 top_tags
    prompts_b = photo_app._build_chat_starter_prompts({
        "total_photos": 2,
        "a_cut_count": 0,
        "b_cut_count": 2,
        "c_cut_count": 0,
        "top_tags": [{"tag": "골든아워", "avg_score": 7.5, "count": 2}],
    })
    assert len(prompts_b) == 3
    assert "B컷 2장" in prompts_b[0]
    assert "B컷 2장" in prompts_b[1]
    assert "'#골든아워'" in prompts_b[2]




