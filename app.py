# -*- coding: utf-8 -*-
"""13주차 사진 Culling 대시보드: UI, 상태 관리 및 API 오류 방어.

실행: python -m streamlit run app.py
데이터 정제, 등급 계산, 세션 분할 및 LLM 호출은 backend에 위임한다.
"""
from __future__ import annotations

import hashlib
import io
import json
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
INITIAL_ASSISTANT_MESSAGE = (
    "안녕하세요! 사진 선별 기준이나 감성 태그, C컷 정리 방법을 질문해 주세요. "
    "CSV를 업로드하면 선택된 출사/여행 묶음의 집계를 바탕으로 답변합니다."
)


def _init_session_state() -> None:
    """기존 9개 및 13주차 필수 키, 오류 복구용 상태를 최초 1회 초기화한다."""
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
    if "report_signature" not in st.session_state:
        st.session_state.report_signature = None
    if "report_error" not in st.session_state:
        st.session_state.report_error = None
    if "chat_error" not in st.session_state:
        st.session_state.chat_error = None
    if "chat_context_signature" not in st.session_state:
        st.session_state.chat_context_signature = None
    if "data_source" not in st.session_state:
        st.session_state.data_source = "none"
    for widget_key in GENRE_WIDGET_KEYS.values():
        if widget_key not in st.session_state:
            st.session_state[widget_key] = []


def _reset_genre_criteria() -> None:
    """장르별 선별 기준 선택 상태를 초기화한다."""
    for widget_key in GENRE_WIDGET_KEYS.values():
        st.session_state[widget_key] = []


def _get_selected_genre_criteria() -> dict[str, list[str]]:
    """세션 상태에서 현재 선택된 장르별 선별 기준 딕셔너리를 수집한다."""
    return {
        genre: list(st.session_state.get(widget_key) or [])
        for genre, widget_key in GENRE_WIDGET_KEYS.items()
    }


def _render_genre_criteria_panel() -> tuple[dict[str, list[str]], str]:
    """혼합 앨범 대응용 장르별 선별 기준 설정 UI를 렌더링한다."""
    with st.expander("⚙️ 장르별 선별 기준 설정 (선택 · 혼합 앨범 대응)", expanded=False):
        st.caption(
            "여행·출사 사진에 여러 장르가 섞여 있을 때, 각 장르별로 우선 적용할 기준을 복수 선택하세요."
        )
        genres = list(GENRE_CRITERIA_OPTIONS.keys())
        tabs = st.tabs([GENRE_TAB_LABELS.get(genre, genre) for genre in genres])
        for tab, genre in zip(tabs, genres):
            with tab:
                st.pills(
                    f"{genre} 사진 우선 기준 (복수 선택)",
                    options=list(GENRE_CRITERIA_OPTIONS[genre]),
                    selection_mode="multi",
                    key=GENRE_WIDGET_KEYS[genre],
                )

        selected = _get_selected_genre_criteria()
        criteria_summary = build_genre_criteria_hint(selected)
        info_col, btn_col = st.columns([5, 2])
        with info_col:
            if criteria_summary:
                st.caption(f"현재 적용 기준: {criteria_summary}")
            else:
                st.caption("현재 미설정 — 기본 균형 기준으로 평가합니다.")
        with btn_col:
            st.button("기준 초기화", on_click=_reset_genre_criteria, disabled=not criteria_summary)
        return selected, criteria_summary


def _reset_chat_messages() -> None:
    st.session_state.messages = [{"role": "assistant", "content": INITIAL_ASSISTANT_MESSAGE}]
    st.session_state.chat_error = None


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
    s.session_filter = ALL_SESSIONS
    s.gap_days_filter = 7
    s.culling_report = None
    s.report_signature = None
    s.report_error = None
    s.data_source = "none"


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
        "output_tokens": int(usage["output_tokens"]),
    })


