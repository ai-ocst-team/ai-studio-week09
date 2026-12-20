# -*- coding: utf-8 -*-
"""15주차 사진 Culling AI 대시보드: UI/UX 리디자인, 상태 관리 및 교차 테스트 피드백 반영.

실행: python -m streamlit run app.py
데이터 정제, 등급 계산, 세션 분할 및 LLM 호출은 backend에 위임한다.
"""
from __future__ import annotations

import base64
import hashlib
import html
import io
import json
from pathlib import Path
from typing import Any

import anthropic
import pandas as pd
from PIL import Image, ImageOps
import streamlit as st

from backend import (
    ALL_SESSIONS, ALL_TAGS, GENRE_CRITERIA_OPTIONS, REQUIRED_COLUMNS,
    TAG_GLOSSARY, assign_cut_grades, build_culling_summary,
    build_genre_criteria_hint, count_dropped_rows, evaluate_uploaded_photos,
    filter_analyses, filter_by_session, format_vision_results_for_csv,
    get_available_sessions,
    get_available_tags, get_best_shots, get_c_cut_candidates,
    group_photo_sessions, prepare_uploaded_dataframe, request_ai_reply,
    request_culling_report, summarize_cut_counts, summarize_photo_dashboard,
    validate_columns,
)
from llm_service import get_active_model, is_mock_mode

DEFAULT_A_CUTOFF = 8.0
DEFAULT_B_CUTOFF = 6.0
MAX_PHOTOS = 5
TAB_EVAL = "📷 사진 평가"
TAB_RESULTS = "📊 결과 보기"
TAB_ASK = "💬 결과 Q&A"
MAIN_TAB_KEY = "main_active_tab"
SAMPLE_CSV_PATH = Path(__file__).resolve().parent / "sample_data" / "sample_photos.csv"
SAMPLE_CSV_100_PATH = Path(__file__).resolve().parent / "sample_data" / "sample_photos_100.csv"
DISPLAY_COLUMN_ORDER: tuple[str, ...] = (
    "id",
    "filename",
    "cut_grade",
    "final_score",
    "composition_score",
    "lighting_score",
    "color_score",
    "technique_score",
    "focus_status",
    "captured_at",
    "tags",
    "subject_summary",
    "score_reason",
    "session_label",
    "session_id",
)
COMPACT_DASHBOARD_COLUMNS: tuple[str, ...] = (
    "id",
    "cut_grade",
    "final_score",
    "captured_at",
    "tags",
)
GENRE_TAB_LABELS: dict[str, str] = {
    "인물": "👤 인물",
    "풍경": "🏔️ 풍경",
    "음식": "🍽️ 음식",
    "반려동물": "🐾 반려동물",
    "기록/기타": "📝 기록/기타",
}
GENRE_WIDGET_KEYS: dict[str, str] = {
    "인물": "genre_criteria_person",
    "풍경": "genre_criteria_landscape",
    "음식": "genre_criteria_food",
    "반려동물": "genre_criteria_pet",
    "기록/기타": "genre_criteria_record",
}
DETAIL_SCORE_FIELDS: list[tuple[str, str]] = [
    ("구도", "composition_score"),
    ("빛", "lighting_score"),
    ("색", "color_score"),
    ("기술", "technique_score"),
]
DISPLAY_COLUMN_LABELS: dict[str, str] = {
    "id": "사진 ID",
    "filename": "파일명",
    "cut_grade": "등급",
    "final_score": "점수",
    "composition_score": "구도",
    "lighting_score": "빛",
    "color_score": "색",
    "technique_score": "기술",
    "focus_status": "초점 상태",
    "captured_at": "촬영일",
    "tags": "감성 태그",
    "subject_summary": "피사체 요약",
    "score_reason": "평가 이유",
    "session_label": "날짜 묶음",
    "session_id": "묶음 ID",
}
CHAT_STARTER_PROMPTS: list[str] = [
    "A컷 대표샷이 선정된 이유는?",
    "C컷 중 삭제해도 될 사진 기준 알려줘",
    "구도·빛 점수를 올리는 촬영 팁은?",
]
INITIAL_ASSISTANT_MESSAGE = (
    "안녕하세요! 이 어시스턴트는 앞 탭의 **평가 요약 데이터**(점수·등급·감성 태그·대표샷 TOP 3·C컷 샘플) 해석과 "
    "**사진 선별 기준·촬영 개선 팁** Q&A 전용입니다. "
    "원본 이미지 직접 확인, 전체 개별 사진 목록/파일명 조회, 앱 기능·사용법 안내는 다루지 않습니다."
)


