import json
import math
from io import StringIO
from pathlib import Path

import pandas as pd
import pytest

import backend
from backend import (
    REQUIRED_COLUMNS,
    filter_analyses,
    get_available_tags,
    parse_tags_column,
    prepare_uploaded_dataframe,
    summarize_photo_dashboard,
    validate_columns,
)


def make_raw_df():
    # 업로드 CSV를 읽은 직후처럼 태그가 다양한 문자열 형식인 원본을 만든다.
    return pd.DataFrame(
        {
            "id": ["a", "b", "c", "d", "e"],
            "final_score": [8.0, "6.5", 9.0, "invalid", 4.0],
            "captured_at": [
                "2026-01-10",
                "2026-01-20T10:00:00",
                "2026-02-05",
                "2026-02-06",
                "not-a-date",
            ],
            "tags": [
                '["자연풍경", "골든아워"]',
                "자연풍경, 인물",
                ["골든아워", " 자연풍경 "],
                "인물",
                None,
            ],
        }
    )


@pytest.fixture
def df_clean():
    return prepare_uploaded_dataframe(make_raw_df())


# ---------- 모듈 제약 ----------


def test_backend_does_not_import_streamlit():
    source = open(backend.__file__, encoding="utf-8").read()
    assert "import streamlit" not in source
    assert "from streamlit" not in source


def test_backend_reuses_existing_functions():
    assert backend.clean_analysis_dataframe.__module__ == (
        "clean_analysis_dataframe.clean_analysis_dataframe"
    )
    assert backend.aggregate_photo_insights.__module__ == (
        "aggregate_photo_insights.photo_analytics"
    )


def test_required_columns_contract():
    assert REQUIRED_COLUMNS == ["id", "final_score", "captured_at", "tags"]


# ---------- validate_columns ----------


def test_validate_columns_all_present():
    assert validate_columns(make_raw_df()) == []


def test_validate_columns_reports_missing_in_order():
    df = pd.DataFrame({"tags": [], "id": []})
    assert validate_columns(df) == ["final_score", "captured_at"]


def test_validate_columns_empty_dataframe():
    assert validate_columns(pd.DataFrame()) == REQUIRED_COLUMNS


# ---------- parse_tags_column ----------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (["자연풍경", " 골든아워 "], ["자연풍경", "골든아워"]),
        (("자연풍경", "골든아워"), ["자연풍경", "골든아워"]),
        ('["자연풍경", "골든아워"]', ["자연풍경", "골든아워"]),
        ('[" 자연풍경 ", ""]', ["자연풍경"]),
        ("자연풍경, 골든아워", ["자연풍경", "골든아워"]),
        ("자연풍경,,골든아워, ", ["자연풍경", "골든아워"]),
        ("자연풍경", ["자연풍경"]),
        ("[깨진 JSON", ["[깨진 JSON"]),
        ("", []),
        ("   ", []),
        (None, []),
        (float("nan"), []),
        ([], []),
        ("[]", []),
        ('"자연풍경"', ["자연풍경"]),
        ('"자연풍경", "골든아워"', ["자연풍경", "골든아워"]),
        ('" 자연풍경 "', ["자연풍경"]),
        # 배열이 아닌 문자열은 따옴표로 감싸도 쉼표 분리 규칙을 따른다.
        ('"자연풍경, 골든아워"', ["자연풍경", "골든아워"]),
        ('"자연풍경, 골든아워", "인물"', ["자연풍경", "골든아워", "인물"]),
        # 명시적인 JSON 배열의 원소는 쉼표가 있어도 나누지 않는다.
        ('["자연풍경, 골든아워"]', ["자연풍경, 골든아워"]),
        ('"닫히지 않은 따옴표, 골든아워', ['"닫히지 않은 따옴표', "골든아워"]),
    ],
)
def test_parse_tags_column_formats(raw, expected):
    df = pd.DataFrame({"tags": [raw]})
    assert parse_tags_column(df)["tags"].iloc[0] == expected


def test_parse_tags_column_list_with_non_string_items():
    df = pd.DataFrame({"tags": [[1, None, " a "]]})
    assert parse_tags_column(df)["tags"].iloc[0] == ["1", "a"]


@pytest.mark.parametrize(
    "nested",
    [
        '[["자연풍경", "골든아워"], "인물"]',
        '[{"tag": "자연풍경"}]',
        [["자연풍경"], "인물"],
    ],
)
def test_parse_tags_column_nested_value_raises_readable_error(nested):
    df = pd.DataFrame({"tags": ["자연풍경", nested]})
    with pytest.raises(ValueError) as excinfo:
        parse_tags_column(df)
    message = str(excinfo.value)
    # 몇 번째 행인지, 무엇이 문제인지, 어떤 형식이어야 하는지를 모두 알려준다.
    assert "2번째 데이터 행" in message
    assert "중첩" in message
    assert "쉼표로 구분한 문자열" in message


def test_prepare_uploaded_dataframe_reports_nested_tags():
    df_raw = make_raw_df()
    df_raw.loc[0, "tags"] = '[["자연풍경"]]'
    with pytest.raises(ValueError, match="1번째 데이터 행"):
        prepare_uploaded_dataframe(df_raw)


def test_parse_tags_column_does_not_mutate_input():
    df = pd.DataFrame({"id": [1], "tags": ["a, b"]})
    result = parse_tags_column(df)
    assert df["tags"].iloc[0] == "a, b"
    assert result["tags"].iloc[0] == ["a", "b"]
    assert result is not df


def test_parse_tags_column_all_elements_are_str_lists():
    result = parse_tags_column(make_raw_df())
    for tags in result["tags"]:
        assert isinstance(tags, list)
        assert all(isinstance(tag, str) for tag in tags)


# ---------- prepare_uploaded_dataframe ----------


def test_prepare_uploaded_dataframe_missing_columns_raises():
    df = pd.DataFrame({"id": [1], "tags": ["a"]})
    with pytest.raises(ValueError, match="필수 컬럼 누락: final_score, captured_at"):
        prepare_uploaded_dataframe(df)