def _render_token_monitor(mode_label: str) -> None:
    st.sidebar.divider()
    st.sidebar.subheader("세션 토큰 모니터")
    st.sidebar.caption(mode_label)
    logs = st.session_state.token_usage_log
    st.sidebar.metric("사용량이 반환된 기능 호출 수", len(logs))
    st.sidebar.metric("누적 입력 토큰", sum(row["input_tokens"] for row in logs))
    st.sidebar.metric("누적 출력 토큰", sum(row["output_tokens"] for row in logs))
    st.sidebar.caption("Vision은 여러 장의 합산 usage를 1건으로 기록합니다. "
                       "실패·내부 재시도 등 usage가 반환되지 않은 API 호출은 집계할 수 없습니다.")
    if logs:
        with st.sidebar.expander("기능별 토큰 사용 기록"):
            st.dataframe(logs, hide_index=True)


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


def _render_vision_tab(selected_criteria: dict[str, list[str]]) -> None:
    s = st.session_state
    st.subheader("사진에서 바로 대표샷 찾기")
    st.caption("최대 5장까지 평가합니다. LIVE 모드에서는 사진과 촬영 의도가 외부 AI 서비스로 전송됩니다.")
    uploaded = st.file_uploader(
        "사진 파일 업로드 (최대 5장, JPG/PNG/WEBP)",
        type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True,
    )
    hint = st.text_input("촬영 의도 (선택)", placeholder="예: 자연스러운 인물 표정, 여행 기록", max_chars=500)
    combined_hint = build_genre_criteria_hint(selected_criteria, custom_hint=hint)
    if len(uploaded) > MAX_PHOTOS:
        s.vision_signature = None
        s.vision_eval_df = None
        s.vision_errors = []
        s.vision_error = None
        st.warning(f"한 번에 최대 {MAX_PHOTOS}장까지 평가할 수 있습니다.")
        return

    items = [(file.name, file.getvalue()) for file in uploaded]
    signature = (tuple((name, hashlib.sha256(raw).hexdigest()) for name, raw in items), combined_hint)
    if signature != s.vision_signature:
        s.vision_signature = signature
        s.vision_eval_df = None
        s.vision_errors = []
        s.vision_error = None
    if not items:
        st.info("사진을 업로드하면 AI 대표샷 평가를 실행할 수 있습니다.")
        return

    run = st.button("AI 대표샷 평가 실행")
    retry = False
    if s.vision_error:
        retry = st.button("다시 시도 (사진 평가)")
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
    st.subheader("⭐ 1등 대표샷 하이라이트")
    left, right = st.columns([1, 2])
    with left:
        matched_best = _match_uploaded_image(items, best)
        if matched_best is not None:
            try:
                st.image(_orient_preview_image(matched_best[1]), caption=matched_best[0], width=300)
            except (ValueError, OSError, RuntimeError):
                st.warning("대표샷 미리보기를 표시할 수 없습니다.")
        else:
            st.info("대표샷 ID와 원본 파일을 일치시킬 수 없어 썸네일을 생략했습니다.")
    with right:
        for cols, fields in [
            (st.columns(3), [("종합", "final_score"), ("구도", "composition_score"), ("빛", "lighting_score")]),
            (st.columns(2), [("색", "color_score"), ("기술", "technique_score")]),
        ]:
            for col, (label, key) in zip(cols, fields):
                value = best.get(key)
                col.metric(label, "-" if value is None or pd.isna(value) else f"{value:.2f}점")
        st.write("초점 상태:", best.get("focus_status", "-"))
        st.write("감성 태그:", ", ".join(best.get("tags", [])) or "-")
    st.caption("A컷: 8점 이상 / B컷: 6점 이상 8점 미만 / C컷(보류): 6점 미만")
    counts = summarize_cut_counts(graded)
    for col, grade in zip(st.columns(3), ("A컷", "B컷", "보류")):
        col.metric("C컷(보류)" if grade == "보류" else grade, f"{counts[grade]}장")

    if len(ranked) > 1:
        st.subheader("🖼️ 전체 평가 사진 순위별 비교")
        cols = st.columns(min(3, len(ranked)))
        for rank_idx, (_, row) in enumerate(ranked.iterrows()):
            grade_raw = str(row.get("cut_grade", "-"))
            grade_label = "C컷(보류)" if grade_raw == "보류" else grade_raw
            score_val = row.get("final_score")
            score_text = "-" if score_val is None or pd.isna(score_val) else f"{float(score_val):.2f}점"
            with cols[rank_idx % len(cols)]:
                with st.container(border=True):
                    st.markdown(f"**#{rank_idx + 1} · {grade_label} ({score_text})**")
                    matched = _match_uploaded_image(items, row)
                    if matched is not None:
                        try:
                            st.image(_orient_preview_image(matched[1]), caption=str(row.get("id", matched[0])), width=260)
                        except (ValueError, OSError, RuntimeError):
                            st.caption("미리보기를 표시할 수 없습니다.")
                    st.caption(
                        f"초점: {row.get('focus_status', '-')} | "
                        f"구도 {row.get('composition_score', '-')} · "
                        f"빛 {row.get('lighting_score', '-')} · "
                        f"색 {row.get('color_score', '-')} · "
                        f"기술 {row.get('technique_score', '-')}"
                    )
                    st.caption(f"태그: {', '.join(row.get('tags', [])) or '-'}")

    st.dataframe(ranked, hide_index=True)

    csv_df = format_vision_results_for_csv(graded)
    col_dl, col_send = st.columns(2)
    with col_dl:
        st.download_button(
            "📥 평가 결과 CSV 다운로드",
            csv_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="vision_eval_results.csv",
            mime="text/csv",
        )
    with col_send:
        if st.button("📊 이 결과를 출사 묶음 & AI 리포트(탭 2)에 적용"):
            clean_vision = prepare_uploaded_dataframe(csv_df)
            _reset_session_data()
            s.prepared_df = clean_vision
            s.uploaded_file_sig = ("vision_eval", s.vision_signature)
            s.dropped_row_count = count_dropped_rows(csv_df, clean_vision)
            s.encoding_used = "utf-8"
            s.data_source = "vision"
            st.success("탭 2('📊 출사/여행 묶음 & AI 리포트')에 적용되었습니다! 상단 탭 2를 눌러 확인하세요.")