def _inject_custom_css() -> None:
    """스튜디오 라이트 톤의 전역 카드·배지·헤더 스타일을 주입한다."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 6.5rem;
            max-width: 1220px;
        }
        [data-testid="stBottomBlockContainer"] {
            padding-bottom: 2.75rem;
        }
        @media (min-width: 900px) {
            [data-testid="stBottomBlockContainer"] {
                padding-right: 10.5rem;
            }
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid #E2E8F0;
        }
        .pg-hero {
            background: linear-gradient(135deg, #FFFFFF 0%, #EFF6FF 100%);
            border: 1px solid #DBEAFE;
            border-radius: 16px;
            padding: 1.35rem 1.6rem;
            margin-bottom: 1rem;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        }
        .pg-hero-title {
            font-size: 1.65rem;
            font-weight: 800;
            color: #0F172A;
            letter-spacing: -0.02em;
            margin: 0 0 0.25rem 0;
            line-height: 1.25;
        }
        .pg-hero-sub {
            font-size: 0.94rem;
            color: #475569;
            margin: 0;
        }
        .pg-mode-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            font-size: 0.8rem;
            font-weight: 600;
            padding: 0.38rem 0.8rem;
            border-radius: 999px;
            border: 1px solid #CBD5E1;
            background: #FFFFFF;
            color: #1E293B;
            white-space: nowrap;
        }
        .pg-mode-live {
            background: #ECFDF5;
            border-color: #A7F3D0;
            color: #065F46;
        }
        .pg-mode-mock {
            background: #FFFBEB;
            border-color: #FDE68A;
            color: #92400E;
        }
        .pg-mode-err {
            background: #FEF2F2;
            border-color: #FECACA;
            color: #991B1B;
        }
        .pg-step-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.1rem 1.2rem;
            height: 100%;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.03);
        }
        .pg-step-num {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            color: #1D4ED8;
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            margin-bottom: 0.55rem;
        }
        .pg-step-title {
            font-size: 1rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0 0 0.35rem 0;
        }
        .pg-step-desc {
            font-size: 0.86rem;
            color: #475569;
            margin: 0;
            line-height: 1.5;
        }
        .pg-badge {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 700;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            line-height: 1.2;
        }
        .pg-grade-a {
            background: #DCFCE7;
            color: #166534;
            border: 1px solid #86EFAC;
        }
        .pg-grade-b {
            background: #DBEAFE;
            color: #1E40AF;
            border: 1px solid #93C5FD;
        }
        .pg-grade-c {
            background: #FEF3C7;
            color: #92400E;
            border: 1px solid #FCD34D;
        }
        .pg-grade-risk-high {
            background: #FEE2E2;
            color: #991B1B;
            border: 1px solid #FCA5A5;
        }
        .pg-chip-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem;
            margin-top: 0.35rem;
            margin-bottom: 0.25rem;
        }
        .pg-chip {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 500;
            color: #334155;
            background: #F1F5F9;
            border: 1px solid #E2E8F0;
            padding: 0.18rem 0.58rem;
            border-radius: 999px;
        }
        .pg-summary-box {
            background: #F8FAFC;
            border-left: 4px solid #1D4ED8;
            border-radius: 0 10px 10px 0;
            padding: 0.65rem 0.9rem;
            margin: 0.65rem 0 0.75rem 0;
            font-size: 0.9rem;
            color: #1E293B;
            line-height: 1.45;
        }
        .pg-score-bar-row {
            margin: 0.3rem 0 0.45rem 0;
        }
        .pg-score-bar-head {
            display: flex;
            justify-content: space-between;
            font-size: 0.82rem;
            color: #334155;
            font-weight: 600;
            margin-bottom: 0.16rem;
        }
        .pg-score-bar-track {
            width: 100%;
            height: 7px;
            background: #E2E8F0;
            border-radius: 999px;
            overflow: hidden;
        }
        .pg-score-bar-fill {
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #2563EB, #3B82F6);
        }
        .pg-kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.8rem 1rem;
            margin-bottom: 0.5rem;
        }
        .pg-kpi-label {
            font-size: 0.78rem;
            color: #64748B;
            font-weight: 600;
            margin-bottom: 0.2rem;
        }
        .pg-kpi-value {
            font-size: 1.35rem;
            font-weight: 800;
            color: #0F172A;
            letter-spacing: -0.02em;
        }
        .pg-upload-counter {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            font-size: 0.84rem;
            font-weight: 600;
            color: #1E293B;
            background: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 999px;
            padding: 0.25rem 0.75rem;
        }
        .pg-upload-counter-over {
            background: #FEF2F2;
            border-color: #FCA5A5;
            color: #991B1B;
        }
        .pg-context-pill {
            display: inline-flex;
            align-items: center;
            font-size: 0.8rem;
            font-weight: 600;
            color: #1E40AF;
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            margin-bottom: 0.4rem;
        }
        .pg-criteria-row {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.4rem;
            margin-bottom: 0.2rem;
        }
        .pg-criteria-heading {
            font-size: 0.9rem;
            font-weight: 700;
            color: #0F172A;
        }
        .pg-criteria-count {
            display: inline-flex;
            align-items: center;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.14rem 0.55rem;
            border-radius: 999px;
            background: #EFF6FF;
            color: #1D4ED8;
            border: 1px solid #BFDBFE;
        }
        .pg-criteria-count-idle {
            background: #F1F5F9;
            color: #64748B;
            border-color: #E2E8F0;
        }
        .pg-criteria-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.4rem 0.75rem;
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.42rem 0.78rem;
            margin: 0.25rem 0 0.65rem 0;
            font-size: 0.8rem;
            color: #334155;
        }
        .pg-criteria-bar-active {
            background: #EFF6FF;
            border-color: #BFDBFE;
            color: #1E3A8A;
        }
        .pg-criteria-bar-note {
            font-size: 0.75rem;
            color: #64748B;
            white-space: nowrap;
        }
        .pg-genre-row-label {
            font-size: 0.84rem;
            font-weight: 700;
            color: #334155;
            white-space: nowrap;
            line-height: 1.4;
        }
        div[data-testid="stButtonGroup"] > div,
        div[data-testid="stButtonGroup"] [role="toolbar"] {
            flex-wrap: wrap !important;
            overflow: visible !important;
            mask-image: none !important;
            -webkit-mask-image: none !important;
        }
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.75rem 0.9rem;
        }
        div[data-testid="stTabs"] button[role="tab"] {
            font-weight: 600;
            padding: 0.55rem 0.9rem;
        }
        div[data-testid="stTabs"] button[aria-selected="true"] {
            color: #1D4ED8;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 14px;
            background: #FFFFFF;
        }
        div[data-testid="stImage"] img {
            border-radius: 10px;
            max-width: 100%;
            height: auto;
        }
        .pg-card-title {
            font-size: 1.08rem;
            font-weight: 800;
            color: #0F172A;
            margin: 0 0 0.45rem 0;
            line-height: 1.3;
            word-break: keep-all;
        }
        .pg-token-card {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.48rem 0.65rem;
            margin-bottom: 0.45rem;
            font-size: 0.78rem;
            color: #334155;
            line-height: 1.45;
        }
        .pg-token-card-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.35rem;
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 0.15rem;
        }
        .pg-token-card-meta {
            font-size: 0.72rem;
            color: #64748B;
            word-break: break-all;
        }
        .pg-schema-box {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.9rem 1.05rem;
            margin-top: 0.4rem;
            font-size: 0.85rem;
            color: #334155;
            line-height: 1.55;
        }
        .pg-schema-code {
            display: inline-block;
            font-family: monospace;
            font-size: 0.8rem;
            background: #EFF6FF;
            color: #1D4ED8;
            border: 1px solid #BFDBFE;
            border-radius: 6px;
            padding: 0.08rem 0.4rem;
            margin: 0.1rem 0.18rem 0.1rem 0;
        }
        @media (max-width: 640px) {
            .block-container {
                padding-top: 1rem;
                padding-left: 0.85rem;
                padding-right: 0.85rem;
                padding-bottom: 6.2rem;
            }
            div[data-testid="stTabs"] [role="tablist"] {
                gap: 0.2rem;
                overflow-x: auto;
                scrollbar-width: thin;
            }
            div[data-testid="stTabs"] button[role="tab"] {
                font-size: 0.8rem;
                padding: 0.42rem 0.55rem;
                white-space: nowrap;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _grade_badge_html(grade_raw: Any) -> str:
    grade = str(grade_raw or "-")
    if grade == "A컷":
        return '<span class="pg-badge pg-grade-a">A컷 · 대표샷</span>'
    if grade == "B컷":
        return '<span class="pg-badge pg-grade-b">B컷 · 무난함</span>'
    if grade == "보류":
        return '<span class="pg-badge pg-grade-c">C컷 · 보류</span>'
    return f'<span class="pg-badge">{html.escape(grade)}</span>'


def _tags_chips_html(tags: Any) -> str:
    items = [str(tag).strip() for tag in (tags or []) if str(tag).strip()]
    if not items:
        return '<span class="pg-chip">태그 없음</span>'
    chips = "".join(f'<span class="pg-chip">#{html.escape(tag)}</span>' for tag in items)
    return f'<div class="pg-chip-row">{chips}</div>'


def _score_bars_html(row: pd.Series) -> str:
    blocks: list[str] = []
    for label, key in DETAIL_SCORE_FIELDS:
        val = row.get(key)
        if val is None or pd.isna(val):
            text = "-"
            pct = 0.0
        else:
            num = float(val)
            text = f"{num:.2f} / 10"
            pct = max(0.0, min(100.0, num * 10.0))
        blocks.append(
            f'<div class="pg-score-bar-row">'
            f'  <div class="pg-score-bar-head"><span>{html.escape(label)}</span><span>{text}</span></div>'
            f'  <div class="pg-score-bar-track"><div class="pg-score-bar-fill" style="width:{pct:.1f}%"></div></div>'
            f'</div>'
        )
    return "".join(blocks)


def _render_onboarding_cards() -> None:
    """업로드 전 초기 화면에 3단계 사용 흐름 안내 카드를 렌더링한다."""
    steps = [
        ("STEP 1", "사진 업로드 (또는 결과 보기 CSV)", f"{TAB_EVAL}에 최대 5장의 사진(JPG/PNG/WEBP)을 바로 올리거나, {TAB_RESULTS}에서 분석 결과 CSV를 업로드합니다."),
        ("STEP 2", "A/B/C컷 자동 선별", "구도·빛·색·기술 점수와 감성 태그, 초점 상태를 분석해 대표샷과 정리 후보를 한눈에 구분합니다."),
        ("STEP 3", "AI 리포트 & 결과 Q&A", "날짜별 출사 묶음 통계와 AI 정리 리포트를 확인하고, 평가 요약 데이터를 바탕으로 선정 이유와 촬영 팁을 물어봅니다."),
    ]
    for col, (num, title, desc) in zip(st.columns(3), steps):
        with col:
            st.markdown(
                f'<div class="pg-step-card">'
                f'  <span class="pg-step-num">{num}</span>'
                f'  <div class="pg-step-title">{html.escape(title)}</div>'
                f'  <p class="pg-step-desc">{html.escape(desc)}</p>'
                f'</div>',
                unsafe_allow_html=True,
            )


def _load_sample_csv_bytes(path: Path = SAMPLE_CSV_PATH) -> bytes | None:
    """저장소에 포함된 샘플 CSV 바이트를 안전하게 읽는다."""
    try:
        if path.is_file():
            return path.read_bytes()
    except OSError:
        return None
    return None


def _render_csv_empty_state() -> None:
    """탭 2 초기 빈 화면에 CSV 필수 컬럼 형식과 체험 가이드를 렌더링한다."""
    cols_html = "".join(f'<span class="pg-schema-code">{html.escape(col)}</span>' for col in REQUIRED_COLUMNS)
    st.markdown(
        '<div class="pg-schema-box">'
        '  <div style="font-weight:700;color:#0F172A;margin-bottom:0.35rem;">📋 CSV 파일 형식 안내</div>'
        f'  <div>필수 컬럼 4개: {cols_html}</div>'
        '  <div style="margin-top:0.3rem;color:#475569;">'
        '    • <strong>id</strong>: 사진 파일명 또는 식별자 &nbsp;·&nbsp; '
        '    <strong>final_score</strong>: 0~10 종합 점수 &nbsp;·&nbsp; '
        '    <strong>captured_at</strong>: 촬영일(YYYY-MM-DD, 비어 있으면 날짜 미상) &nbsp;·&nbsp; '
        '    <strong>tags</strong>: 감성 태그 목록(JSON 배열 또는 쉼표 구분)'
        '  </div>'
        '  <div style="margin-top:0.3rem;color:#64748B;">'
        '    CSV 파일이 없다면 위 <strong>샘플 CSV 바로 불러오기</strong> 버튼을 눌러 14장 예시 데이터로 대시보드·차트·AI 리포트를 바로 체험할 수 있습니다.'
        '  </div>'
        '</div>',
        unsafe_allow_html=True,
    )


def _filter_representative_shots(df_graded: pd.DataFrame, top_n: int = 3) -> pd.DataFrame:
    """추천 대표샷 선정 시 C컷(보류)을 제외해 정리 후보와 중복 표시되지 않도록 한다."""
    if df_graded.empty:
        return df_graded.copy()
    eligible = df_graded
    if "cut_grade" in df_graded.columns:
        eligible = df_graded[df_graded["cut_grade"] != "보류"]
    if eligible.empty:
        return eligible.copy()
    return get_best_shots(eligible, top_n=top_n)


def _format_table_for_display(
    df: pd.DataFrame,
    columns: tuple[str, ...] | list[str] | None = None,
) -> pd.DataFrame:
    """다운로드 원본은 보존하면서 핵심 컬럼 우선 정렬·한글화·중복 열 정리를 수행한다."""
    if df.empty:
        return df.copy()
    view = df.copy()
    # id와 filename에 동일한 값이 들어 있을 때 중복 열을 숨긴다.
    if "id" in view.columns and "filename" in view.columns:
        if view["id"].astype(str).tolist() == view["filename"].astype(str).tolist():
            view = view.drop(columns=["filename"])
    if "tags" in view.columns and "aesthetic_tags" in view.columns:
        view = view.drop(columns=["aesthetic_tags"])
    if "tags" in view.columns:
        view["tags"] = [
            ", ".join(str(t) for t in val) if isinstance(val, (list, tuple)) else ("" if pd.isna(val) else str(val))
            for val in view["tags"].tolist()
        ]
    if "captured_at" in view.columns:
        formatted_dates: list[str] = []
        for val in view["captured_at"].tolist():
            if val is None or (not isinstance(val, str) and pd.isna(val)) or str(val).strip() in ("", "None", "NaT"):
                formatted_dates.append("날짜 미상")
            else:
                text = str(val).strip()
                formatted_dates.append(text[:10] if len(text) >= 10 else text)
        view["captured_at"] = formatted_dates
    if "cut_grade" in view.columns:
        view["cut_grade"] = [
            "C컷(보류)" if str(val) == "보류" else str(val)
            for val in view["cut_grade"].tolist()
        ]
    if columns is not None:
        selected_cols = [col for col in columns if col in view.columns]
        if selected_cols:
            view = view[selected_cols]
    else:
        ordered = [col for col in DISPLAY_COLUMN_ORDER if col in view.columns]
        remaining = [col for col in view.columns if col not in ordered]
        view = view[[*ordered, *remaining]]
    rename_map = {col: DISPLAY_COLUMN_LABELS[col] for col in view.columns if col in DISPLAY_COLUMN_LABELS}
    return view.rename(columns=rename_map)


def _optional_row_text(row: pd.Series, key: str) -> str:
    """선택 문자열 컬럼이 비어 있지 않으면 앞뒤 공백을 제거해 반환한다."""
    val = row.get(key)
    if val is None or (not isinstance(val, str) and pd.isna(val)):
        return ""
    text = str(val).strip()
    return "" if text in ("", "None", "nan", "NaT") else text


def _vision_note_html(row: pd.Series) -> str:
    """피사체 요약·평가 이유가 있을 때만 XSS-safe 보조 설명 HTML을 반환한다."""
    subject = _optional_row_text(row, "subject_summary")
    reason = _optional_row_text(row, "score_reason")
    if not subject and not reason:
        return ""
    lines: list[str] = []
    if subject:
        lines.append(
            f'<div style="font-size:0.8rem;color:#334155;line-height:1.4;overflow-wrap:anywhere;">'
            f'<strong>피사체:</strong> {html.escape(subject)}</div>'
        )
    if reason:
        margin = 'margin-top:0.18rem;' if subject else ''
        lines.append(
            f'<div style="font-size:0.8rem;color:#475569;line-height:1.4;overflow-wrap:anywhere;{margin}">'
            f'<strong>평가 이유:</strong> {html.escape(reason)}</div>'
        )
    return (
        '<div style="margin-top:0.42rem;padding:0.45rem 0.6rem;background:#F8FAFC;'
        'border-left:3px solid #93C5FD;border-radius:6px;">'
        + "".join(lines)
        + "</div>"
    )


def _build_best_shot_reason(
    row: pd.Series,
    total_count: int,
    criteria_summary: str = "",
    custom_hint: str = "",
) -> str:
    """실제 수치·초점·태그만으로 1등 대표샷(또는 최고점 사진) 한 줄 요약을 생성한다."""
    grade = str(row.get("cut_grade", "-"))
    score = row.get("final_score")
    score_txt = f"{float(score):.2f}점" if score is not None and not pd.isna(score) else "-"

    detail_vals: list[tuple[str, float]] = []
    for label, key in DETAIL_SCORE_FIELDS:
        val = row.get(key)
        if val is not None and not pd.isna(val):
            detail_vals.append((label, float(val)))

    parts: list[str] = []
    if grade == "보류":
        parts.append(f"업로드한 {total_count}장 중 가장 높은 점수({score_txt})이나, 기준 미달로 C컷(보류)에 해당합니다.")
    else:
        parts.append(f"총 {total_count}장 중 {score_txt}({grade})으로 가장 높은 평가를 받았습니다.")

    if detail_vals:
        best_label, best_val = max(detail_vals, key=lambda x: x[1])
        low_label, low_val = min(detail_vals, key=lambda x: x[1])
        if best_val > low_val:
            parts.append(f"강점은 {best_label}({best_val:.1f}점), 상대적으로 아쉬운 항목은 {low_label}({low_val:.1f}점)입니다.")
        else:
            parts.append(f"4개 세부 항목이 모두 {best_val:.1f}점으로 고르게 평가되었습니다.")

    focus = str(row.get("focus_status") or "").strip()
    if focus and focus != "-":
        parts.append(f"초점 상태는 '{focus}'입니다.")
    has_criteria = bool(criteria_summary and criteria_summary.strip())
    has_hint = bool(custom_hint and custom_hint.strip())
    if has_criteria and has_hint:
        parts.append("선택하신 장르별 선별 기준과 입력하신 촬영 의도가 종합 점수에 함께 반영되었습니다.")
    elif has_criteria:
        parts.append("선택하신 장르별 선별 기준이 종합 점수에 함께 반영되었습니다.")
    elif has_hint:
        parts.append("입력하신 촬영 의도가 종합 점수에 함께 반영되었습니다.")
    return " ".join(parts)


def _collect_present_tags(df: pd.DataFrame) -> list[str]:
    """현재 DataFrame에 실제로 등장한 감성 태그 목록을 정렬해 반환한다."""
    seen: list[str] = []
    if "tags" not in df.columns or df.empty:
        return seen
    for cell in df["tags"].tolist():
        if isinstance(cell, (list, tuple)):
            for item in cell:
                tag = str(item).strip()
                if tag and tag not in seen:
                    seen.append(tag)
    return seen


def _init_session_state() -> None:
    """기존 필수 키 및 오류 복구·UI 편의 상태를 최초 1회 초기화한다."""
    if "prepared_df" not in st.session_state:
        st.session_state.prepared_df = None
    if "uploaded_file_sig" not in st.session_state:
        st.session_state.uploaded_file_sig = None
    if "dropped_row_count" not in st.session_state:
        st.session_state.dropped_row_count = 0
    if "encoding_used" not in st.session_state:
        st.session_state.encoding_used = "utf-8"
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": INITIAL_ASSISTANT_MESSAGE}]
    if "min_score_filter" not in st.session_state:
        st.session_state.min_score_filter = 0.0
    if "tag_filter" not in st.session_state:
        st.session_state.tag_filter = ALL_TAGS
    if "a_cutoff_filter" not in st.session_state:
        st.session_state.a_cutoff_filter = DEFAULT_A_CUTOFF
    if "b_cutoff_filter" not in st.session_state:
        st.session_state.b_cutoff_filter = DEFAULT_B_CUTOFF
    if "cutoff_reset_warning" not in st.session_state:
        st.session_state.cutoff_reset_warning = False
    if "session_filter" not in st.session_state:
        st.session_state.session_filter = ALL_SESSIONS
    if "culling_report" not in st.session_state:
        st.session_state.culling_report = None
    if "vision_eval_df" not in st.session_state:
        st.session_state.vision_eval_df = None
    if "token_usage_log" not in st.session_state:
        st.session_state.token_usage_log = []
    # 추가 상태: 입력 변경 시 이전 결과와 재시도 대상이 섞이지 않도록 한다.
    if "gap_days_filter" not in st.session_state:
        st.session_state.gap_days_filter = 7
    if "vision_signature" not in st.session_state:
        st.session_state.vision_signature = None
    if "vision_errors" not in st.session_state:
        st.session_state.vision_errors = []
    if "vision_error" not in st.session_state:
        st.session_state.vision_error = None
    if "vision_uploader_nonce" not in st.session_state:
        st.session_state.vision_uploader_nonce = 0
    if "csv_uploader_nonce" not in st.session_state:
        st.session_state.csv_uploader_nonce = 0
    if "vision_custom_hint" not in st.session_state:
        st.session_state.vision_custom_hint = ""
    if "vision_apply_notice" not in st.session_state:
        st.session_state.vision_apply_notice = None
    if "report_signature" not in st.session_state:
        st.session_state.report_signature = None
    if "report_error" not in st.session_state:
        st.session_state.report_error = None
    if "chat_error" not in st.session_state:
        st.session_state.chat_error = None
    if "chat_context_signature" not in st.session_state:
        st.session_state.chat_context_signature = None
    if "chat_context_changed" not in st.session_state:
        st.session_state.chat_context_changed = False
    if "pending_chat_prompt" not in st.session_state:
        st.session_state.pending_chat_prompt = None
    if "data_source" not in st.session_state:
        st.session_state.data_source = "none"
    if "linked_vision_thumbnails" not in st.session_state:
        st.session_state.linked_vision_thumbnails = {}
    if "pending_active_tab" not in st.session_state:
        st.session_state.pending_active_tab = None
    if MAIN_TAB_KEY not in st.session_state:
        st.session_state[MAIN_TAB_KEY] = TAB_EVAL
    for widget_key in GENRE_WIDGET_KEYS.values():
        if widget_key not in st.session_state:
            st.session_state[widget_key] = []


def _switch_tab(tab_label: str) -> None:
    """위젯 콜백용: 다음 rerun 전에 활성 탭을 지정한 화면으로 전환한다."""
    if tab_label in (TAB_EVAL, TAB_RESULTS, TAB_ASK):
        st.session_state[MAIN_TAB_KEY] = tab_label


def _reset_genre_criteria() -> None:
    """장르별 선별 기준 선택 상태를 초기화한다."""
    for widget_key in GENRE_WIDGET_KEYS.values():
        st.session_state[widget_key] = []


def _on_gap_days_change() -> None:
    st.session_state.gap_days_filter = st.session_state._ui_gap_days_filter


def _on_session_change() -> None:
    st.session_state.session_filter = st.session_state._ui_session_filter


def _on_min_score_change() -> None:
    st.session_state.min_score_filter = st.session_state._ui_min_score_filter


def _on_tag_change() -> None:
    st.session_state.tag_filter = st.session_state._ui_tag_filter


def _sync_cutoff_thresholds() -> None:
    """A컷 기준이 B컷 기준 이하로 역전되면 두 슬라이더를 기본값으로 동기화한다."""
    s = st.session_state
    a_val = s.get("_ui_a_cutoff_filter", s.a_cutoff_filter)
    b_val = s.get("_ui_b_cutoff_filter", s.b_cutoff_filter)
    if a_val <= b_val:
        s.a_cutoff_filter = DEFAULT_A_CUTOFF
        s.b_cutoff_filter = DEFAULT_B_CUTOFF
        s.cutoff_reset_warning = True
    else:
        s.a_cutoff_filter = a_val
        s.b_cutoff_filter = b_val
        s.cutoff_reset_warning = False


def _clear_vision_uploads() -> None:
    """탭 1 업로드 사진, 촬영 의도, 평가 결과 및 연동된 탭 2 Vision 상태를 함께 비운다."""
    s = st.session_state
    s.vision_uploader_nonce += 1
    s.vision_signature = None
    s.vision_eval_df = None
    s.vision_errors = []
    s.vision_error = None
    s.vision_custom_hint = ""
    s.vision_apply_notice = None
    if s.data_source == "vision":
        _reset_session_data()


def _get_selected_genre_criteria() -> dict[str, list[str]]:
    """세션 상태에서 현재 선택된 장르별 선별 기준 딕셔너리를 수집한다."""
    return {
        genre: list(st.session_state.get(widget_key) or [])
        for genre, widget_key in GENRE_WIDGET_KEYS.items()
    }


def _count_selected_genre_criteria(selected: dict[str, list[str]]) -> int:
    """선택된 전체 장르별 선별 기준 항목 개수를 반환한다."""
    return sum(len(values) for values in selected.values())


def _render_criteria_summary_bar(
    selected: dict[str, list[str]],
    criteria_summary: str,
    key_suffix: str = "default",
) -> None:
    """결과 보기·결과 Q&A에서 현재 적용 중인 장르별 선별 기준과 변경 바로가기를 표시한다."""
    bar_col, jump_col = st.columns([4.4, 1.6], vertical_alignment="center")
    with bar_col:
        if criteria_summary:
            count = _count_selected_genre_criteria(selected)
            st.markdown(
                f'<div class="pg-criteria-bar pg-criteria-bar-active">'
                f'  <span><strong>⚙️ 적용 기준 ({count}개):</strong> {html.escape(criteria_summary)}</span>'
                f'  <span class="pg-criteria-bar-note">사진 평가에서 변경 가능</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="pg-criteria-bar">'
                '  <span><strong>⚙️ 장르별 선별 기준:</strong> 기본 균형 기준</span>'
                '  <span class="pg-criteria-bar-note">혼합 앨범 설정은 사진 평가에서 변경 가능</span>'
                '</div>',
                unsafe_allow_html=True,
            )
    with jump_col:
        st.button(
            "적용 기준 변경 바로가기",
            key=f"criteria_jump_{key_suffix}",
            on_click=_switch_tab,
            args=(TAB_EVAL,),
            width="stretch",
        )


def _render_genre_criteria_controls() -> tuple[dict[str, list[str]], str]:
    """탭 1 내부용: 고정 라벨 expander 안에 5행 장르 매트릭스를 표시해 복수 선택 시 접히지 않게 한다."""
    current = _get_selected_genre_criteria()
    current_count = _count_selected_genre_criteria(current)
    expander_label = "⚙️ 장르별 선별 기준 (선택 · 혼합 앨범 대응)"

    with st.expander(expander_label, expanded=False):
        head_col, btn_col = st.columns([3.4, 1.5], vertical_alignment="center")
        with head_col:
            badge_cls = "pg-criteria-count" if current_count else "pg-criteria-count pg-criteria-count-idle"
            badge_text = f"기준 {current_count}개 적용 중" if current_count else "기본 균형"
            st.markdown(
                f'<div class="pg-criteria-row">'
                f'  <span class="{badge_cls}">{html.escape(badge_text)}</span>'
                f'  <span style="font-size:0.8rem;color:#64748B;">원하는 장르 항목을 한 화면에서 바로 복수 선택하세요.</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        with btn_col:
            st.button(
                "기준 초기화",
                on_click=_reset_genre_criteria,
                disabled=current_count == 0,
                width="stretch",
            )

        for genre in GENRE_CRITERIA_OPTIONS:
            label_col, pills_col = st.columns([1.25, 4.75], gap="small", vertical_alignment="center")
            with label_col:
                label = GENRE_TAB_LABELS.get(genre, genre)
                st.markdown(
                    f'<div class="pg-genre-row-label">{html.escape(label)}</div>',
                    unsafe_allow_html=True,
                )
            with pills_col:
                st.pills(
                    label,
                    options=list(GENRE_CRITERIA_OPTIONS[genre]),
                    selection_mode="multi",
                    key=GENRE_WIDGET_KEYS[genre],
                    label_visibility="collapsed",
                )

        selected = _get_selected_genre_criteria()
        criteria_summary = build_genre_criteria_hint(selected)
        if criteria_summary:
            st.caption(f"현재 적용 기준: {criteria_summary}")
        return selected, criteria_summary


def _reset_chat_messages() -> None:
    st.session_state.messages = [{"role": "assistant", "content": INITIAL_ASSISTANT_MESSAGE}]
    st.session_state.chat_error = None
    st.session_state.chat_context_changed = False
    st.session_state.pending_chat_prompt = None


def _reset_session_data() -> None:
    """CSV 관련 상태만 초기화한다. Vision 결과와 토큰 로그는 보존한다."""
    s = st.session_state
    s.prepared_df = None
    s.uploaded_file_sig = None
    s.dropped_row_count = 0
    s.encoding_used = "utf-8"
    s.min_score_filter = 0.0
    s.tag_filter = ALL_TAGS
    s.a_cutoff_filter = DEFAULT_A_CUTOFF
    s.b_cutoff_filter = DEFAULT_B_CUTOFF
    s.cutoff_reset_warning = False
    s.session_filter = ALL_SESSIONS
    s.gap_days_filter = 7
    s.culling_report = None
    s.report_signature = None
    s.report_error = None
    s.data_source = "none"
    s.linked_vision_thumbnails = {}


def _make_thumbnail_data_url(raw_bytes: bytes, max_side: int = 240) -> str | None:
    """업로드 이미지를 EXIF 회전 보정 후 작은 JPEG data URL 썸네일로 축소한다."""
    try:
        img = _orient_preview_image(raw_bytes)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        elif img.mode == "L":
            img = img.convert("RGB")
        img.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=78, optimize=True)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{encoded}"
    except (ValueError, OSError, RuntimeError):
        return None


def _build_thumbnail_map(items: list[tuple[str, bytes]], df_rows: pd.DataFrame) -> dict[str, str]:
    """평가 결과 각 행의 id 기준으로 작은 썸네일 data URL 딕셔너리를 구성한다."""
    thumbs: dict[str, str] = {}
    for _, row in df_rows.iterrows():
        row_id = str(row.get("id", "")).strip()
        if not row_id or row_id in thumbs:
            continue
        matched = _match_uploaded_image(items, row)
        if matched is None:
            continue
        data_url = _make_thumbnail_data_url(matched[1])
        if data_url:
            thumbs[row_id] = data_url
    return thumbs


def _format_single_date(val: Any) -> str:
    if val is None or (not isinstance(val, str) and pd.isna(val)) or str(val).strip() in ("", "None", "NaT"):
        return "날짜 미상"
    text = str(val).strip()
    return text[:10] if len(text) >= 10 else text


def _attach_thumbnail_column(
    display_df: pd.DataFrame,
    source_df: pd.DataFrame,
    thumbnails: dict[str, str],
) -> pd.DataFrame:
    """화면 표시용 표 복사본의 맨 앞에 ImageColumn용 미리보기 열을 추가한다."""
    view = display_df.copy()
    ids = source_df["id"].astype(str).tolist() if "id" in source_df.columns else [""] * len(view)
    view.insert(0, "미리보기", [thumbnails.get(pid) for pid in ids])
    return view


def _render_thumbnail_card_list(
    df_rows: pd.DataFrame,
    thumbnails: dict[str, str],
    show_rank: bool = False,
) -> None:
    """탭 1 연동 시 TOP 3 / C컷 정리 후보를 세로형 썸네일 미니 카드로 렌더링한다."""
    for idx, (_, row) in enumerate(df_rows.iterrows()):
        row_id = str(row.get("id", "-"))
        thumb = thumbnails.get(row_id)
        score_val = row.get("final_score")
        score_txt = "-" if score_val is None or pd.isna(score_val) else f"{float(score_val):.2f}점"
        rank_prefix = f"#{idx + 1} · " if show_rank else ""
        date_txt = _format_single_date(row.get("captured_at"))
        grade_raw = row.get("cut_grade", "-")
        with st.container(border=True):
            img_col, info_col = st.columns([1, 2.3], gap="small")
            with img_col:
                if thumb:
                    st.image(thumb, width="stretch")
                else:
                    st.markdown(
                        '<div style="background:#F1F5F9;border:1px dashed #CBD5E1;border-radius:8px;'
                        'padding:0.9rem 0.25rem;text-align:center;font-size:0.72rem;color:#64748B;">'
                        '썸네일<br>없음</div>',
                        unsafe_allow_html=True,
                    )
            with info_col:
                st.markdown(
                    f'<div style="display:flex;align-items:center;justify-content:space-between;gap:0.35rem;flex-wrap:wrap;">'
                    f'<span style="font-weight:800;font-size:0.95rem;color:#0F172A;">{html.escape(rank_prefix + score_txt)}</span>'
                    f'{_grade_badge_html(grade_raw)}'
                    f'</div>'
                    f'<div style="font-size:0.8rem;color:#334155;font-weight:600;margin-top:0.2rem;'
                    f'overflow-wrap:anywhere;">{html.escape(row_id)}</div>'
                    f'<div style="font-size:0.76rem;color:#64748B;margin-top:0.1rem;">{html.escape(date_txt)}</div>'
                    f'{_vision_note_html(row)}'
                    f'{_tags_chips_html(row.get("tags", []))}',
                    unsafe_allow_html=True,
                )


def _orient_preview_image(raw_bytes: bytes) -> Image.Image:
    """EXIF Orientation 태그를 반영해 세로 사진이 눕지 않도록 미리보기 이미지를 보정한다."""
    with Image.open(io.BytesIO(raw_bytes)) as opened:
        return ImageOps.exif_transpose(opened).copy()


def _read_csv_with_cp949_fallback(uploaded_file) -> tuple[pd.DataFrame, str]:
    """UTF-8 실패 시 파일 포인터를 복원하여 CP949로 다시 읽는다."""
    uploaded_file.seek(0)
    try:
        return pd.read_csv(uploaded_file), "utf-8"
    except UnicodeDecodeError:
        uploaded_file.seek(0)
        return pd.read_csv(uploaded_file, encoding="cp949"), "cp949"


def _api_error_message(exc: Exception) -> str:
    """예외 원문(키, 요청 정보, 경로 등)은 UI에 노출하지 않는다."""
    if isinstance(exc, anthropic.AuthenticationError):
        return "API 인증에 실패했습니다. API 키와 Secrets 설정을 확인해 주세요."
    if isinstance(exc, anthropic.RateLimitError):
        return "API 호출 한도에 도달했습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(exc, anthropic.APITimeoutError):
        return "API 응답 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(exc, anthropic.APIConnectionError):
        return "API에 연결할 수 없습니다. 네트워크 연결을 확인해 주세요."
    if isinstance(exc, json.JSONDecodeError):
        return "AI 응답을 JSON으로 해석할 수 없습니다. 다시 시도해 주세요."
    if isinstance(exc, ValueError):
        return "입력 또는 AI 응답 형식이 올바르지 않습니다. 설정과 입력을 확인해 주세요."
    if isinstance(exc, anthropic.APIStatusError):
        return "API 요청이 거부되었습니다. 모델 설정과 서비스 상태를 확인해 주세요."
    if isinstance(exc, RuntimeError):
        return "API 실행에 실패했습니다. API 키, 모드 및 실행 환경을 확인해 주세요."
    return "처리 중 예상하지 못한 오류가 발생했습니다. 담당자에게 문의해 주세요."


def _record_usage(feature: str, usage: dict[str, Any]) -> None:
    st.session_state.token_usage_log.append({
        "feature": feature,
        "model": str(usage["model"]),
        "input_tokens": int(usage["input_tokens"]),
        "cache_creation_input_tokens": int(usage.get("cache_creation_input_tokens", 0) or 0),
        "cache_read_input_tokens": int(usage.get("cache_read_input_tokens", 0) or 0),
        "output_tokens": int(usage["output_tokens"]),
    })


def _render_token_monitor(mode_label: str) -> None:
    logs = st.session_state.token_usage_log
    st.sidebar.divider()
    st.sidebar.caption(f"누적 API 호출: {len(logs)}회")
    with st.sidebar.expander("📊 세션 토큰 모니터", expanded=False):
        st.caption(mode_label)
        st.metric("사용량이 반환된 기능 호출 수", len(logs))
        st.metric("누적 입력 토큰 (비캐시)", sum(row["input_tokens"] for row in logs))
        st.metric(
            "누적 캐시 쓰기 토큰",
            sum(row.get("cache_creation_input_tokens", 0) for row in logs),
        )
        st.metric(
            "누적 캐시 읽기 토큰",
            sum(row.get("cache_read_input_tokens", 0) for row in logs),
        )
        st.metric("누적 출력 토큰", sum(row["output_tokens"] for row in logs))
        st.caption("Vision은 여러 장의 합산 usage를 1건으로 기록합니다. "
                   "프롬프트 캐싱 적용 시 input_tokens에는 캐시 미적용 토큰만 포함됩니다. "
                   "실패·내부 재시도 등 usage가 반환되지 않은 API 호출은 집계할 수 없습니다.")
        if logs:
            st.markdown("**기능별 토큰 사용 기록**")
            cards_html: list[str] = []
            for idx, row in enumerate(reversed(logs), start=1):
                call_num = len(logs) - idx + 1
                feature = html.escape(str(row.get("feature", "-")))
                model_name = html.escape(str(row.get("model", "-")))
                in_tok = int(row.get("input_tokens", 0) or 0)
                out_tok = int(row.get("output_tokens", 0) or 0)
                cw_tok = int(row.get("cache_creation_input_tokens", 0) or 0)
                cr_tok = int(row.get("cache_read_input_tokens", 0) or 0)
                cache_part = ""
                if cw_tok or cr_tok:
                    cache_part = f"<div>캐시 쓰기 {cw_tok:,} · 읽기 {cr_tok:,}</div>"
                cards_html.append(
                    f'<div class="pg-token-card">'
                    f'  <div class="pg-token-card-head"><span>#{call_num} · {feature}</span></div>'
                    f'  <div class="pg-token-card-meta">{model_name}</div>'
                    f'  <div>입력 {in_tok:,} · 출력 {out_tok:,}</div>'
                    f'  {cache_part}'
                    f'</div>'
                )
            st.markdown("".join(cards_html), unsafe_allow_html=True)


def _match_uploaded_image(
    items: list[tuple[str, bytes]],
    row: pd.Series,
) -> tuple[str, bytes] | None:
    """평가 행(id/filename)에 대응하는 유일한 업로드 이미지 바이트를 찾는다."""
    row_id = str(row.get("id", ""))
    matches = [(name, raw) for name, raw in items if hashlib.sha256(raw).hexdigest() == row_id]
    if not matches:
        matches = [(name, raw) for name, raw in items if name == row_id]
    if not matches and "filename" in row:
        filename = str(row.get("filename", ""))
        matches = [(name, raw) for name, raw in items if name == filename]
    if len(matches) == 1 or (matches and all(raw == matches[0][1] for _, raw in matches)):
        return matches[0]
    return None


def _build_vision_chat_context(criteria_summary: str) -> tuple[dict[str, Any] | None, Any]:
    """탭 2 데이터가 비어 있을 때 탭 1 Vision 평가 결과를 탭 3 맥락으로 fallback 변환한다."""
    s = st.session_state
    df = s.vision_eval_df
    if df is None or df.empty:
        return None, None
    normalized = prepare_uploaded_dataframe(format_vision_results_for_csv(df))
    if normalized.empty:
        return None, None
    graded = assign_cut_grades(normalized, a_cutoff=DEFAULT_A_CUTOFF, b_cutoff=DEFAULT_B_CUTOFF)
    counts = summarize_cut_counts(graded)
    summary = summarize_photo_dashboard(graded)
    context = build_culling_summary(
        graded,
        summary,
        counts,
        session_label="사진 평가(Vision) 결과",
        culling_criteria=criteria_summary,
        a_cutoff=DEFAULT_A_CUTOFF,
        b_cutoff=DEFAULT_B_CUTOFF,
    )
    signature = ("vision_fallback", s.vision_signature, criteria_summary)
    return context, signature


def _render_vision_tab() -> None:
    s = st.session_state
    st.subheader("사진에서 바로 대표샷 찾기")
    st.caption(f"최대 {MAX_PHOTOS}장까지 평가합니다. LIVE 모드에서는 사진과 촬영 의도가 외부 AI 서비스로 전송됩니다.")

    has_results = s.vision_eval_df is not None and not s.vision_eval_df.empty
    if has_results:
        uploader_label = f"📎 업로드된 사진 ({len(s.vision_eval_df)}장 평가 완료 · 클릭하여 사진 변경)"
    else:
        uploader_label = f"📎 사진 업로드 (최대 {MAX_PHOTOS}장)"

    with st.expander(uploader_label, expanded=not has_results):
        uploaded = st.file_uploader(
            f"사진 파일 업로드 (최대 {MAX_PHOTOS}장, JPG/PNG/WEBP)",
            type=["jpg", "jpeg", "png", "webp"],
            accept_multiple_files=True,
            key=f"vision_uploader_{s.vision_uploader_nonce}",
        )

        upload_count = len(uploaded) if uploaded else 0
        counter_cls = "pg-upload-counter pg-upload-counter-over" if upload_count > MAX_PHOTOS else "pg-upload-counter"
        cnt_col, clear_col = st.columns([5, 1.4])
        with cnt_col:
            st.markdown(
                f'<span class="{counter_cls}">선택된 사진: {upload_count} / 최대 {MAX_PHOTOS}장</span>',
                unsafe_allow_html=True,
            )
        with clear_col:
            st.button(
                "전체 삭제",
                on_click=_clear_vision_uploads,
                disabled=upload_count == 0,
                help=f"업로드한 사진, 촬영 의도, 평가 결과 및 {TAB_RESULTS}·{TAB_ASK}에 연동된 Vision 결과를 초기화합니다.",
                width="stretch",
            )

    selected_criteria, criteria_summary = _render_genre_criteria_controls()
    criteria_count = _count_selected_genre_criteria(selected_criteria)
    if criteria_summary:
        st.caption(f"⚙️ 적용 예정 기준 ({criteria_count}개): {criteria_summary}")
    else:
        st.caption("⚙️ 장르별 선별 기준: 기본 균형 (미선택)")

    hint = st.text_input(
        "촬영 의도 (선택)",
        placeholder="예: 자연스러운 인물 표정, 여행 기록",
        max_chars=500,
        key="vision_custom_hint",
    )
    combined_hint = build_genre_criteria_hint(selected_criteria, custom_hint=hint)
    if upload_count > MAX_PHOTOS:
        s.vision_signature = None
        s.vision_eval_df = None
        s.vision_errors = []
        s.vision_error = None
        items: list[tuple[str, bytes]] = []
        over_limit = True
        retry = False
    else:
        over_limit = False
        items = [(file.name, file.getvalue()) for file in (uploaded or [])]
        signature = (tuple((name, hashlib.sha256(raw).hexdigest()) for name, raw in items), combined_hint)
        if signature != s.vision_signature:
            s.vision_signature = signature
            s.vision_eval_df = None
            s.vision_errors = []
            s.vision_error = None
        retry = bool(items and s.vision_error) and st.button("다시 시도 (사진 평가)")

    run = st.button("AI 대표샷 평가 실행", type="primary", disabled=(not items or over_limit))

    if over_limit:
        st.warning(f"한 번에 최대 {MAX_PHOTOS}장까지 평가할 수 있습니다. ({upload_count}장 선택됨 — 일부 파일을 제거하거나 '전체 삭제'를 눌러 주세요.)")
        return
    if not items:
        st.write("")
        _render_onboarding_cards()
        st.caption("사진을 업로드한 뒤 위 `AI 대표샷 평가 실행` 버튼을 눌러 주세요.")
        return

    if run or retry:
        s.vision_error = None
        s.vision_eval_df = None
        s.vision_errors = []
        try:
            with st.spinner("사진을 평가하고 있습니다..."):
                df, errors, usage = evaluate_uploaded_photos(items, hint=combined_hint, max_photos=MAX_PHOTOS)
                _record_usage("Vision", usage)
                s.vision_eval_df = df
                s.vision_errors = errors
            if df is not None and not df.empty:
                st.rerun()
        except Exception as exc:
            # 외부 호출 경계: 예상 외 오류도 앱 전체를 중단시키지 않는다.
            s.vision_error = _api_error_message(exc)
            st.rerun()
    if s.vision_error:
        st.error(s.vision_error)
    for error in s.vision_errors:
        reason = str(error.get("error") or "").strip()
        suffix = f" ({reason})" if reason else ""
        st.warning(
            f"{error.get('filename', '사진')}: 이미지 처리 또는 응답 검증에 실패하여 제외했습니다.{suffix}"
        )
    df = s.vision_eval_df
    if df is None:
        return
    if df.empty:
        st.warning("평가에 성공한 사진이 없습니다.")
        return

    graded = assign_cut_grades(df, a_cutoff=DEFAULT_A_CUTOFF, b_cutoff=DEFAULT_B_CUTOFF)
    ranked = get_best_shots(graded, top_n=len(graded))
    best = ranked.iloc[0]
    best_grade = str(best.get("cut_grade", "-"))
    all_hold = best_grade == "보류"

    head_col, reset_col = st.columns([4.4, 1.6], vertical_alignment="center")
    with head_col:
        if all_hold:
            st.subheader("🗂️ 평가 최고점 사진 (모두 C컷·보류)")
        else:
            st.subheader("⭐ 1등 대표샷 하이라이트")
    with reset_col:
        st.button(
            "🗑️ 전체 삭제 / 새로 평가",
            on_click=_clear_vision_uploads,
            help=f"업로드한 사진, 촬영 의도, 평가 결과 및 {TAB_RESULTS}·{TAB_ASK}에 연동된 Vision 결과를 모두 초기화합니다.",
            width="stretch",
        )
    if all_hold:
        st.warning(
            f"A/B컷 기준({DEFAULT_B_CUTOFF:.1f}점 이상)을 통과한 대표샷이 없습니다. "
            "아래는 업로드한 사진 중 상대적으로 가장 높은 점수를 받은 사진입니다."
        )

    with st.container(border=True):
        left, right = st.columns([1.15, 1.85], gap="large")
        with left:
            matched_best = _match_uploaded_image(items, best)
            if matched_best is not None:
                try:
                    st.image(_orient_preview_image(matched_best[1]), caption=matched_best[0], width="stretch")
                except (ValueError, OSError, RuntimeError):
                    st.warning("대표샷 미리보기를 표시할 수 없습니다.")
            else:
                st.info("대표샷 ID와 원본 파일을 일치시킬 수 없어 썸네일을 생략했습니다.")
        with right:
            final_val = best.get("final_score")
            final_txt = "-" if final_val is None or pd.isna(final_val) else f"{float(final_val):.2f}점"
            st.markdown(
                f'{_grade_badge_html(best_grade)}'
                f'<div style="font-size:2rem;font-weight:800;color:#0F172A;margin-top:0.35rem;line-height:1.15;">{final_txt}</div>',
                unsafe_allow_html=True,
            )
            reason_text = _build_best_shot_reason(
                best,
                len(ranked),
                criteria_summary=criteria_summary,
                custom_hint=hint,
            )
            st.markdown(
                f'<div class="pg-summary-box">{html.escape(reason_text)}</div>'
                f'{_vision_note_html(best)}',
                unsafe_allow_html=True,
            )
            st.markdown(_score_bars_html(best), unsafe_allow_html=True)
            st.markdown(
                f'<div style="font-size:0.84rem;color:#475569;margin-top:0.55rem;">'
                f'<strong>초점 상태:</strong> {html.escape(str(best.get("focus_status", "-")))}'
                f'</div>'
                f'<div style="font-size:0.84rem;color:#475569;margin-top:0.35rem;"><strong>감성 태그</strong></div>'
                f'{_tags_chips_html(best.get("tags", []))}',
                unsafe_allow_html=True,
            )

    st.caption(
        "종합 점수는 구도·빛·색·기술 4개 점수의 단순 평균이 아니라, 촬영 의도·초점 상태를 반영한 AI 상대 평가 점수입니다. "
        f"· A컷: {DEFAULT_A_CUTOFF:.1f}점 이상 / B컷: {DEFAULT_B_CUTOFF:.1f}~{DEFAULT_A_CUTOFF:.1f}점 미만 / C컷(보류): {DEFAULT_B_CUTOFF:.1f}점 미만"
    )
    counts = summarize_cut_counts(graded)
    for col, grade in zip(st.columns(3), ("A컷", "B컷", "보류")):
        col.metric("C컷(보류)" if grade == "보류" else grade, f"{counts[grade]}장")

    csv_df = format_vision_results_for_csv(graded)
    col_send, col_dl = st.columns([1.6, 1.0])
    with col_send:
        if st.button("📊 이 결과를 '결과 보기'에 적용하고 이동", type="primary", width="stretch"):
            clean_vision = prepare_uploaded_dataframe(csv_df)
            thumbnails = _build_thumbnail_map(items, clean_vision)
            _reset_session_data()
            s.csv_uploader_nonce += 1
            s.prepared_df = clean_vision
            s.uploaded_file_sig = ("vision_eval", s.vision_signature)
            s.dropped_row_count = count_dropped_rows(csv_df, clean_vision)
            s.encoding_used = "utf-8"
            s.data_source = "vision"
            s.linked_vision_thumbnails = thumbnails
            s.vision_apply_notice = (
                f"사진 평가 결과({len(clean_vision)}장)를 '{TAB_RESULTS}'에 적용했습니다."
            )
            s.pending_active_tab = TAB_RESULTS
            st.rerun()
        st.caption(
            f"날짜별 묶음 통계와 AI 정리 리포트로 바로 이동합니다. "
            f"(기존 CSV가 열려 있어도 자동으로 교체되며, '{TAB_ASK}'도 함께 동기화됩니다.)"
        )
    with col_dl:
        st.download_button(
            "📥 평가 결과 CSV 다운로드",
            csv_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="vision_eval_results.csv",
            mime="text/csv",
            width="stretch",
        )
        st.caption(f"평가 결과를 백업하거나, '{TAB_RESULTS}'에서 나중에 다시 불러올 때 사용하세요.")

    if len(ranked) > 1:
        st.subheader("🖼️ 전체 평가 사진 순위별 비교")
        cols = st.columns(min(3, len(ranked)))
        for rank_idx, (_, row) in enumerate(ranked.iterrows()):
            grade_raw = str(row.get("cut_grade", "-"))
            score_val = row.get("final_score")
            score_text = "-" if score_val is None or pd.isna(score_val) else f"{float(score_val):.2f}점"
            with cols[rank_idx % len(cols)]:
                with st.container(border=True):
                    st.markdown(
                        f'<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:0.45rem;">'
                        f'<span style="font-weight:800;color:#0F172A;">#{rank_idx + 1} · {score_text}</span>'
                        f'{_grade_badge_html(grade_raw)}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                    matched = _match_uploaded_image(items, row)
                    if matched is not None:
                        try:
                            st.image(_orient_preview_image(matched[1]), caption=str(row.get("id", matched[0])), width="stretch")
                        except (ValueError, OSError, RuntimeError):
                            st.caption("미리보기를 표시할 수 없습니다.")
                    st.caption(
                        f"초점: {row.get('focus_status', '-')} | "
                        f"구도 {row.get('composition_score', '-')} · "
                        f"빛 {row.get('lighting_score', '-')} · "
                        f"색 {row.get('color_score', '-')} · "
                        f"기술 {row.get('technique_score', '-')}"
                    )
                    note_html = _vision_note_html(row)
                    if note_html:
                        st.markdown(note_html, unsafe_allow_html=True)
                    st.markdown(_tags_chips_html(row.get("tags", [])), unsafe_allow_html=True)

    with st.expander("📋 상세 점수 표 보기", expanded=False):
        st.dataframe(_format_table_for_display(ranked), hide_index=True, width="stretch")


def _load_csv(uploaded) -> pd.DataFrame | None:
    """잘못된 CSV는 탭 2에서만 중단하고 다른 탭을 계속 실행한다."""
    s = st.session_state
    if uploaded is None:
        if s.data_source == "vision" and s.prepared_df is not None:
            info_col, clear_col = st.columns([5, 1.2])
            info_col.info(
                f"📷 사진 평가에서 평가한 사진 결과({len(s.prepared_df)}장)를 분석 중입니다. "
                "다른 CSV를 업로드하면 자동으로 교체됩니다."
            )
            if clear_col.button("연동 해제", width="stretch"):
                _reset_session_data()
                st.rerun()
            return s.prepared_df
        if s.data_source == "sample_csv" and s.prepared_df is not None:
            info_col, clear_col = st.columns([5, 1.2])
            sample_label = "출사 샘플 CSV" if len(s.prepared_df) >= 100 else "기본 샘플 CSV"
            info_col.info(
                f"📂 {sample_label}({len(s.prepared_df)}장)를 분석 중입니다. "
                "내 CSV 파일을 업로드하면 자동으로 교체됩니다."
            )
            if clear_col.button("샘플 해제", width="stretch"):
                _reset_session_data()
                st.rerun()
            return s.prepared_df
        if s.uploaded_file_sig is not None or s.prepared_df is not None:
            _reset_session_data()
        _render_csv_empty_state()
        return None
    signature = (uploaded.name, hashlib.sha256(uploaded.getvalue()).hexdigest())
    if s.uploaded_file_sig == signature and s.prepared_df is not None:
        return s.prepared_df
    _reset_session_data()
    try:
        df_raw, encoding = _read_csv_with_cp949_fallback(uploaded)
    except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError, ValueError, OSError):
        st.error("CSV 파일을 읽을 수 없습니다. 비어 있지 않은 UTF-8 또는 CP949 CSV인지 확인해 주세요.")
        return None
    missing = validate_columns(df_raw)
    if missing:
        st.error(f"필수 컬럼이 없습니다: {', '.join(missing)}. 필요한 컬럼: {', '.join(REQUIRED_COLUMNS)}")
        return None
    try:
        clean = prepare_uploaded_dataframe(df_raw)
        dropped = count_dropped_rows(df_raw, clean)
    except (TypeError, ValueError, OverflowError):
        st.error("데이터 정제 중 오류가 발생했습니다. 점수, 날짜, 태그 형식을 확인해 주세요.")
        return None
    s.prepared_df = clean
    s.uploaded_file_sig = signature
    s.dropped_row_count = dropped
    s.encoding_used = encoding
    s.data_source = "csv"
    return clean


def _render_report(report: dict[str, Any]) -> None:
    level = report["risk_level"]
    label = {"low": "낮음", "medium": "보통", "high": "높음"}.get(level, "미확인")
    badge_cls = "pg-grade-risk-high" if level == "high" else ("pg-grade-c" if level == "medium" else "pg-grade-a")
    with st.container(border=True):
        h_col, b_col = st.columns([4, 1.4])
        with h_col:
            st.subheader("✨ AI 대표샷·C컷 정리 리포트")
        with b_col:
            st.markdown(
                f'<div style="text-align:right;margin-top:0.5rem;">'
                f'<span class="pg-badge {badge_cls}">정리 위험: {html.escape(label)}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        st.markdown(
            f'<div class="pg-summary-box">{html.escape(str(report["headline"]))}</div>',
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                st.markdown("**대표샷 선정 근거 및 활용 추천**")
                st.write(report["best_shot_summary"])
        with c2:
            with st.container(border=True):
                st.markdown("**B컷/C컷 정리 가이드**")
                st.write(report["cleanup_advice"])
        st.markdown("**핵심 발견**")
        for item in report["findings"]:
            st.write("•", item)
        if level == "high":
            st.warning(f"정리 위험 수준: {label} — 삭제 전 직접 확인해 주세요.")
        else:
            st.caption("AI 조언은 참고용이며, 사진은 자동으로 삭제되지 않습니다.")


def _render_dashboard_tab(
    selected_criteria: dict[str, list[str]],
    criteria_summary: str = "",
    show_sidebar_filters: bool = True,
) -> dict[str, Any] | None:
    s = st.session_state
    st.subheader("대시보드 & AI 리포트")
    if s.vision_apply_notice:
        st.success(s.vision_apply_notice)
        s.vision_apply_notice = None
    st.caption(f"사진 분석 CSV 또는 {TAB_EVAL} 결과를 날짜별 묶음으로 정리하고, A/B/C컷 통계와 AI 정리 리포트를 확인하세요.")
    _render_criteria_summary_bar(selected_criteria, criteria_summary, key_suffix="results")
    uploaded = st.file_uploader(
        "사진 분석 CSV 파일을 드래그 앤 드롭하세요",
        type=["csv"],
        key=f"csv_uploader_{s.csv_uploader_nonce}",
    )
    st.caption(
        f"필수 컬럼: {', '.join(REQUIRED_COLUMNS)} · UTF-8 권장 (CP949 자동 복구 지원)"
    )
    sample_bytes = _load_sample_csv_bytes()
    if sample_bytes is not None:
        sample_load_col, sample_dl_col = st.columns(2)
        with sample_load_col:
            if st.button("📂 샘플 CSV 바로 불러오기 (14장)", width="stretch"):
                try:
                    sample_raw = pd.read_csv(io.BytesIO(sample_bytes), encoding="utf-8")
                    sample_clean = prepare_uploaded_dataframe(sample_raw)
                    _reset_session_data()
                    s.csv_uploader_nonce += 1
                    s.prepared_df = sample_clean
                    s.uploaded_file_sig = ("sample_csv", hashlib.sha256(sample_bytes).hexdigest())
                    s.dropped_row_count = count_dropped_rows(sample_raw, sample_clean)
                    s.encoding_used = "utf-8"
                    s.data_source = "sample_csv"
                    st.rerun()
                except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError, ValueError, OSError):
                    st.error("기본 샘플 CSV를 불러오지 못했습니다.")
        with sample_dl_col:
            st.download_button(
                "📥 샘플 CSV 다운로드",
                sample_bytes,
                file_name="sample_photos.csv",
                mime="text/csv",
                width="stretch",
            )
    sample_100_bytes = _load_sample_csv_bytes(SAMPLE_CSV_100_PATH)
    if sample_100_bytes is not None:
        s100_load_col, s100_dl_col = st.columns(2)
        with s100_load_col:
            if st.button("📂 출사 샘플 바로 불러오기 (100장)", width="stretch"):
                try:
                    sample_raw = pd.read_csv(io.BytesIO(sample_100_bytes), encoding="utf-8")
                    sample_clean = prepare_uploaded_dataframe(sample_raw)
                    _reset_session_data()
                    s.csv_uploader_nonce += 1
                    s.prepared_df = sample_clean
                    s.uploaded_file_sig = ("sample_csv_100", hashlib.sha256(sample_100_bytes).hexdigest())
                    s.dropped_row_count = count_dropped_rows(sample_raw, sample_clean)
                    s.encoding_used = "utf-8"
                    s.data_source = "sample_csv"
                    st.rerun()
                except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError, ValueError, OSError):
                    st.error("100장 출사 샘플 CSV를 불러오지 못했습니다.")
        with s100_dl_col:
            st.download_button(
                "📥 100장 샘플 다운로드",
                sample_100_bytes,
                file_name="sample_photos_100.csv",
                mime="text/csv",
                width="stretch",
            )
    clean = _load_csv(uploaded)
    if clean is None:
        return None
    if s.encoding_used == "cp949":
        st.warning("CP949 인코딩으로 읽었습니다. UTF-8 저장을 권장합니다.")
    if s.dropped_row_count:
        st.warning(f"점수 누락·형식 오류 행 {s.dropped_row_count}건을 제외했습니다.")
    if clean.empty:
        st.warning("유효한 점수 데이터가 없습니다. final_score 값을 확인해 주세요.")
        return None

    # 필터 상태는 영구 세션 키에 보존하고, 사이드바 위젯은 '결과 보기' 탭에서만 렌더링한다.
    if s.a_cutoff_filter <= s.b_cutoff_filter:
        s.a_cutoff_filter = DEFAULT_A_CUTOFF
        s.b_cutoff_filter = DEFAULT_B_CUTOFF
        s.cutoff_reset_warning = True

    gap = s.gap_days_filter
    sessions_df = group_photo_sessions(clean, gap_days=gap)
    options = get_available_sessions(sessions_df)
    if s.session_filter not in options:
        s.session_filter = ALL_SESSIONS
    session = s.session_filter
    session_df = filter_by_session(sessions_df, selected_session=session)

    a = s.a_cutoff_filter
    b = s.b_cutoff_filter
    min_score = s.min_score_filter
    tags = get_available_tags(session_df)
    if s.tag_filter not in tags:
        s.tag_filter = ALL_TAGS
    selected_tag = s.tag_filter

    if show_sidebar_filters:
        s._ui_gap_days_filter = gap
        s._ui_session_filter = session
        s._ui_a_cutoff_filter = a
        s._ui_b_cutoff_filter = b
        s._ui_min_score_filter = min_score
        s._ui_tag_filter = selected_tag

        with st.sidebar.expander("📅 날짜별 묶음 설정", expanded=True):
            st.slider(
                "묶음 기준 간격(일)",
                1,
                14,
                key="_ui_gap_days_filter",
                on_change=_on_gap_days_change,
            )
            st.selectbox(
                "날짜 묶음 선택",
                options=options,
                key="_ui_session_filter",
                on_change=_on_session_change,
            )

        with st.sidebar.expander("✂️ A컷/B컷 선별 기준", expanded=True):
            st.slider(
                "A컷 기준 점수 (이상)",
                0.0,
                10.0,
                step=0.1,
                key="_ui_a_cutoff_filter",
                on_change=_sync_cutoff_thresholds,
            )
            st.slider(
                "B컷 기준 점수 (이상)",
                0.0,
                10.0,
                step=0.1,
                key="_ui_b_cutoff_filter",
                on_change=_sync_cutoff_thresholds,
            )
            if s.cutoff_reset_warning:
                st.warning("A컷 기준은 B컷 기준보다 높아야 합니다. 기본값(8.0 / 6.0)으로 되돌렸습니다.")

        with st.sidebar.expander("🔎 분석 필터", expanded=True):
            st.slider(
                "최소 종합 점수",
                0.0,
                10.0,
                step=0.1,
                key="_ui_min_score_filter",
                on_change=_on_min_score_change,
            )
            st.selectbox(
                "감성 태그 선택",
                options=tags,
                key="_ui_tag_filter",
                on_change=_on_tag_change,
            )
            if selected_tag in TAG_GLOSSARY:
                st.caption(f"선택 태그 의미: {TAG_GLOSSARY[selected_tag]}")

    filtered = filter_analyses(session_df, min_score=min_score, selected_tag=selected_tag)
    graded = assign_cut_grades(filtered, a_cutoff=a, b_cutoff=b)
    counts = summarize_cut_counts(graded)
    summary = summarize_photo_dashboard(filtered)
    signature = (s.uploaded_file_sig, gap, session, a, b, min_score, selected_tag, criteria_summary)
    if s.report_signature != signature:
        s.report_signature = signature
        s.culling_report = None
        s.report_error = None
    st.caption(
        f"{session} | A컷: {a:.1f}점 이상 · B컷: {b:.1f}~{a:.1f}점 미만 · C컷(보류): {b:.1f}점 미만 "
        "· 기준·필터는 왼쪽 사이드바에서 조절할 수 있습니다."
    )
    if summary["total_photos"] > 0 and summary["valid_date_count"] < summary["total_photos"]:
        missing_dates = summary["total_photos"] - summary["valid_date_count"]
        st.caption(
            f"ℹ️ EXIF 촬영일이 없는 사진 {missing_dates}장은 '날짜 미상'으로 분류됩니다. "
            "날짜별 묶음이 필요하면 CSV의 `captured_at` 열에 촬영일을 직접 입력해 주세요."
        )

    avg = "-" if not summary["total_photos"] else f"{summary['avg_score']:.2f}점"
    kpi_items = [
        ("필터링된 사진 수", f"{summary['total_photos']:,}장"),
        ("평균 종합 점수", avg),
        ("촬영일 유효 건수", f"{summary['valid_date_count']:,}건"),
        ("A컷 (대표샷)", f"{counts['A컷']:,}장"),
        ("B컷 (무난함)", f"{counts['B컷']:,}장"),
        ("C컷 (보류·정리 후보)", f"{counts['보류']:,}장"),
    ]
    for row_items in (kpi_items[:3], kpi_items[3:]):
        for col, (label, value) in zip(st.columns(3), row_items):
            col.markdown(
                f'<div class="pg-kpi-card">'
                f'  <div class="pg-kpi-label">{html.escape(label)}</div>'
                f'  <div class="pg-kpi-value">{html.escape(value)}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    if graded.empty:
        st.warning("현재 필터 조건에 해당하는 사진이 없습니다. 필터 범위를 넓혀 주세요.")
        return None

    best = _filter_representative_shots(graded, top_n=3)
    candidates = get_c_cut_candidates(graded)
    vision_thumbs: dict[str, str] = s.linked_vision_thumbnails if s.data_source == "vision" else {}
    show_vision_thumbs = bool(vision_thumbs)
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown('<div class="pg-card-title">⭐ 추천 대표샷 TOP 3</div>', unsafe_allow_html=True)
            if best.empty:
                st.info("현재 조건에서 A/B컷 기준을 통과한 대표샷이 없습니다.")
            elif show_vision_thumbs:
                _render_thumbnail_card_list(best, vision_thumbs, show_rank=True)
            else:
                st.dataframe(
                    _format_table_for_display(best, columns=COMPACT_DASHBOARD_COLUMNS),
                    hide_index=True,
                    width="stretch",
                )
            st.download_button(
                "대표샷 CSV 다운로드",
                best.to_csv(index=False).encode("utf-8-sig"),
                "best_shots.csv",
                "text/csv",
                disabled=best.empty,
            )
    with right:
        with st.container(border=True):
            st.markdown('<div class="pg-card-title">🗂️ C컷 정리 후보</div>', unsafe_allow_html=True)
            st.caption(f"정리 후보 {len(candidates)}장 (자동 삭제하지 않습니다.)")
            if candidates.empty:
                st.info("현재 조건에 해당하는 C컷(보류) 사진이 없습니다.")
            elif show_vision_thumbs:
                _render_thumbnail_card_list(candidates, vision_thumbs, show_rank=False)
            else:
                st.dataframe(
                    _format_table_for_display(candidates, columns=COMPACT_DASHBOARD_COLUMNS),
                    hide_index=True,
                    width="stretch",
                )
            st.download_button(
                "C컷 정리 후보 CSV 다운로드",
                candidates.to_csv(index=False).encode("utf-8-sig"),
                "c_cut_candidates.csv",
                "text/csv",
                disabled=candidates.empty,
            )

    context = build_culling_summary(
        graded,
        summary,
        counts,
        session_label=session,
        culling_criteria=criteria_summary,
        a_cutoff=a,
        b_cutoff=b,
    )
    run = st.button("✨ AI 대표샷·C컷 정리 리포트 생성", type="primary")
    retry = False
    if s.report_error:
        retry = st.button("다시 시도 (AI 리포트)")
    if run or retry:
        s.report_error = None
        s.culling_report = None
        try:
            with st.spinner("AI 정리 리포트를 생성하고 있습니다..."):
                report, usage = request_culling_report(context)
                _record_usage("JSON 리포트", usage)
                s.culling_report = report
        except Exception as exc:
            s.report_error = _api_error_message(exc)
            st.rerun()
    if s.report_error:
        st.error(s.report_error)
    if s.culling_report is not None:
        _render_report(s.culling_report)

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown('<div class="pg-card-title">🏷️ 상위 감성 태그 평균 점수 (TOP 5)</div>', unsafe_allow_html=True)
            tag_data = summary["tags_df"]
            if tag_data.empty:
                st.info("2회 이상 등장한 태그가 없습니다.")
            else:
                st.bar_chart(
                    tag_data,
                    x="tag",
                    y="avg_score",
                    x_label="감성 태그",
                    y_label="평균 점수",
                    horizontal=True,
                )
            st.caption("나의 강점 분석 — 최소 2회 이상 등장한 감성 태그의 평균 점수 TOP 5입니다.")
    with c2:
        with st.container(border=True):
            st.markdown('<div class="pg-card-title">📈 월별 평균 점수 추이</div>', unsafe_allow_html=True)
            monthly = summary["monthly_df"]
            if monthly.empty:
                st.info("표시할 월별 추이 데이터가 없습니다.")
            else:
                st.line_chart(monthly, x="year_month", y="avg_score", x_label="촬영 월", y_label="평균 점수")

    present_tags = _collect_present_tags(graded)
    with st.expander("감성 태그 의미 가이드"):
        tab_mine, tab_all = st.tabs(["내 사진에 등장한 태그", "전체 태그 사전"])
        with tab_mine:
            matched_glossary = [(t, TAG_GLOSSARY[t]) for t in present_tags if t in TAG_GLOSSARY]
            if not matched_glossary:
                st.caption("현재 사진에 기본 사전으로 설명할 감성 태그가 없습니다.")
            else:
                for tag, description in matched_glossary:
                    st.markdown(f"**{tag}**: {description}")
        with tab_all:
            for tag, description in TAG_GLOSSARY.items():
                st.markdown(f"**{tag}**: {description}")

    st.subheader("상세 분석 및 A/B/C컷 판정 목록")
    detailed_view = _format_table_for_display(graded)
    if show_vision_thumbs:
        detailed_view = _attach_thumbnail_column(detailed_view, graded, vision_thumbs)
        st.caption("썸네일을 더블클릭하면 크게 확대해서 볼 수 있습니다. (다운로드 CSV에는 이미지 데이터가 포함되지 않습니다.)")
        st.dataframe(
            detailed_view,
            hide_index=True,
            width="stretch",
            row_height=56,
            column_config={
                "미리보기": st.column_config.ImageColumn(
                    "미리보기",
                    width="small",
                    help="더블클릭하면 크게 확대됩니다.",
                ),
            },
        )
    else:
        st.dataframe(detailed_view, hide_index=True, width="stretch")
    with st.expander("🔍 AI에 전달되는 요약 데이터 확인 (개인정보 제외)", expanded=False):
        st.json(context)
    return context


def _build_chat_starter_prompts(context: dict[str, Any] | None) -> list[str]:
    """현재 평가 요약 데이터에 맞춘 추천 질문 3개를 생성한다(데이터가 없으면 기본 질문 반환)."""
    if not isinstance(context, dict):
        return list(CHAT_STARTER_PROMPTS)
    try:
        total = int(context.get("total_photos") or 0)
        a_cut = int(context.get("a_cut_count") or 0)
        b_cut = int(context.get("b_cut_count") or 0)
        c_cut = int(context.get("c_cut_count") or 0)
    except (TypeError, ValueError):
        return list(CHAT_STARTER_PROMPTS)
    if total <= 0:
        return list(CHAT_STARTER_PROMPTS)

    prompts: list[str] = []
    if a_cut >= 2:
        prompts.append(f"A컷 {a_cut}장 중 대표로 올릴 첫 장을 추천해 줘")
    elif a_cut == 1:
        prompts.append("A컷 대표샷이 선정된 이유는?")
    elif b_cut >= 1:
        prompts.append(f"A컷이 없는데 B컷 {b_cut}장 중 가장 나은 사진은?")
    else:
        prompts.append("전체 점수가 낮았는데 어떤 점부터 보완할까?")

    c_samples = context.get("c_cut_samples") or []
    focus_values = [
        str(sample.get("focus_status") or "").strip()
        for sample in c_samples
        if isinstance(sample, dict)
    ]
    if c_cut >= 1 and any(("초점 이탈" in fv or "흔들" in fv) for fv in focus_values):
        if c_cut >= 2:
            prompts.append(f"보류(C컷) {c_cut}장 중 초점 이탈 사진은 왜 낮았나요?")
        else:
            prompts.append("초점 이탈로 보류된 사진은 왜 점수가 낮았나요?")
    elif c_cut >= 1 and any(fv in ("미세 앞핀", "미세 뒤핀") for fv in focus_values):
        prompts.append(f"보류(C컷) {c_cut}장의 초점·구도 아쉬운 점 정리해 줘")
    elif c_cut >= 1:
        prompts.append(f"보류(C컷) {c_cut}장은 왜 점수가 낮았나요?")
    elif b_cut >= 1:
        prompts.append(f"B컷 {b_cut}장을 A컷으로 올릴 보완 포인트는?")

    raw_top_tags = context.get("top_tags") or []
    first_tag = ""
    if raw_top_tags:
        candidate = raw_top_tags[0]
        if isinstance(candidate, dict):
            candidate = candidate.get("tag", "")
        if isinstance(candidate, str):
            first_tag = " ".join(candidate.strip().split())[:20]
    if first_tag:
        prompts.append(f"'#{first_tag}' 태그 사진의 강점을 살리는 촬영 팁은?")

    for fallback in CHAT_STARTER_PROMPTS:
        if len(prompts) >= 3:
            break
        if fallback not in prompts:
            prompts.append(fallback)
    return prompts[:3]


def _render_chat_tab(
    context: dict[str, Any] | None,
    signature: Any,
    selected_criteria: dict[str, list[str]],
    criteria_summary: str = "",
) -> None:
    s = st.session_state
    # 파일·필터 변경 시 기존 대화를 말없이 지우지 않고 사용자에게 선택권을 준다 (#54).
    if signature != s.chat_context_signature:
        if len(s.messages) > 1:
            s.chat_context_changed = True
        else:
            s.chat_context_changed = False
        s.chat_context_signature = signature

    title, reset = st.columns([5, 1.3])
    title.subheader("AI Culling Q&A 어시스턴트")
    reset.button("대화 초기화", on_click=_reset_chat_messages, width="stretch")

    if context is None:
        st.markdown('<span class="pg-context-pill">현재 분석 맥락: 없음 (일반 사진 선별 Q&A)</span>', unsafe_allow_html=True)
    else:
        st.markdown(
            f'<span class="pg-context-pill">현재 분석 맥락: {html.escape(str(context["session_label"]))} · {int(context["total_photos"])}장</span>',
            unsafe_allow_html=True,
        )
    _render_criteria_summary_bar(selected_criteria, criteria_summary, key_suffix="ask")
    st.info(
        "**다루는 범위**: 앞 탭(`사진 평가`·`결과 보기`)에서 넘어온 **익명화된 평가 요약 데이터**"
        "(등급별 장수·평균 점수·감성 태그·대표샷 TOP 3·C컷 샘플) 해석, 사진 선별 기준 및 촬영 개선 팁\n\n"
        "**범위 외(미지원)**: 원본 이미지 직접 확인, 전체 개별 사진 목록/원본 파일명 조회, "
        "**서비스 기능·사용법·설정·오류 문의** (앱 사용법은 각 화면의 안내 문구와 문서를 참고해 주세요.)\n\n"
        "사진을 다시 첨부하지 말고 바로 질문해 주세요. "
        "(LIVE 모드에서는 질문·대화 내역이 외부 AI로 전송되므로 개인정보는 입력하지 마세요.)"
    )

    if s.chat_context_changed:
        warn_col, btn_col = st.columns([4.5, 1.5])
        warn_col.warning("분석 대상(파일·필터·선별 기준)이 변경되었습니다. 이전 대화는 유지 중이며, 필요 시 새 맥락으로 초기화할 수 있습니다.")
        if btn_col.button("새 맥락으로 초기화", width="stretch"):
            _reset_chat_messages()
            st.rerun()

    if len(s.messages) <= 1 and not s.chat_error:
        starter_prompts = _build_chat_starter_prompts(context)
        st.caption("추천 질문:")
        for col, starter in zip(st.columns(len(starter_prompts)), starter_prompts):
            if col.button(starter, width="stretch"):
                s.pending_chat_prompt = starter
                st.rerun()

    for message in s.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    retry = False
    if s.chat_error:
        st.error(s.chat_error)
        retry = st.button("다시 시도 (챗봇)")

    typed_prompt = st.chat_input(
        "평가 요약 결과나 사진 선별 기준·촬영 팁을 질문해 보세요",
        disabled=bool(s.chat_error),
        max_chars=2000,
    )
    active_prompt = s.pending_chat_prompt
    if active_prompt:
        s.pending_chat_prompt = None
    elif typed_prompt and typed_prompt.strip():
        active_prompt = typed_prompt.strip()

    if active_prompt:
        s.messages.append({"role": "user", "content": active_prompt})
        with st.chat_message("user"):
            st.write(active_prompt)
    if active_prompt or retry:
        try:
            # 초기 UI 안내 메시지는 실제 API 대화에 포함하지 않는다.
            with st.spinner("AI 답변을 생성하고 있습니다..."):
                reply, usage = request_ai_reply(s.messages[1:], summary_context=context)
                _record_usage("챗봇", usage)
                s.messages.append({"role": "assistant", "content": reply})
                s.chat_error = None
        except Exception as exc:
            s.chat_error = _api_error_message(exc)
        st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="사진 Culling AI 대시보드",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _inject_custom_css()
    _init_session_state()

    try:
        if is_mock_mode():
            mode_label = "🟡 MOCK 모드"
            mode_cls = "pg-mode-pill pg-mode-mock"
        else:
            mode_label = f"🟢 LIVE API · {get_active_model()}"
            mode_cls = "pg-mode-pill pg-mode-live"
    except (ValueError, RuntimeError):
        mode_label = "⚠️ API 모드 설정 오류"
        mode_cls = "pg-mode-pill pg-mode-err"

    st.markdown(
        f'<div class="pg-hero">'
        f'  <div>'
        f'    <h1 class="pg-hero-title">사진 Culling AI 대시보드</h1>'
        f'    <p class="pg-hero-sub">여행·출사 사진의 대표샷을 빠르게 고르고, 정리 후보와 AI 해설을 한 번에 확인하세요.</p>'
        f'  </div>'
        f'  <span class="{mode_cls}">{html.escape(mode_label)}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    s = st.session_state
    if s.pending_active_tab in (TAB_EVAL, TAB_RESULTS, TAB_ASK):
        s[MAIN_TAB_KEY] = s.pending_active_tab
        s.pending_active_tab = None

    vision, dashboard, chat = st.tabs(
        [TAB_EVAL, TAB_RESULTS, TAB_ASK],
        key=MAIN_TAB_KEY,
        on_change="rerun",
    )
    active_tab = s.get(MAIN_TAB_KEY, TAB_EVAL)
    with vision:
        _render_vision_tab()
    selected_criteria = _get_selected_genre_criteria()
    criteria_summary = build_genre_criteria_hint(selected_criteria)
    with dashboard:
        context = _render_dashboard_tab(
            selected_criteria,
            criteria_summary,
            show_sidebar_filters=(active_tab == TAB_RESULTS),
        )
    with chat:
        chat_context = context
        chat_signature = s.report_signature if context is not None else None
        if chat_context is None:
            chat_context, chat_signature = _build_vision_chat_context(criteria_summary)
        _render_chat_tab(chat_context, chat_signature, selected_criteria, criteria_summary)
    _render_token_monitor(mode_label)


if __name__ == "__main__":
    main()