def test_prepare_uploaded_dataframe_cleans_and_parses(df_clean):
    # 점수가 'invalid'인 d 행만 제거된다.
    assert df_clean["id"].tolist() == ["a", "b", "c", "e"]
    assert df_clean["final_score"].tolist() == [8.0, 6.5, 9.0, 4.0]
    assert str(df_clean["captured_at"].dtype) == "datetime64[ns]"
    assert pd.isna(df_clean["captured_at"].iloc[3])
    assert df_clean["tags"].tolist() == [
        ["자연풍경", "골든아워"],
        ["자연풍경", "인물"],
        ["골든아워", "자연풍경"],
        [],
    ]


def test_prepare_uploaded_dataframe_does_not_mutate_input():
    raw = make_raw_df()
    snapshot = raw.copy()
    prepare_uploaded_dataframe(raw)
    pd.testing.assert_frame_equal(raw, snapshot)


def test_prepare_uploaded_dataframe_empty_rows_with_columns():
    raw = pd.DataFrame(columns=REQUIRED_COLUMNS)
    result = prepare_uploaded_dataframe(raw)
    assert result.empty
    assert list(result.columns) == REQUIRED_COLUMNS


# ---------- get_available_tags ----------


def test_get_available_tags_sorted_unique(df_clean):
    assert get_available_tags(df_clean) == ["전체", "골든아워", "인물", "자연풍경"]


def test_get_available_tags_empty_dataframe():
    assert get_available_tags(pd.DataFrame(columns=REQUIRED_COLUMNS)) == ["전체"]


def test_get_available_tags_without_tags_column():
    assert get_available_tags(pd.DataFrame({"id": [1]})) == ["전체"]


def test_get_available_tags_all_rows_without_tags():
    df = pd.DataFrame({"tags": [[], []]})
    assert get_available_tags(df) == ["전체"]


def test_get_available_tags_reserved_label_appears_once():
    # 데이터에 "전체"라는 태그가 있어도 선택지에는 맨 앞에 한 번만 나온다.
    df = pd.DataFrame({"tags": [["전체", "자연풍경"], ["전체"]]})
    assert get_available_tags(df) == ["전체", "자연풍경"]


# ---------- filter_analyses ----------


def test_filter_analyses_defaults_return_all(df_clean):
    result = filter_analyses(df_clean)
    pd.testing.assert_frame_equal(result, df_clean)
    assert result is not df_clean


def test_filter_analyses_min_score_inclusive(df_clean):
    result = filter_analyses(df_clean, min_score=8.0)
    assert result["id"].tolist() == ["a", "c"]


def test_filter_analyses_by_tag(df_clean):
    result = filter_analyses(df_clean, selected_tag="인물")
    assert result["id"].tolist() == ["b"]


def test_filter_analyses_by_score_and_tag(df_clean):
    result = filter_analyses(df_clean, min_score=7.0, selected_tag="자연풍경")
    assert result["id"].tolist() == ["a", "c"]


def test_filter_analyses_unknown_tag_returns_empty(df_clean):
    result = filter_analyses(df_clean, selected_tag="없는태그")
    assert result.empty
    assert list(result.columns) == list(df_clean.columns)


def test_filter_analyses_tag_is_exact_match(df_clean):
    # 부분 문자열("자연")로는 일치하지 않는다.
    assert filter_analyses(df_clean, selected_tag="자연").empty


def test_filter_analyses_does_not_mutate_input(df_clean):
    snapshot = df_clean.copy()
    result = filter_analyses(df_clean, min_score=5.0, selected_tag="골든아워")
    result.loc[result.index[0], "final_score"] = -1.0
    pd.testing.assert_frame_equal(df_clean, snapshot)


def test_filter_analyses_empty_dataframe():
    empty = prepare_uploaded_dataframe(pd.DataFrame(columns=REQUIRED_COLUMNS))
    result = filter_analyses(empty, min_score=5.0, selected_tag="인물")
    assert result.empty
    # (0, 0)도 .empty가 참이므로 열과 자료형이 남아 있는지 따로 확인한다.
    assert list(result.columns) == list(empty.columns)
    assert result.dtypes.tolist() == empty.dtypes.tolist()


def test_filter_analyses_keeps_columns_when_score_removes_all_rows(df_clean):
    # 점수 조건에서 0행이 된 뒤 태그 조건을 적용해도 열이 사라지면 안 된다.
    result = filter_analyses(df_clean, min_score=10.0, selected_tag="자연풍경")
    assert result.shape == (0, len(df_clean.columns))
    assert list(result.columns) == list(df_clean.columns)
    assert result.dtypes.tolist() == df_clean.dtypes.tolist()


def test_filter_analyses_empty_result_shape_is_same_for_all_and_tag(df_clean):
    by_all = filter_analyses(df_clean, min_score=10.0)
    by_tag = filter_analyses(df_clean, min_score=10.0, selected_tag="자연풍경")
    pd.testing.assert_frame_equal(by_all, by_tag)


# ---------- summarize_photo_dashboard ----------


def test_summarize_photo_dashboard_keys_and_types(df_clean):
    summary = summarize_photo_dashboard(df_clean)
    assert set(summary) == {
        "total_photos",
        "avg_score",
        "valid_date_count",
        "monthly_df",
        "tags_df",
        "insights",
    }
    assert isinstance(summary["total_photos"], int)
    assert isinstance(summary["avg_score"], float)
    assert isinstance(summary["valid_date_count"], int)
    assert isinstance(summary["monthly_df"], pd.DataFrame)
    assert isinstance(summary["tags_df"], pd.DataFrame)
    assert isinstance(summary["insights"], dict)


def test_summarize_photo_dashboard_values(df_clean):
    summary = summarize_photo_dashboard(df_clean)
    assert summary["total_photos"] == 4
    assert math.isclose(summary["avg_score"], round((8.0 + 6.5 + 9.0 + 4.0) / 4, 2))
    assert summary["valid_date_count"] == 3

    monthly_df = summary["monthly_df"]
    assert list(monthly_df.columns) == ["year_month", "count", "avg_score"]
    assert monthly_df["year_month"].tolist() == ["2026-01", "2026-02"]
    assert monthly_df["count"].tolist() == [2, 1]
    assert monthly_df["avg_score"].tolist() == [7.25, 9.0]