def _load_csv(uploaded) -> pd.DataFrame | None:
    """잘못된 CSV는 탭 2에서만 중단하고 다른 탭을 계속 실행한다."""
    s = st.session_state
    if uploaded is None:
        if s.data_source == "vision" and s.prepared_df is not None:
            info_col, clear_col = st.columns([5, 1])
            info_col.info(
                f"📷 탭 1에서 평가한 사진 결과({len(s.prepared_df)}장)를 분석 중입니다. "
                "다른 CSV를 업로드하면 자동으로 교체됩니다."
            )
            if clear_col.button("연동 해제"):
                _reset_session_data()
                st.rerun()
            return s.prepared_df
        if s.uploaded_file_sig is not None or s.prepared_df is not None:
            _reset_session_data()
        st.info("CSV를 업로드하면 출사/여행 묶음 분석이 시작됩니다.")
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
    st.subheader("✨ AI 대표샷·C컷 정리 리포트")
    st.write(report["headline"])
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**대표샷 선정 근거 및 활용 추천**")
        st.write(report["best_shot_summary"])
    with c2:
        st.markdown("**B컷/C컷 정리 가이드**")
        st.write(report["cleanup_advice"])
    st.markdown("**핵심 발견**")
    for item in report["findings"]:
        st.write("•", item)
    level = report["risk_level"]
    label = {"low": "낮음", "medium": "보통", "high": "높음"}.get(level, "미확인")
    if level == "high":
        st.warning(f"정리 위험 수준: {label} — 삭제 전 직접 확인해 주세요.")
    else:
        st.info(f"정리 위험 수준: {label} — AI 조언은 참고용입니다.")


