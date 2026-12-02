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