def test_summarize_photo_dashboard_tags_use_reliable_top_tags(df_clean):
    summary = summarize_photo_dashboard(df_clean)
    tags_df = summary["tags_df"]
    assert list(tags_df.columns) == ["tag", "avg_score", "count"]
    # 인물(1회)은 count >= 2 필터로 제외된다.
    assert tags_df["tag"].tolist() == ["골든아워", "자연풍경"]
    assert tags_df["count"].tolist() == [2, 3]
    assert tags_df["avg_score"].tolist() == [8.5, round((8.0 + 6.5 + 9.0) / 3, 2)]
    assert tags_df.to_dict("records") == summary["insights"]["top_tags"]


def test_summarize_photo_dashboard_insights_is_original(df_clean):
    summary = summarize_photo_dashboard(df_clean)
    assert set(summary["insights"]) == {
        "total_photos",
        "monthly_trend",
        "top_tags",
        "bottom_tags",
    }


def test_summarize_photo_dashboard_empty_dataframe():
    empty = prepare_uploaded_dataframe(pd.DataFrame(columns=REQUIRED_COLUMNS))
    summary = summarize_photo_dashboard(empty)
    assert summary["total_photos"] == 0
    assert summary["avg_score"] == 0.0
    assert summary["valid_date_count"] == 0
    assert summary["monthly_df"].empty
    assert list(summary["monthly_df"].columns) == ["year_month", "count", "avg_score"]
    assert summary["tags_df"].empty
    assert list(summary["tags_df"].columns) == ["tag", "avg_score", "count"]


def test_summarize_photo_dashboard_no_valid_dates_or_tags():
    df = prepare_uploaded_dataframe(
        pd.DataFrame(
            {
                "id": [1, 2],
                "final_score": [5.0, 7.0],
                "captured_at": [None, "bad"],
                "tags": ["", None],
            }
        )
    )
    summary = summarize_photo_dashboard(df)
    assert summary["total_photos"] == 2
    assert summary["avg_score"] == 6.0
    assert summary["valid_date_count"] == 0
    assert summary["monthly_df"].empty
    assert summary["tags_df"].empty


def test_summarize_after_filter_reflects_subset(df_clean):
    summary = summarize_photo_dashboard(
        filter_analyses(df_clean, selected_tag="골든아워")
    )
    assert summary["total_photos"] == 2
    assert summary["avg_score"] == 8.5


def test_week12_dropped_rows_match_actual_cleaning(df_clean):
    raw = make_raw_df()
    assert backend.count_dropped_rows(raw, df_clean) == 1
    assert backend.count_dropped_rows(df_clean, raw) == 0


def test_week12_grade_boundaries_and_copy():
    source = pd.DataFrame({"final_score": [5.99, 6.0, 7.99, 8.0]}, index=[2, 2, 8, 9])
    graded = backend.assign_cut_grades(source)
    assert graded["cut_grade"].tolist() == ["보류", "B컷", "B컷", "A컷"]
    assert graded.index.equals(source.index)
    assert "cut_grade" not in source
    assert backend.summarize_cut_counts(graded) == {"A컷": 1, "B컷": 2, "보류": 1}
    assert backend.assign_cut_grades(source, 9, 7)["cut_grade"].tolist() == [
        "보류", "보류", "B컷", "B컷",
    ]


@pytest.mark.parametrize("a,b", [(6, 6), (6, 8), (math.nan, 6), (math.inf, 6), (8, -1), (11, 6)])
def test_week12_invalid_cutoffs_raise(a, b):
    with pytest.raises(ValueError, match="기준 점수"):
        backend.assign_cut_grades(pd.DataFrame(), a, b)


def test_week12_empty_and_absent_grades_have_zero_counts(df_clean):
    empty = backend.assign_cut_grades(df_clean.iloc[:0])
    assert empty.empty
    assert "cut_grade" in empty
    assert backend.summarize_cut_counts(empty) == {"A컷": 0, "B컷": 0, "보류": 0}
    only_a = backend.assign_cut_grades(pd.DataFrame({"final_score": [10.0]}))
    assert backend.summarize_cut_counts(only_a) == {"A컷": 1, "B컷": 0, "보류": 0}


def test_week12_glossary_covers_vlm_and_sample_csv_tags():
    from analyze_with_gemini.analyze_with_gemini import _TAG_VOCABULARY

    sample = Path(__file__).resolve().parents[1] / "sample_data" / "sample_photos.csv"
    sample_data = prepare_uploaded_dataframe(pd.read_csv(sample))
    expected = {tag for group in _TAG_VOCABULARY.values() for tag in group}
    expected.update(tag for row in sample_data["tags"] for tag in row)
    assert expected <= backend.TAG_GLOSSARY.keys()
    assert all(backend.TAG_GLOSSARY[tag].strip() for tag in expected)


@pytest.mark.parametrize("messages", [[], [{"role": "user", "content": " \t"}]])
def test_week12_empty_chat_prompts_for_question(messages):
    assert "질문을 입력" in backend.get_ai_reply(messages)


def test_week12_mock_answer_uses_latest_question_without_context():
    messages = [
        {"role": "user", "content": "A컷을 고르는 방법"},
        {"role": "assistant", "content": "이전 응답"},
        {"role": "user", "content": "태그별로 어떻게 골라?"},
    ]
    assert backend.get_ai_reply(messages).startswith("[MOCK]")
    assert "상위 태그의 공통점" in backend.get_ai_reply(messages)


def test_week12_mock_answer_uses_dashboard_summary():
    messages = [{"role": "user", "content": "B컷은 어떻게 골라?"}]
    context = {
        "total_photos": 14,
        "avg_score": 7.66,
        "a_cut_count": 6,
        "b_cut_count": 0,
        "top_tags": [{"tag": "골든아워", "avg_score": 8.8, "count": 4}],
    }
    reply = backend.get_ai_reply(messages, context)
    for detail in ("사진 14장", "평균 7.66점", "A컷 6장", "B컷 0장", "골든아워", "초점과 구도"):
        assert detail in reply
    assert "필터 범위를 넓혀" in backend.get_ai_reply(messages, {"total_photos": 0})