def _render_dashboard_tab(criteria_summary: str = "") -> dict[str, Any] | None:
    s = st.session_state
    uploaded = st.file_uploader("사진 분석 CSV 파일을 드래그 앤 드롭하세요", type=["csv"])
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

    st.sidebar.header("출사/여행 묶음")
    gap = st.sidebar.slider("묶음 기준 간격(일)", 1, 14, key="gap_days_filter")
    sessions_df = group_photo_sessions(clean, gap_days=gap)
    options = get_available_sessions(sessions_df)
    if s.session_filter not in options:
        s.session_filter = ALL_SESSIONS
    session = st.sidebar.selectbox("출사/여행 묶음 선택", options=options, key="session_filter")
    session_df = filter_by_session(sessions_df, selected_session=session)

    st.sidebar.header("A컷/B컷 선별 기준")
    a = st.sidebar.slider("A컷 기준 점수 (이상)", 0.0, 10.0, step=0.5, key="a_cutoff_filter")
    b = st.sidebar.slider("B컷 기준 점수 (이상)", 0.0, 10.0, step=0.5, key="b_cutoff_filter")
    if a <= b:
        st.sidebar.warning("A컷 기준은 B컷 기준보다 높아야 합니다. 기본값(8.0 / 6.0)을 적용합니다.")
        a, b = DEFAULT_A_CUTOFF, DEFAULT_B_CUTOFF
    st.sidebar.header("분석 필터")
    min_score = st.sidebar.slider("최소 종합 점수", 0.0, 10.0, step=0.5, key="min_score_filter")
    tags = get_available_tags(session_df)
    if s.tag_filter not in tags:
        s.tag_filter = ALL_TAGS
    selected_tag = st.sidebar.pills("감성 태그 선택", options=tags, selection_mode="single", key="tag_filter") or ALL_TAGS
    if selected_tag in TAG_GLOSSARY:
        st.sidebar.caption(f"선택 태그 의미: {TAG_GLOSSARY[selected_tag]}")

    filtered = filter_analyses(session_df, min_score=min_score, selected_tag=selected_tag)
    graded = assign_cut_grades(filtered, a_cutoff=a, b_cutoff=b)
    counts = summarize_cut_counts(graded)
    summary = summarize_photo_dashboard(filtered)
    signature = (s.uploaded_file_sig, gap, session, a, b, min_score, selected_tag, criteria_summary)
    if s.report_signature != signature:
        s.report_signature = signature
        s.culling_report = None
        s.report_error = None
    st.caption(f"{session} | A컷: {a:.1f}점 이상 · B컷: {b:.1f}~{a:.1f}점 미만 · C컷: {b:.1f}점 미만")
    avg = "-" if not summary["total_photos"] else f"{summary['avg_score']:.2f}점"
    for col, (label, value) in zip(st.columns(6), [
        ("필터링된 사진 수", f"{summary['total_photos']:,}장"), ("평균 종합 점수", avg),
        ("A컷 수", f"{counts['A컷']:,}장"), ("B컷 수", f"{counts['B컷']:,}장"),
        ("C컷(보류) 수", f"{counts['보류']:,}장"), ("촬영일 유효 건수", f"{summary['valid_date_count']:,}건"),
    ]):
        col.metric(label, value)
    if graded.empty:
        st.warning("현재 필터 조건에 해당하는 사진이 없습니다. 필터 범위를 넓혀 주세요.")
        return None

    best = get_best_shots(graded, top_n=3)
    candidates = get_c_cut_candidates(graded)
    left, right = st.columns(2)
    with left:
        st.subheader("⭐ 추천 대표샷 TOP 3")
        st.dataframe(best, hide_index=True)
        st.download_button("대표샷 CSV 다운로드", best.to_csv(index=False).encode("utf-8-sig"),
                           "best_shots.csv", "text/csv")
    with right:
        st.subheader("C컷 정리 후보")
        st.write(f"정리 후보 {len(candidates)}장 (자동 삭제하지 않습니다.)")
        st.dataframe(candidates, hide_index=True)
        st.download_button("C컷 정리 후보 CSV 다운로드", candidates.to_csv(index=False).encode("utf-8-sig"),
                           "c_cut_candidates.csv", "text/csv", disabled=candidates.empty)

    context = build_culling_summary(
        graded, summary, counts, session_label=session, culling_criteria=criteria_summary,
    )
    with st.expander("LLM 전송 내용 확인 (PII 제외 집계 요약)"):
        st.json(context)
    run = st.button("✨ AI 대표샷·C컷 정리 리포트 생성")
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
        st.subheader("월별 평균 점수 추이")
        monthly = summary["monthly_df"]
        if monthly.empty:
            st.info("표시할 월별 추이 데이터가 없습니다.")
        else:
            st.line_chart(monthly, x="year_month", y="avg_score")
    with c2:
        st.subheader("상위 감성 태그 평균 점수 (최대 5개, 2회 이상)")
        tag_data = summary["tags_df"]
        if tag_data.empty:
            st.info("2회 이상 등장한 태그가 없습니다.")
        else:
            st.bar_chart(tag_data, x="tag", y="avg_score")
    with st.expander("감성 태그 의미 가이드"):
        for tag, description in TAG_GLOSSARY.items():
            st.markdown(f"**{tag}**: {description}")
    st.subheader("상세 분석 및 A/B/C컷 판정 목록")
    st.dataframe(graded, hide_index=True)
    return context


