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
        assert captured_contexts[0]["session_label"] == "탭 1 Vision 평가"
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

        apply_btn = next(b for b in at.button if b.label == "📊 이 결과를 대시보드 & AI 리포트(탭 2)에 적용")
        apply_btn.click().run()
        assert not at.exception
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

        apply_btn = next(b for b in at.button if b.label == "📊 이 결과를 대시보드 & AI 리포트(탭 2)에 적용")
        apply_btn.click().run()
        assert not at.exception

        tab2_blob = "\n".join(m.value for m in at.markdown)
        assert tab2_blob.count("노을빛 바다 방파제") >= 2
        assert tab2_blob.count("배경이 산만하고 빛이 약함") >= 2