# ---------- group_photo_sessions ----------


def make_session_df():
    return pd.DataFrame(
        {
            "id": ["a", "b", "c", "d", "e"],
            "captured_at": pd.to_datetime(
                [
                    "2026-01-10",
                    "2026-01-11",
                    "2026-02-05",
                    None,
                    None,
                ]
            ),
            "final_score": [8.0, 7.0, 9.0, 6.0, 5.0],
        }
    )


def test_group_photo_sessions_splits_by_gap():
    df = make_session_df()
    result = backend.group_photo_sessions(df, gap_days=1)
    assert "session_label" in result.columns
    # a, b는 1일 간격 -> 같은 세션 / c는 멀리 떨어져 새 세션
    label_a = result.loc[result["id"] == "a", "session_label"].iloc[0]
    label_b = result.loc[result["id"] == "b", "session_label"].iloc[0]
    label_c = result.loc[result["id"] == "c", "session_label"].iloc[0]
    assert label_a == label_b
    assert label_a != label_c


def test_group_photo_sessions_label_format_range():
    df = make_session_df()
    result = backend.group_photo_sessions(df, gap_days=1)
    label_ab = result.loc[result["id"] == "a", "session_label"].iloc[0]
    assert label_ab == "2026-01-10 ~ 2026-01-11 (2장)"


def test_group_photo_sessions_label_format_single_day():
    df = make_session_df()
    result = backend.group_photo_sessions(df, gap_days=1)
    label_c = result.loc[result["id"] == "c", "session_label"].iloc[0]
    assert label_c == "2026-02-05 (1장)"


def test_group_photo_sessions_missing_dates_grouped_as_unknown():
    df = make_session_df()
    result = backend.group_photo_sessions(df, gap_days=1)
    unknown_labels = result.loc[result["id"].isin(["d", "e"]), "session_label"]
    assert (unknown_labels == "날짜 미상 (2장)").all()


def test_group_photo_sessions_gap_days_merges_sessions():
    df = make_session_df()
    # gap_days를 크게 주면 1/10~2/5가 한 세션으로 묶인다.
    result = backend.group_photo_sessions(df, gap_days=30)
    label_a = result.loc[result["id"] == "a", "session_label"].iloc[0]
    label_c = result.loc[result["id"] == "c", "session_label"].iloc[0]
    assert label_a == label_c
    assert label_a == "2026-01-10 ~ 2026-02-05 (3장)"


def test_group_photo_sessions_does_not_mutate_input():
    df = make_session_df()
    snapshot = df.copy()
    backend.group_photo_sessions(df, gap_days=1)
    pd.testing.assert_frame_equal(df, snapshot)


def test_group_photo_sessions_empty_dataframe():
    df = pd.DataFrame(columns=["id", "captured_at", "final_score"])
    result = backend.group_photo_sessions(df)
    assert result.empty
    assert "session_label" in result.columns


# ---------- get_available_sessions / filter_by_session ----------


def test_get_available_sessions_includes_all_and_unique_labels():
    df = make_session_df()
    df_sessions = backend.group_photo_sessions(df, gap_days=1)
    sessions = backend.get_available_sessions(df_sessions)
    assert sessions[0] == backend.ALL_SESSIONS
    assert len(sessions) == len(set(sessions))  # 중복 없음


def test_get_available_sessions_empty_dataframe():
    df = pd.DataFrame(columns=["id", "captured_at", "final_score"])
    assert backend.get_available_sessions(df) == [backend.ALL_SESSIONS]


def test_get_available_sessions_without_session_label_column():
    df = pd.DataFrame({"id": [1]})
    assert backend.get_available_sessions(df) == [backend.ALL_SESSIONS]


def test_filter_by_session_returns_all_for_default():
    df = make_session_df()
    df_sessions = backend.group_photo_sessions(df, gap_days=1)
    result = backend.filter_by_session(df_sessions, backend.ALL_SESSIONS)
    pd.testing.assert_frame_equal(result, df_sessions)
    assert result is not df_sessions


def test_filter_by_session_filters_selected_label():
    df = make_session_df()
    df_sessions = backend.group_photo_sessions(df, gap_days=1)
    label_ab = df_sessions.loc[df_sessions["id"] == "a", "session_label"].iloc[0]
    result = backend.filter_by_session(df_sessions, label_ab)
    assert set(result["id"]) == {"a", "b"}


def test_filter_by_session_unknown_label_returns_empty():
    df = make_session_df()
    df_sessions = backend.group_photo_sessions(df, gap_days=1)
    result = backend.filter_by_session(df_sessions, "존재하지 않는 세션")
    assert result.empty


# ---------- get_best_shots / get_c_cut_candidates ----------


def make_graded_df():
    df = pd.DataFrame(
        {
            "id": ["a", "b", "c", "d"],
            "final_score": [9.0, 6.0, 8.0, 5.5],
        }
    )
    return backend.assign_cut_grades(df)


def test_get_best_shots_returns_top_n_sorted_desc():
    df = make_graded_df()
    result = backend.get_best_shots(df, top_n=2)
    assert result["id"].tolist() == ["a", "c"]
    assert result["final_score"].tolist() == [9.0, 8.0]


def test_get_best_shots_default_top_n_is_3():
    df = make_graded_df()
    result = backend.get_best_shots(df)
    assert len(result) == 3
    assert result["id"].tolist() == ["a", "c", "b"]


def test_get_best_shots_top_n_larger_than_rows_returns_all():
    df = make_graded_df()
    result = backend.get_best_shots(df, top_n=10)
    assert len(result) == 4


def test_get_best_shots_returns_copy_not_view():
    df = make_graded_df()
    result = backend.get_best_shots(df, top_n=1)
    result.loc[result.index[0], "final_score"] = -1.0
    assert df.loc[result.index[0], "final_score"] != -1.0


def test_get_best_shots_empty_dataframe():
    df = pd.DataFrame(columns=["id", "final_score"])
    result = backend.get_best_shots(df)
    assert result.empty