def _render_chat_tab(context: dict[str, Any] | None) -> None:
    s = st.session_state
    # 필터/CSV 변경 시 이전 분석 맥락이나 실패한 질문을 재전송하지 않는다.
    signature = s.report_signature if context is not None else None
    if signature != s.chat_context_signature:
        _reset_chat_messages()
        s.chat_context_signature = signature
    title, reset = st.columns([5, 1])
    title.subheader("AI Culling Q&A 어시스턴트")
    reset.button("대화 초기화", on_click=_reset_chat_messages)
    if context is None:
        st.caption("CSV 없이 일반적인 사진 선별 질문에 답변합니다.")
    else:
        st.caption(f"현재 분석 맥락: {context['session_label']} · {context['total_photos']}장")
    st.caption("LIVE 모드에서는 질문과 대화 내역이 외부 AI 서비스에 전달됩니다. 개인정보는 입력하지 마세요.")
    for message in s.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])
    retry = False
    if s.chat_error:
        st.error(s.chat_error)
        retry = st.button("다시 시도 (챗봇)")
    prompt = st.chat_input("사진 선별 기준이나 감성 태그에 대해 질문해 보세요", disabled=bool(s.chat_error), max_chars=2000)
    if prompt and prompt.strip():
        s.messages.append({"role": "user", "content": prompt.strip()})
        with st.chat_message("user"):
            st.write(prompt.strip())
    if (prompt and prompt.strip()) or retry:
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
    st.set_page_config(page_title="사진 Culling AI 대시보드", layout="wide")
    _init_session_state()
    st.title("사진 Culling AI 대시보드")
    st.caption("여행·출사 사진의 대표샷을 찾고 정리 후보를 확인하세요.")
    try:
        mode_label = "🟡 MOCK 모드" if is_mock_mode() else f"🟢 LIVE API 모드 ({get_active_model()})"
    except (ValueError, RuntimeError):
        mode_label = "⚠️ API 모드 설정 오류"
    st.info(mode_label)
    selected_criteria, criteria_summary = _render_genre_criteria_panel()
    vision, dashboard, chat = st.tabs([
        "📷 사진 바로 대표샷 뽑기", "📊 출사/여행 묶음 & AI 리포트", "💬 AI Culling Q&A",
    ])
    with vision:
        _render_vision_tab(selected_criteria)
    with dashboard:
        context = _render_dashboard_tab(criteria_summary)
    with chat:
        _render_chat_tab(context)
    _render_token_monitor(mode_label)


if __name__ == "__main__":
    main()