def test_get_c_cut_candidates_filters_only_bolyu():
    df = make_graded_df()
    result = backend.get_c_cut_candidates(df)
    assert result["id"].tolist() == ["d"]
    assert (result["cut_grade"] == "보류").all()


def test_get_c_cut_candidates_none_found_returns_empty():
    df = backend.assign_cut_grades(pd.DataFrame({"final_score": [10.0, 9.0]}))
    result = backend.get_c_cut_candidates(df)
    assert result.empty


def test_get_c_cut_candidates_returns_copy_not_view():
    df = make_graded_df()
    result = backend.get_c_cut_candidates(df)
    result.loc[result.index[0], "final_score"] = 999.0
    assert df.loc[result.index[0], "final_score"] != 999.0


def test_get_c_cut_candidates_empty_dataframe():
    df = pd.DataFrame(columns=["id", "final_score", "cut_grade"])
    result = backend.get_c_cut_candidates(df)
    assert result.empty


# ---------- build_culling_summary ----------


def make_culling_df():
    df = pd.DataFrame(
        {
            "filename": ["p1.jpg", "p2.jpg", "p3.jpg", "p4.jpg"],
            "final_score": [9.0, 6.0, 8.0, 5.5],
            "aesthetic_tags": [
                ["골든아워", "인물"],
                ["인물"],
                ["골든아워"],
                [],
            ],
        }
    )
    return backend.assign_cut_grades(df)


def test_build_culling_summary_basic_keys():
    df = make_culling_df()
    summary = {"avg_score": 7.1}
    cut_counts = {"A컷": 2, "B컷": 1, "보류": 1}
    result = backend.build_culling_summary(df, summary, cut_counts, "테스트 묶음")

    assert set(result) == {
        "session_label", "total_photos", "avg_score",
        "a_cut_count", "b_cut_count", "c_cut_count",
        "best_shots", "top_tags", "bottom_tags",
    }
    assert result["session_label"] == "테스트 묶음"
    assert result["total_photos"] == 4
    assert result["avg_score"] == 7.1
    assert result["a_cut_count"] == 2
    assert result["b_cut_count"] == 1
    assert result["c_cut_count"] == 1


def test_build_culling_summary_best_shots_top3_by_score():
    df = make_culling_df()
    result = backend.build_culling_summary(df, {"avg_score": 7.1}, {"A컷": 2, "B컷": 1, "보류": 1})
    ids = [shot["id"] for shot in result["best_shots"]]
    assert ids == ["photo_#1", "photo_#2", "photo_#3"]
    assert [shot["final_score"] for shot in result["best_shots"]] == [9.0, 8.0, 6.0]
    assert result["best_shots"][0]["tags"] == ["골든아워", "인물"]
    local = backend.build_culling_summary(df, {}, {}, anonymize_ids=False)
    assert [shot["id"] for shot in local["best_shots"]] == ["p1.jpg", "p3.jpg", "p2.jpg"]


def test_build_culling_summary_anonymizes_without_changing_source():
    df = make_culling_df()
    df.index = [70, 20, 90, 10]
    df["id"] = ["raw-A", "raw-B", "raw-C", "raw-D"]
    before = df.copy(deep=True)

    masked = backend.build_culling_summary(df, {}, {}, anonymize_ids=True)
    assert masked == backend.build_culling_summary(df, {}, {})
    assert [shot["id"] for shot in masked["best_shots"]] == ["photo_#1", "photo_#2", "photo_#3"]
    payload = json.dumps(masked, ensure_ascii=False)
    for original in [*df["id"], *df["filename"]]:
        assert original not in payload
    pd.testing.assert_frame_equal(df, before)


def test_build_culling_summary_opt_out_preserves_original_id_fallbacks():
    df = make_culling_df()
    df.index = [70, 20, 90, 10]
    df["id"] = ["local-A", None, None, "local-D"]
    df.loc[20, "filename"] = None
    result = backend.build_culling_summary(df, {}, {}, anonymize_ids=False)
    assert [shot["id"] for shot in result["best_shots"]] == ["local-A", "p3.jpg", 20]


def test_build_culling_summary_masks_direct_and_reloaded_vision_results():
    photos = pd.DataFrame({
        "filename": ["W15_TEST_A.png", "W15_TEST_B.png"],
        "final_score": [7.0, 9.0],
        "captured_at": ["2026-01-01", "2026-01-02"],
        "aesthetic_tags": [["자연풍경"], ["건축도시"]],
    })
    export = backend.format_vision_results_for_csv(photos)
    assert export["id"].tolist() == photos["filename"].tolist()
    for raw in (export, pd.read_csv(StringIO(export.to_csv(index=False)))):
        graded = backend.assign_cut_grades(backend.prepare_uploaded_dataframe(raw))
        context = backend.build_culling_summary(graded, {}, {})
        assert [s["id"] for s in context["best_shots"]] == ["photo_#1", "photo_#2"]
        assert "W15_TEST_" not in json.dumps(context, ensure_ascii=False)


def test_build_culling_summary_top_and_bottom_tags():
    df = make_culling_df()
    result = backend.build_culling_summary(df, {"avg_score": 7.1}, {"A컷": 2, "B컷": 1, "보류": 1})
    assert "골든아워" in result["top_tags"]
    assert "인물" in result["top_tags"]
    assert isinstance(result["bottom_tags"], list)


def test_build_culling_summary_default_session_label():
    df = make_culling_df()
    result = backend.build_culling_summary(df, {"avg_score": 7.1}, {"A컷": 2, "B컷": 1, "보류": 1})
    assert result["session_label"] == backend.ALL_SESSIONS


def test_build_culling_summary_missing_cut_counts_default_zero():
    df = make_culling_df()
    result = backend.build_culling_summary(df, {"avg_score": 7.1}, {})
    assert result["a_cut_count"] == 0
    assert result["b_cut_count"] == 0
    assert result["c_cut_count"] == 0


def test_build_culling_summary_empty_dataframe():
    df = pd.DataFrame(columns=["filename", "final_score", "aesthetic_tags", "cut_grade"])
    result = backend.build_culling_summary(df, {"avg_score": 0}, {"A컷": 0, "B컷": 0, "보류": 0})
    assert result["total_photos"] == 0
    assert result["best_shots"] == []
    assert result["top_tags"] == []
    assert result["bottom_tags"] == []


def test_build_culling_summary_does_not_leak_pii_columns():
    # id/파일명/점수/태그 외의 PII 성격 컬럼이 결과에 그대로 노출되지 않는지 확인
    df = make_culling_df()
    df["uploader_email"] = "user@example.com"
    result = backend.build_culling_summary(df, {"avg_score": 7.1}, {"A컷": 2, "B컷": 1, "보류": 1})
    result_str = json.dumps(result, default=str)
    assert "user@example.com" not in result_str


def test_build_culling_summary_includes_optional_detail_fields_when_present():
    df = pd.DataFrame([
        {
            "id": "ball.jpg",
            "final_score": 8.9,
            "composition_score": 9.1,
            "lighting_score": 8.7,
            "color_score": 8.8,
            "technique_score": 9.0,
            "tags": ["사물정물"],
            "cut_grade": "A컷",
            "subject_summary": "초록색 축구공 클로즈업",
            "score_reason": "주 피사체가 선명하고 구도가 안정적임",
        }
    ])
    ctx = backend.build_culling_summary(df, {"avg_score": 8.9}, {"A컷": 1, "B컷": 0, "보류": 0})
    shot = ctx["best_shots"][0]
    assert shot["cut_grade"] == "A컷"
    assert shot["composition_score"] == 9.1
    assert shot["lighting_score"] == 8.7
    assert shot["color_score"] == 8.8
    assert shot["technique_score"] == 9.0
    assert shot["subject_summary"] == "초록색 축구공 클로즈업"
    assert shot["score_reason"] == "주 피사체가 선명하고 구도가 안정적임"


def test_build_culling_summary_includes_focus_status_and_anonymized_c_cut_samples():
    df = pd.DataFrame([
        {
            "id": "secret_good.jpg",
            "filename": "secret_good.jpg",
            "final_score": 8.8,
            "tags": ["자연풍경"],
            "cut_grade": "A컷",
            "focus_status": "완벽 칼초점",
            "score_reason": "수평과 노출이 안정적임",
        },
        {
            "id": "secret_blur_low.jpg",
            "filename": "secret_blur_low.jpg",
            "final_score": 3.4,
            "tags": ["야경"],
            "cut_grade": "보류",
            "focus_status": "초점 이탈",
            "score_reason": "손떨림으로 주 피사체가 흐림",
        },
        {
            "id": "secret_blur_mid.jpg",
            "filename": "secret_blur_mid.jpg",
            "final_score": 5.1,
            "tags": ["거리스냅"],
            "cut_grade": "보류",
            "focus_status": "미세 앞핀",
            "subject_summary": "골목 가로등",
        },
    ])
    ctx = backend.build_culling_summary(df, {"avg_score": 5.77}, {"A컷": 1, "B컷": 0, "보류": 2})
    assert ctx["best_shots"][0]["focus_status"] == "완벽 칼초점"
    assert "c_cut_samples" in ctx
    assert [s["id"] for s in ctx["c_cut_samples"]] == ["c_cut_#1", "c_cut_#2"]
    assert [s["final_score"] for s in ctx["c_cut_samples"]] == [3.4, 5.1]
    assert ctx["c_cut_samples"][0]["focus_status"] == "초점 이탈"
    payload = json.dumps(ctx, ensure_ascii=False)
    for raw in ("secret_good.jpg", "secret_blur_low.jpg", "secret_blur_mid.jpg"):
        assert raw not in payload

    # anonymize_ids=False 인 로컬 처리에서만 원본 ID 유지
    local_ctx = backend.build_culling_summary(
        df, {"avg_score": 5.77}, {"A컷": 1, "B컷": 0, "보류": 2}, anonymize_ids=False
    )
    assert [s["id"] for s in local_ctx["c_cut_samples"]] == ["secret_blur_low.jpg", "secret_blur_mid.jpg"]



# ---------- request_culling_report ----------


def test_request_culling_report_delegates_to_llm_service(monkeypatch):
    expected = (
        {"headline": "테스트 리포트"},
        {"input_tokens": 10, "output_tokens": 5, "model": "mock"},
    )
    received = {}

    def fake_generate_culling_report(summary_context):
        received["summary_context"] = summary_context
        return expected

    monkeypatch.setattr(
        backend.llm_service,
        "generate_culling_report",
        fake_generate_culling_report,
    )

    context = {"total_photos": 3}
    result = backend.request_culling_report(context)

    assert result == expected
    assert received["summary_context"] is context


# ---------- evaluate_uploaded_photos ----------


@pytest.fixture
def real_mode(monkeypatch):
    """실제 API 모드(USE_MOCK=false)로 고정한다."""
    monkeypatch.setattr(backend.llm_service, "is_mock_mode", lambda: False)
    monkeypatch.setattr(backend.llm_service, "get_active_model", lambda: "claude-haiku-4-5")
    monkeypatch.setattr(backend.llm_service, "reset_last_vision_usage", lambda: None)


def test_evaluate_uploaded_photos_empty_input_returns_empty():
    df, errors, usage = backend.evaluate_uploaded_photos([])
    assert df.empty
    assert errors == []
    assert usage["model"] == "mock"


def test_evaluate_uploaded_photos_raises_when_exceeds_max():
    items = [(f"p{i}.jpg", b"fake") for i in range(6)]
    with pytest.raises(ValueError, match="최대 5장"):
        backend.evaluate_uploaded_photos(items, max_photos=5)


def test_evaluate_uploaded_photos_success_flattens_tags_and_date(monkeypatch, real_mode):
    seen = {}

    def fake_prepare_photo(path):
        return path  # 단순 패스스루

    def fake_analyze_with_gemini(prepared, model, hint=""):
        seen["model"] = model
        return {
            "final_score": 8.5,
            "aesthetic_tags": {"mood": ["골든아워"], "subject": ["인물"]},
            "captured_at": "2026:01:10 10:00:00",
        }

    monkeypatch.setattr(backend, "prepare_photo", fake_prepare_photo)
    monkeypatch.setattr(backend, "analyze_with_gemini", fake_analyze_with_gemini)
    monkeypatch.setattr(
        backend.llm_service, "get_last_vision_usage",
        lambda: {"input_tokens": 100, "output_tokens": 20, "model": "claude-haiku-4-5"},
        raising=False,
    )

    df, errors, usage = backend.evaluate_uploaded_photos([("photo1.jpg", b"fakebytes")])

    assert seen["model"] == "claude-haiku-4-5"          # model 인자 전달
    assert len(df) == 1
    assert errors == []
    assert sorted(df.iloc[0]["aesthetic_tags"]) == ["골든아워", "인물"]
    assert df.iloc[0]["tags"] == df.iloc[0]["aesthetic_tags"]   # 계약 컬럼 tags
    assert df.iloc[0]["id"] == "photo1.jpg"                     # 계약 컬럼 id
    assert df.iloc[0]["captured_at"] == "2026-01-10"
    assert df.iloc[0]["filename"] == "photo1.jpg"
    assert usage == {
        "input_tokens": 100,
        "output_tokens": 20,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "model": "claude-haiku-4-5",
    }


def test_evaluate_uploaded_photos_corrupted_image_recorded_as_error(monkeypatch):
    def fake_prepare_photo(path):
        raise OSError("손상된 이미지 파일입니다.")

    monkeypatch.setattr(backend, "prepare_photo", fake_prepare_photo)

    df, errors, usage = backend.evaluate_uploaded_photos([("broken.jpg", b"garbage")])

    assert df.empty
    assert len(errors) == 1
    assert errors[0]["filename"] == "broken.jpg"
    assert "손상된" in errors[0]["error"]


@pytest.mark.parametrize("error_type", [OSError, ValueError])
def test_photo_error_hides_exception_details(monkeypatch, error_type):
    def fail_prepare(path):
        raise error_type("internal-only /private/work/photo.jpg")

    monkeypatch.setattr(backend, "prepare_photo", fail_prepare)
    monkeypatch.setattr(backend.llm_service, "is_mock_mode", lambda: True)
    _, errors, _ = backend.evaluate_uploaded_photos([("sample.jpg", b"x")])
    assert len(errors) == 1 and errors[0]["filename"] == "sample.jpg"
    assert errors[0]["error"]
    assert "internal-only" not in errors[0]["error"]
    assert "/private/" not in errors[0]["error"]


def test_evaluate_uploaded_photos_continues_after_one_failure(monkeypatch, real_mode):
    def fake_prepare_photo(path):
        if "bad" in path:
            raise ValueError("파싱 실패")
        return path

    def fake_analyze_with_gemini(prepared, model, hint=""):
        return {"final_score": 7.0, "aesthetic_tags": [], "captured_at": "2026:02:01"}

    monkeypatch.setattr(backend, "prepare_photo", fake_prepare_photo)
    monkeypatch.setattr(backend, "analyze_with_gemini", fake_analyze_with_gemini)
    monkeypatch.setattr(
        backend.llm_service, "get_last_vision_usage",
        lambda: {"input_tokens": 1, "output_tokens": 1, "model": "claude-haiku-4-5"},
        raising=False,
    )

    df, errors, usage = backend.evaluate_uploaded_photos([("bad.jpg", b"x"), ("good.jpg", b"y")])

    assert len(df) == 1
    assert df.iloc[0]["filename"] == "good.jpg"
    assert len(errors) == 1
    assert errors[0]["filename"] == "bad.jpg"
    assert usage["input_tokens"] == 1   # 성공한 1장만 반영


def test_evaluate_uploaded_photos_propagates_api_errors(monkeypatch, real_mode):
    class FakeRateLimitError(RuntimeError):
        pass

    def fake_analyze_with_gemini(prepared, model, hint=""):
        raise FakeRateLimitError("rate limited")

    monkeypatch.setattr(backend, "prepare_photo", lambda path: path)
    monkeypatch.setattr(backend, "analyze_with_gemini", fake_analyze_with_gemini)

    with pytest.raises(RuntimeError, match="rate limited"):
        backend.evaluate_uploaded_photos([("p.jpg", b"x")])


def test_evaluate_uploaded_photos_sums_tokens_and_handles_missing_date(monkeypatch, real_mode):
    usages = iter([
        {
            "input_tokens": 100,
            "output_tokens": 10,
            "cache_creation_input_tokens": 1349,
            "cache_read_input_tokens": 0,
            "model": "claude-haiku-4-5",
        },
        {
            "input_tokens": 200,
            "output_tokens": 20,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 1349,
            "model": "claude-haiku-4-5",
        },
        {
            "input_tokens": 300,
            "output_tokens": 30,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 1349,
            "model": "claude-haiku-4-5",
        },
    ])

    monkeypatch.setattr(backend, "prepare_photo", lambda path: path)
    monkeypatch.setattr(
        backend, "analyze_with_gemini",
        lambda prepared, model, hint="": {"final_score": 6.0, "aesthetic_tags": ["자연풍경"]},
    )
    monkeypatch.setattr(backend.llm_service, "get_last_vision_usage", lambda: next(usages), raising=False)

    items = [("a.jpg", b"1"), ("b.jpg", b"2"), ("c.jpg", b"3")]
    df, errors, usage = backend.evaluate_uploaded_photos(items)

    assert len(df) == 3 and errors == []
    assert df["captured_at"].isna().all()                      # EXIF 날짜 없음도 정상
    assert usage == {
        "input_tokens": 600,
        "output_tokens": 60,
        "cache_creation_input_tokens": 1349,
        "cache_read_input_tokens": 2698,
        "model": "claude-haiku-4-5",
    }


def test_evaluate_uploaded_photos_mock_mode_reports_zero_usage(monkeypatch):
    monkeypatch.setattr(backend.llm_service, "is_mock_mode", lambda: True)
    monkeypatch.setattr(backend, "prepare_photo", lambda path: path)
    monkeypatch.setattr(
        backend, "analyze_with_gemini",
        lambda prepared, model, hint="": {"final_score": 6.0, "aesthetic_tags": []},
    )
    monkeypatch.setattr(
        backend.llm_service, "get_last_vision_usage",
        lambda: {"input_tokens": 999, "output_tokens": 999, "model": "stale"},
        raising=False,
    )

    df, errors, usage = backend.evaluate_uploaded_photos([("a.jpg", b"1")])

    assert usage == {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "model": "mock",
    }


def test_build_culling_summary_supports_id_tags_csv_schema():
    df = pd.DataFrame({
        "id": ["a", "b", "c"],
        "final_score": [9.0, 8.0, 7.0],
        "tags": ["자연풍경, 골든아워", None, ["건축도시"]],
    })
    ctx = backend.build_culling_summary(df, {"avg_score": 8.0}, {"A컷": 1})

    assert [s["id"] for s in ctx["best_shots"]] == ["photo_#1", "photo_#2", "photo_#3"]
    local = backend.build_culling_summary(df, {}, {}, anonymize_ids=False)
    assert [s["id"] for s in local["best_shots"]] == ["a", "b", "c"]
    assert ctx["best_shots"][0]["tags"] == ["자연풍경", "골든아워"]
    assert ctx["best_shots"][1]["tags"] == []


# ---------- build_genre_criteria_hint & culling_criteria ----------


def test_build_genre_criteria_hint_empty_and_custom_only():
    assert backend.build_genre_criteria_hint() == ""
    assert backend.build_genre_criteria_hint({}, "  노을 색감 강조  ") == "노을 색감 강조"


def test_build_genre_criteria_hint_filters_unknown_and_combines_custom():
    selected = {
        "인물": ["인생샷(정석)", "인스타 감성", "인생샷(정석)", "허용되지않은옵션"],
        "음식": ["먹음직 클로즈업"],
        "존재하지않는장르": ["무시"],
    }
    hint = backend.build_genre_criteria_hint(selected, custom_hint="여행 첫날")
    assert hint == (
        "[장르별 선별 기준] 인물: 인생샷(정석), 인스타 감성 | 음식: 먹음직 클로즈업\n"
        "[추가 촬영 의도] 여행 첫날"
    )


def test_build_genre_criteria_hint_truncates_custom_hint():
    long_text = "가" * 400
    hint = backend.build_genre_criteria_hint({"풍경": ["선명/수평"]}, custom_hint=long_text, max_custom_chars=10)
    assert hint.endswith("[추가 촬영 의도] " + ("가" * 10))


def test_build_culling_summary_includes_culling_criteria_only_when_present():
    df = make_culling_df()
    without_criteria = backend.build_culling_summary(df, {"avg_score": 7.1}, {"A컷": 2})
    assert "culling_criteria" not in without_criteria

    with_criteria = backend.build_culling_summary(
        df,
        {"avg_score": 7.1},
        {"A컷": 2},
        culling_criteria="[장르별 선별 기준] 인물: 인생샷(정석)",
    )
    assert with_criteria["culling_criteria"] == "[장르별 선별 기준] 인물: 인생샷(정석)"


def test_build_culling_summary_includes_grade_thresholds_only_when_passed():
    df = make_culling_df()
    without_thresholds = backend.build_culling_summary(df, {"avg_score": 7.1}, {"A컷": 2})
    assert "grade_thresholds" not in without_thresholds

    with_thresholds = backend.build_culling_summary(
        df, {"avg_score": 7.1}, {"A컷": 2}, a_cutoff=8.5, b_cutoff=6.5,
    )
    assert with_thresholds["grade_thresholds"] == {
        "a_cut_min": 8.5,
        "b_cut_min": 6.5,
        "c_cut_hold_below": 6.5,
    }


def test_format_vision_results_for_csv_empty_and_roundtrip():
    import io

    empty = backend.format_vision_results_for_csv(pd.DataFrame())
    assert list(empty.columns) == backend.REQUIRED_COLUMNS
    assert empty.empty

    vision_df = pd.DataFrame([
        {
            "id": "sunset.jpg",
            "final_score": 8.8,
            "captured_at": "2026-11-20",
            "tags": ["자연풍경", "골든아워"],
            "aesthetic_tags": ["자연풍경", "골든아워"],
            "focus_status": "완벽 칼초점",
        },
        {
            "id": "blur.jpg",
            "final_score": 4.5,
            "captured_at": None,
            "tags": [],
            "aesthetic_tags": [],
            "focus_status": "초점 이탈",
        },
    ])
    export_df = backend.format_vision_results_for_csv(vision_df)
    assert list(export_df.columns[:4]) == backend.REQUIRED_COLUMNS
    assert "aesthetic_tags" not in export_df.columns

    csv_text = export_df.to_csv(index=False)
    reloaded = pd.read_csv(io.StringIO(csv_text))
    assert backend.validate_columns(reloaded) == []
    cleaned = backend.prepare_uploaded_dataframe(reloaded)
    assert len(cleaned) == 2
    assert cleaned.iloc[0]["tags"] == ["자연풍경", "골든아워"]
    assert cleaned.iloc[1]["tags"] == []
    assert pd.isna(cleaned.iloc[1]["captured_at"])


def test_evaluate_uploaded_photos_reads_captured_at_from_safe_exif(monkeypatch):
    monkeypatch.setattr(backend.llm_service, "is_mock_mode", lambda: True)
    monkeypatch.setattr(
        backend,
        "prepare_photo",
        lambda path: {
            "upload_bytes": b"jpeg",
            "sha256": "0" * 64,
            "safe_exif": {"captured_at": "2026:11:20 14:30:00", "camera_model": "TestCam"},
        },
    )
    monkeypatch.setattr(
        backend,
        "analyze_with_gemini",
        lambda prepared, model, hint="": {
            "final_score": 8.4,
            "composition_score": 8.5,
            "lighting_score": 8.2,
            "color_score": 8.3,
            "technique_score": 8.6,
            "aesthetic_tags": {"빛의 조건": ["골든아워"]},
            "focus_status": "완벽 칼초점",
        },
    )

    df, errors, _usage = backend.evaluate_uploaded_photos([("exif.jpg", b"raw")])
    assert errors == []
    assert df.iloc[0]["captured_at"] == "2026-11-20"


