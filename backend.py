"""11주차 Streamlit 대시보드용 백엔드 어댑터.

Streamlit에 의존하지 않는 순수 pandas 함수만 제공합니다.
데이터 정제와 통계 집계는 기존 모듈 함수를 그대로 호출합니다.
"""


from __future__ import annotations

import json
import os
import tempfile

from numbers import Real
from typing import Any

import pandas as pd

from prepare_photo.prepare_photo import prepare_photo
from analyze_with_gemini.analyze_with_gemini import analyze_with_gemini
from aggregate_photo_insights.photo_analytics import aggregate_photo_insights
from clean_analysis_dataframe.clean_analysis_dataframe import clean_analysis_dataframe

import llm_service

MODEL_NAME = 'gemini-1.5-flash'
REQUIRED_COLUMNS = ["id", "final_score", "captured_at", "tags"]
ALL_TAGS = "전체"
ALL_SESSIONS = "전체 묶음"

GENRE_CRITERIA_OPTIONS: dict[str, tuple[str, ...]] = {
    "인물": ("인생샷(정석)", "인스타 감성", "단체 베스트", "전신/OOTD", "유머/엽사"),
    "풍경": ("선명/수평", "분위기/색감", "여행 스냅", "랜드마크"),
    "음식": ("먹음직 클로즈업", "전체 테이블", "리뷰/정보용"),
    "반려동물": ("아이컨택", "귀여운 찰나"),
    "기록/기타": ("글자 선명도", "단순 메모 분리"),
}

MONTHLY_COLUMNS = ["year_month", "count", "avg_score"]
TAG_COLUMNS = ["tag", "avg_score", "count"]

TAG_GLOSSARY: dict[str, str] = {
    "자연풍경": "산, 바다, 숲처럼 자연 환경을 주제로 담은 사진입니다.",
    "건축도시": "건물이나 도시 공간의 형태와 구조를 중심으로 담은 사진입니다.",
    "인물동물": "사람이나 동물의 표정, 자세, 행동이 중심인 사진입니다.",
    "사물정물": "움직임이 적은 물건을 빛과 배치로 표현한 사진입니다.",
    "거리스냅": "거리에서 마주친 일상적인 장면이나 순간을 담은 사진입니다.",
    "안정된 순광": "카메라 뒤쪽의 빛이 피사체 앞면을 고르게 비추는 조건입니다.",
    "골든아워": "해가 뜬 직후나 지기 직전 따뜻하고 낮은 각도의 빛이 드는 시간대입니다.",
    "흐린날 확산광": "구름이 햇빛을 퍼뜨려 그림자 경계가 부드러워지는 조건입니다.",
    "극단적 역광": "피사체 뒤의 빛이 강해 윤곽이나 실루엣이 특히 두드러지는 조건입니다.",
    "저조도 야경": "빛이 적은 밤에 가로등이나 건물 조명처럼 제한된 광원을 활용한 장면입니다.",
    "완전 정지": "촬영 시점에 피사체의 움직임이 거의 드러나지 않는 상태입니다.",
    "완만한 흐름": "물결이나 천천히 걷는 사람처럼 느린 움직임이 느껴지는 장면입니다.",
    "예측불가 빠른동세": "빠르게 움직이면서 방향이나 타이밍을 예상하기 어려운 장면입니다.",
    "찰나의 순간": "표정이나 몸짓이 짧은 순간에만 나타나 촬영 타이밍이 중요한 장면입니다.",
    "아이레벨": "촬영자가 눈높이에서 수평에 가깝게 바라본 구도입니다.",
    "로우 앵글": "카메라를 낮게 두고 피사체를 올려다본 구도입니다.",
    "하이앵글(탑뷰)": "카메라를 피사체보다 높게 두고 아래로 내려다본 구도입니다.",
    "피사체 눈높이 일치": "카메라 높이를 사람이나 동물의 눈높이에 맞춘 구도입니다.",
    "틸트사선": "카메라를 기울여 화면의 수평이나 수직을 사선으로 표현한 구도입니다.",
    "단일피사체 집중": "주변 요소를 줄여 하나의 피사체에 시선이 모이도록 한 구도입니다.",
    "다층 레이어": "전경, 중경, 배경이 겹치며 깊이감을 만드는 구도입니다.",
    "프레임인프레임": "창이나 문틀 같은 화면 속 테두리로 피사체를 감싸 강조한 구도입니다.",
    "대칭패턴": "중심축을 기준으로 비슷한 형태가 반복되거나 대칭으로 배치된 구도입니다.",
    "여백의미": "빈 공간을 활용해 피사체를 강조하거나 장면에 여유를 주는 구도입니다.",
    "자연스런 뉴트럴": "특정 색이 과하게 두드러지지 않고 자연스러운 균형을 이루는 색감입니다.",
    "뚜렷한 보색대비": "파랑과 주황처럼 색상환에서 반대에 가까운 색의 대비가 두드러지는 표현입니다.",
    "차분한 모노톤": "하나의 색 계열이나 무채색을 중심으로 차분하게 구성한 색감입니다.",
    "다채로운 색정돈": "여러 색이 등장하면서도 배치와 비중이 조화를 이루는 표현입니다.",
    "절제된 톤다운": "채도를 낮춰 색을 부드럽고 절제된 느낌으로 표현한 사진입니다.",
}


def validate_columns(df: pd.DataFrame) -> list[str]:
    """REQUIRED_COLUMNS 중 df에 없는 열 이름을 순서대로 반환합니다."""
    return [column for column in REQUIRED_COLUMNS if column not in df.columns]


def _clean_tag_items(items: Any) -> list[str]:
    """반복 가능한 태그 묶음을 공백 제거된 비어 있지 않은 문자열 리스트로 바꿉니다."""
    result: list[str] = []
    for item in items:
        if item is None:
            continue
        if isinstance(item, (list, tuple, set, dict)):
            # 태그 하나가 들어갈 자리에 묶음이 있으면 어느 태그인지 정할 수 없습니다.
            raise ValueError(
                f"태그 자리에 배열이나 객체가 중첩되어 있습니다({item!r}). "
                '태그는 ["자연풍경", "골든아워"]처럼 한 단계 배열이거나 '
                "쉼표로 구분한 문자열이어야 합니다."
            )
        if not isinstance(item, str) and pd.isna(item):
            continue
        text = str(item).strip()
        if text:
            result.append(text)
    return result


def _parse_json_tags(text: str) -> list | None:
    """JSON 배열로 읽을 수 있는 문자열이면 리스트를, 아니면 None을 반환합니다."""
    is_array = text.startswith("[")
    if is_array:
        candidate = text
    elif text.startswith('"'):
        # '"자연풍경"', '"자연풍경", "골든아워"'처럼 따옴표로 감싼 값은
        # 대괄호를 씌워 JSON 배열로 읽어야 따옴표가 태그에 남지 않습니다.
        candidate = f"[{text}]"
    else:
        return None
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, list):
        return None
    if is_array:
        return parsed

    # 배열이 아닌 문자열은 쉼표로 나누는 규칙이므로, 따옴표만 벗긴 뒤에도
    # '"자연풍경, 골든아워"' 안의 쉼표는 태그 구분자로 봅니다.
    items: list = []
    for item in parsed:
        items.extend(item.split(",") if isinstance(item, str) else [item])
    return items


def _normalize_tags(value: Any) -> list[str]:
    """tags 셀 하나를 list[str]로 정규화합니다."""
    if isinstance(value, (list, tuple)):
        return _clean_tag_items(value)
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        parsed = _parse_json_tags(text)
        if parsed is not None:
            return _clean_tag_items(parsed)
        return _clean_tag_items(text.split(","))
    if pd.isna(value):
        return []
    return _clean_tag_items([value])


def parse_tags_column(df: pd.DataFrame) -> pd.DataFrame:
    """df를 복사한 뒤 tags 열의 각 원소를 list[str]로 정규화해 반환합니다."""
    result = df.copy()
    parsed: list[list[str]] = []
    for row_number, value in enumerate(result["tags"].tolist(), start=1):
        try:
            parsed.append(_normalize_tags(value))
        except ValueError as exc:
            raise ValueError(
                f"tags 열의 {row_number}번째 데이터 행을 읽을 수 없습니다: {exc}"
            ) from exc
    result["tags"] = parsed
    return result


def prepare_uploaded_dataframe(df_raw: pd.DataFrame) -> pd.DataFrame:
    """업로드된 원본 DataFrame을 검증·태그 파싱·정제해 반환합니다."""
    missing = validate_columns(df_raw)
    if missing:
        raise ValueError(f"필수 컬럼 누락: {', '.join(missing)}")
    return clean_analysis_dataframe(parse_tags_column(df_raw))


def get_available_tags(df_clean: pd.DataFrame) -> list[str]:
    """선택 가능한 태그 목록을 "전체" + 가나다순 고유 태그로 반환합니다."""
    if df_clean.empty or "tags" not in df_clean.columns:
        return [ALL_TAGS]
    unique_tags = {
        tag
        for tags in df_clean["tags"].tolist()
        if isinstance(tags, (list, tuple))
        for tag in tags
        if isinstance(tag, str) and tag
    }
    # "전체"는 필터 해제를 뜻하는 예약어이므로 실제 태그와 겹쳐도 한 번만 넣습니다.
    unique_tags.discard(ALL_TAGS)
    return [ALL_TAGS, *sorted(unique_tags)]


def filter_analyses(
    df_clean: pd.DataFrame,
    min_score: float = 0.0,
    selected_tag: str = ALL_TAGS,
) -> pd.DataFrame:
    """최소 점수와 선택 태그 조건을 만족하는 행만 복사해 반환합니다."""
    result = df_clean[df_clean["final_score"] >= min_score]
    if selected_tag != ALL_TAGS:
        has_tag = [
            isinstance(tags, (list, tuple)) and selected_tag in tags
            for tags in result["tags"].tolist()
        ]
        # result[has_tag]는 빈 리스트를 "열 0개 선택"으로 해석하므로 행 선택임을 명시합니다.
        result = result.loc[has_tag]
    return result.copy()


def summarize_photo_dashboard(df_clean: pd.DataFrame) -> dict[str, Any]:
    """대시보드 지표와 표용 DataFrame을 고정 키 딕셔너리로 반환합니다."""
    insights = aggregate_photo_insights(df_clean)

    if df_clean.empty:
        avg_score = 0.0
        valid_date_count = 0
    else:
        avg_score = round(float(df_clean["final_score"].mean()), 2)
        valid_date_count = int(df_clean["captured_at"].notna().sum())

    monthly_rows = [
        {"year_month": year_month, "count": stats["count"], "avg_score": stats["avg_score"]}
        for year_month, stats in insights["monthly_trend"].items()
    ]
    monthly_df = pd.DataFrame(monthly_rows, columns=MONTHLY_COLUMNS)
    tags_df = pd.DataFrame(insights["top_tags"], columns=TAG_COLUMNS)

    return {
        "total_photos": int(insights["total_photos"]),
        "avg_score": avg_score,
        "valid_date_count": valid_date_count,
        "monthly_df": monthly_df,
        "tags_df": tags_df,
        "insights": insights,
    }


def count_dropped_rows(df_raw: pd.DataFrame, df_clean: pd.DataFrame) -> int:
    """정제 전후의 행 수 차이를 0 이상의 정수로 반환합니다."""
    return max(0, len(df_raw) - len(df_clean))


def assign_cut_grades(
    df_clean: pd.DataFrame,
    a_cutoff: float = 8.0,
    b_cutoff: float = 6.0,
) -> pd.DataFrame:
    """점수 기준으로 선별 등급을 추가한 복사본을 반환합니다."""
    for cutoff in (a_cutoff, b_cutoff):
        if isinstance(cutoff, bool) or not isinstance(cutoff, Real) or not 0 <= cutoff <= 10:
            raise ValueError("컷 기준 점수는 0점 이상 10점 이하의 숫자여야 합니다.")
    if a_cutoff <= b_cutoff:
        raise ValueError("A컷 기준 점수는 B컷 기준 점수보다 커야 합니다.")

    graded = df_clean.copy()
    graded["cut_grade"] = pd.Series("보류", index=graded.index, dtype="string")
    if not graded.empty:
        scores = graded["final_score"]
        graded.loc[scores >= b_cutoff, "cut_grade"] = "B컷"
        graded.loc[scores >= a_cutoff, "cut_grade"] = "A컷"
    return graded


def summarize_cut_counts(df_graded: pd.DataFrame) -> dict[str, int]:
    """A컷, B컷, 보류 건수를 세며 없는 등급은 0으로 반환합니다."""
    counts = df_graded["cut_grade"].value_counts()
    return {grade: int(counts.get(grade, 0)) for grade in ("A컷", "B컷", "보류")}


def group_photo_sessions(df_clean: pd.DataFrame, gap_days: int = 1) -> pd.DataFrame:
    """촬영일(captured_at) 간격을 기준으로 사진들을 출사/여행 세션으로 묶는다.

    인접한 촬영일 사이의 간격이 gap_days일을 초과하면 새로운 세션으로 분리한다.
    날짜 정보가 없는 행은 별도로 "날짜 미상 (N장)" 세션으로 묶는다.

    Args:
        df_clean: "captured_at" 컬럼을 포함한 정제된 DataFrame.
        gap_days: 같은 세션으로 볼 최대 허용 간격(일). 기본 1일.

    Returns:
        "session_label" 컬럼이 추가된 DataFrame 복사본.
    """
    df = df_clean.copy()

    # captured_at을 datetime으로 변환 (실패/결측은 NaT)
    captured = pd.to_datetime(df["captured_at"], errors="coerce")
    df["_captured_dt"] = captured

    has_date_mask = df["_captured_dt"].notna()
    df_with_date = df[has_date_mask].copy()
    df_no_date = df[~has_date_mask].copy()

    session_labels = pd.Series(index=df.index, dtype="object")

    if not df_with_date.empty:
        # 날짜 오름차순 정렬 후 간격 기준으로 세션 그룹 번호 부여
        df_with_date = df_with_date.sort_values("_captured_dt")
        date_diff = df_with_date["_captured_dt"].diff().dt.days
        new_session = (date_diff.isna()) | (date_diff > gap_days)
        session_id = new_session.cumsum()

        df_with_date["_session_id"] = session_id

        # 세션별 시작일/종료일/장수로 라벨 생성
        grouped = df_with_date.groupby("_session_id")["_captured_dt"]
        session_label_map = {}
        for sid, dates in grouped:
            start = dates.min().strftime("%Y-%m-%d")
            end = dates.max().strftime("%Y-%m-%d")
            count = len(dates)
            if start == end:
                label = f"{start} ({count}장)"
            else:
                label = f"{start} ~ {end} ({count}장)"
            session_label_map[sid] = label

        df_with_date["session_label"] = df_with_date["_session_id"].map(session_label_map)
        session_labels.loc[df_with_date.index] = df_with_date["session_label"]

    if not df_no_date.empty:
        label = f"날짜 미상 ({len(df_no_date)}장)"
        session_labels.loc[df_no_date.index] = label

    df["session_label"] = session_labels
    df = df.drop(columns=["_captured_dt"])

    return df

def get_available_sessions(df_with_sessions: pd.DataFrame) -> list[str]:
    """세션 그룹 선택용 드롭다운 옵션 목록을 반환한다.

    Args:
        df_with_sessions: group_photo_sessions()로 "session_label" 컬럼이
            추가된 DataFrame.

    Returns:
        [ALL_SESSIONS, <세션 라벨1>, <세션 라벨2>, ...] 형태의 리스트.
        세션 라벨은 등장 순서(=촬영일 순) 기준 중복 제거하여 정렬한다.
    """
    if "session_label" not in df_with_sessions.columns:
        return [ALL_SESSIONS]

    unique_labels = df_with_sessions["session_label"].dropna().drop_duplicates().tolist()

    return [ALL_SESSIONS] + unique_labels


def filter_by_session(
    df_with_sessions: pd.DataFrame,
    selected_session: str = ALL_SESSIONS,
) -> pd.DataFrame:
    """선택된 출사/여행 묶음에 해당하는 행만 필터링한다.

    Args:
        df_with_sessions: group_photo_sessions()로 "session_label" 컬럼이
            추가된 DataFrame.
        selected_session: 필터링할 세션 라벨. ALL_SESSIONS면 전체 반환.

    Returns:
        필터링된 DataFrame 복사본.
    """
    if selected_session == ALL_SESSIONS or "session_label" not in df_with_sessions.columns:
        return df_with_sessions.copy()
    return df_with_sessions[df_with_sessions["session_label"] == selected_session].copy()


def get_best_shots(df_graded: pd.DataFrame, top_n: int = 3) -> pd.DataFrame:
    """final_score 기준 상위 top_n개의 대표샷(Best Shot)을 선정한다.

    Args:
        df_graded: "final_score" 컬럼을 포함한 등급 매겨진 DataFrame.
        top_n: 선정할 대표샷 개수. 기본 3.

    Returns:
        final_score 내림차순 정렬된 상위 top_n행의 복사본.
    """
    if "final_score" not in df_graded.columns or df_graded.empty:
        return df_graded.copy()

    sorted_df = df_graded.sort_values("final_score", ascending=False)
    return sorted_df.head(top_n).copy()


def get_c_cut_candidates(df_graded: pd.DataFrame) -> pd.DataFrame:
    """정리 후보(C컷, cut_grade == "보류")인 사진들만 추출한다.

    Args:
        df_graded: "cut_grade" 컬럼을 포함한 등급 매겨진 DataFrame.

    Returns:
        cut_grade가 "보류"인 행만 추출한 복사본.
        (UI 표기는 "C컷 정리 후보"지만 데이터값 자체는 "보류" 그대로 사용)
    """
    if "cut_grade" not in df_graded.columns or df_graded.empty:
        return df_graded.copy()

    return df_graded[df_graded["cut_grade"] == "보류"].copy()


def _row_photo_id(row: pd.Series, fallback: Any) -> Any:
    """기준 컬럼 id를 우선 사용하고, 없거나 결측이면 filename, 그다음 인덱스를 쓴다."""
    for key in ("id", "filename"):
        value = row.get(key)
        if value is not None and not (not isinstance(value, str) and pd.isna(value)):
            return value
    return fallback


def _row_tags(row: pd.Series) -> list[str]:
    """tags 우선, 없으면 aesthetic_tags(list/dict/str/결측)를 list[str]로 반환한다."""
    for key in ("tags", "aesthetic_tags"):
        value = row.get(key)
        if isinstance(value, dict):
            value = [t for v in value.values() if isinstance(v, (list, tuple)) for t in v]
        try:
            tags = _normalize_tags(value)
        except ValueError:
            tags = []
        if tags:
            return tags
    return []


def build_genre_criteria_hint(
    genre_criteria: dict[str, list[str] | tuple[str, ...]] | None = None,
    custom_hint: str = "",
    max_custom_chars: int = 300,
) -> str:
    """장르별 선택 기준과 자유 촬영 의도를 프롬프트용 단일 문자열로 결합한다."""
    parts: list[str] = []
    if isinstance(genre_criteria, dict):
        for genre, allowed in GENRE_CRITERIA_OPTIONS.items():
            raw_selected = genre_criteria.get(genre)
            if not isinstance(raw_selected, (list, tuple)):
                continue
            allowed_set = set(allowed)
            valid = [
                item for item in dict.fromkeys(raw_selected)
                if isinstance(item, str) and item in allowed_set
            ]
            if valid:
                parts.append(f"{genre}: {', '.join(valid)}")

    cleaned_custom = custom_hint.strip()[:max_custom_chars] if isinstance(custom_hint, str) else ""
    sections: list[str] = []
    if parts:
        sections.append("[장르별 선별 기준] " + " | ".join(parts))
    if cleaned_custom:
        sections.append(cleaned_custom if not parts else f"[추가 촬영 의도] {cleaned_custom}")
    return "\n".join(sections)


def build_culling_summary(
    df_graded: pd.DataFrame,
    summary: dict[str, Any],
    cut_counts: dict[str, int],
    session_label: str = ALL_SESSIONS,
    culling_criteria: str = "",
    anonymize_ids: bool = True,
    a_cutoff: float | None = None,
    b_cutoff: float | None = None,
) -> dict[str, Any]:
    """LLM용 집계 요약을 만들고 기본적으로 대표샷 ID를 순위로 대체한다.

    Args:
        df_graded: "final_score", "cut_grade", "aesthetic_tags" 등을 포함한
            등급 매겨진 DataFrame.
        summary: summarize_photo_dashboard() 등에서 생성된 기존 요약 dict
            (예: avg_score 등 포함).
        cut_counts: summarize_cut_counts() 결과 (A/B/C컷 개수).
        session_label: 현재 선택된 출사/여행 묶음 라벨. 기본 "전체 묶음".
        culling_criteria: 사용자가 설정한 장르별 선별 기준 요약 문자열(선택).
        anonymize_ids: 기본값 True이면 대표샷 ID를 photo_#1부터 부여한다.
            원본 ID가 필요한 로컬 처리에서만 False로 지정한다.
        a_cutoff: 현재 A컷 기준 점수(선택). b_cutoff와 함께 주면 grade_thresholds 포함.
        b_cutoff: 현재 B컷 기준 점수(선택). 미만은 C컷(보류)로 정의된다.

    Returns:
        session_label, total_photos, avg_score, a_cut_count, b_cut_count,
        c_cut_count, best_shots(id/final_score/tags 상위 3건),
        top_tags, bottom_tags 키를 포함하는 요약 dict. 자유 입력 문구는 변경하지 않는다.
    """
    total_photos = len(df_graded)
    avg_score = summary.get("avg_score", 0)

    def _clean_optional_text(val: Any) -> str | None:
        if isinstance(val, str):
            text = val.strip()
            if text and text not in ("None", "nan", "NaT"):
                return text
        return None

    def _serialize_summary_shot(row: pd.Series, index: Any, shot_id: Any) -> dict[str, Any]:
        shot: dict[str, Any] = {
            "id": shot_id,
            "final_score": row.get("final_score"),
            "tags": _row_tags(row),
        }
        # #58/#53/#50: 세부 점수·등급·초점·피사체 요약·평가 이유가 있으면 함께 전달(없으면 생략해 하위 호환 유지)
        for key in (
            "cut_grade",
            "composition_score",
            "lighting_score",
            "color_score",
            "technique_score",
        ):
            val = row.get(key)
            if val is not None and not (not isinstance(val, str) and pd.isna(val)):
                shot[key] = val
        for text_key in ("focus_status", "subject_summary", "score_reason"):
            cleaned_text = _clean_optional_text(row.get(text_key))
            if cleaned_text:
                shot[text_key] = cleaned_text
        return shot

    top3 = get_best_shots(df_graded, top_n=3)
    best_shots = [
        _serialize_summary_shot(
            row,
            index,
            _row_photo_id(row, index) if anonymize_ids is False else f"photo_#{rank}",
        )
        for rank, (index, row) in enumerate(top3.iterrows(), start=1)
    ]

    c_cut_samples: list[dict[str, Any]] = []
    if "cut_grade" in df_graded.columns and not df_graded.empty:
        c_rows = df_graded[df_graded["cut_grade"] == "보류"]
        if not c_rows.empty:
            if "final_score" in c_rows.columns:
                c_rows = c_rows.sort_values(by="final_score", ascending=True, na_position="last")
            raw_samples = [
                _serialize_summary_shot(
                    row,
                    index,
                    _row_photo_id(row, index) if anonymize_ids is False else f"c_cut_#{rank}",
                )
                for rank, (index, row) in enumerate(c_rows.head(5).iterrows(), start=1)
            ]
            # 진단 상세(초점/요약/이유)가 있는 경우에만 선택 키로 포함해 기존 최소 스키마와 호환 유지
            if any(
                any(k in sample for k in ("focus_status", "subject_summary", "score_reason"))
                for sample in raw_samples
            ):
                c_cut_samples = raw_samples

    # 태그 빈도 집계 (PII 없는 감성 태그만 사용; tags 우선, 없으면 aesthetic_tags)
    tag_counter: dict[str, int] = {}
    for _, row in df_graded.iterrows():
        for tag in _row_tags(row):
            tag_counter[tag] = tag_counter.get(tag, 0) + 1

    sorted_tags = sorted(tag_counter.items(), key=lambda x: x[1], reverse=True)
    top_tags = [t for t, _ in sorted_tags[:5]]
    bottom_tags = [t for t, _ in sorted_tags[-5:]] if sorted_tags else []

    payload: dict[str, Any] = {
        "session_label": session_label,
        "total_photos": total_photos,
        "avg_score": avg_score,
        "a_cut_count": cut_counts.get("A컷", 0),
        "b_cut_count": cut_counts.get("B컷", 0),
        "c_cut_count": cut_counts.get("보류", 0),
        "best_shots": best_shots,
        "top_tags": top_tags,
        "bottom_tags": bottom_tags,
    }
    if c_cut_samples:
        payload["c_cut_samples"] = c_cut_samples
    if isinstance(culling_criteria, str) and culling_criteria.strip():
        payload["culling_criteria"] = culling_criteria.strip()
    if (
        a_cutoff is not None
        and b_cutoff is not None
        and not isinstance(a_cutoff, bool)
        and not isinstance(b_cutoff, bool)
        and isinstance(a_cutoff, Real)
        and isinstance(b_cutoff, Real)
    ):
        payload["grade_thresholds"] = {
            "a_cut_min": float(a_cutoff),
            "b_cut_min": float(b_cutoff),
            "c_cut_hold_below": float(b_cutoff),
        }
    return payload


def request_culling_report(
    summary_context: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, int | str]]:
    """llm_service.generate_culling_report()를 호출하는 래퍼.

    Args:
        summary_context: build_culling_summary()가 생성한 PII 제외 요약 dict.

    Returns:
        (report_dict, usage_dict) — llm_service.generate_culling_report()의
        반환값을 그대로 전달.
    """
    return llm_service.generate_culling_report(summary_context)


def request_ai_reply(
    messages: list[dict[str, str]],
    summary_context: dict[str, Any] | None = None,
) -> tuple[str, dict[str, int | str]]:
    """llm_service.generate_chat_reply()를 호출하는 래퍼.

    Mock 모드에서는 기존 12주차 규칙 기반 조언을 그대로 반환해 하위 호환을 유지한다.
    """
    if llm_service.is_mock_mode():
        reply_text = _build_mock_ai_reply(messages, summary_context)
        usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
            "model": "mock",
        }
        return reply_text, usage
    return llm_service.generate_chat_reply(messages, summary_context)


def _build_mock_ai_reply(
    messages: list[dict[str, str]],
    summary_context: dict[str, Any] | None = None,
) -> str:
    """[12주차] 기존 get_ai_reply의 Mock 로직을 그대로 옮긴 내부 헬퍼."""
    question = messages[-1].get("content", "").strip() if messages else ""
    if not question:
        return "[MOCK] 사진 선별이나 감성 태그에 대해 질문을 입력해 주세요."

    if "태그" in question:
        advice = "상위 태그의 공통점을 살펴보고, 각 태그가 잘 드러나는 사진을 대표 컷으로 골라보세요."
    elif "B컷" in question or "보류" in question:
        advice = "B컷과 보류 사진은 비슷한 A컷과 비교해 초점과 구도를 확인하고, 고유한 순간은 남겨보세요."
    else:
        advice = "A컷을 먼저 비교하고, 비슷한 구도에서는 초점과 촬영 의도가 가장 잘 드러나는 사진을 골라보세요."

    context = summary_context or {}
    facts = []
    if "total_photos" in context:
        facts.append(f"사진 {context['total_photos']}장")
    if "avg_score" in context:
        facts.append(f"평균 {context['avg_score']:.2f}점")
    for key, grade in (("a_cut_count", "A컷"), ("b_cut_count", "B컷")):
        if key in context:
            facts.append(f"{grade} {context[key]}장")

    tags = []
    for item in context.get("top_tags") or ():
        tag = item.get("tag") if isinstance(item, dict) else item
        if isinstance(tag, str) and tag.strip():
            tags.append(tag.strip())
    if tags:
        facts.append(f"상위 태그 {', '.join(tags[:3])}")
    stats = f"현재 집계는 {', '.join(facts)}입니다. " if facts else ""
    if context.get("total_photos") == 0:
        advice = "필터 범위를 넓혀 사진이 표시된 뒤 다시 비교해 보세요."
    return f"[MOCK] {stats}{advice}"


def get_ai_reply(
    messages: list[dict[str, str]],
    summary_context: dict[str, Any] | None = None,
) -> str:
    """[12주차] 시그니처 유지, 내부는 request_ai_reply() 위임으로 교체."""
    reply_text, _usage = request_ai_reply(messages, summary_context)
    return reply_text


def evaluate_uploaded_photos(
    uploaded_items: list[tuple[str, bytes]],
    hint: str = "",
    max_photos: int = 5,
) -> tuple[pd.DataFrame, list[dict[str, str]], dict[str, int | str]]:
    if not uploaded_items:
        return pd.DataFrame(), [], {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
            "model": "mock",
        }

    if len(uploaded_items) > max_photos:
        raise ValueError(f"사진은 최대 {max_photos}장까지 업로드할 수 있습니다.")

    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    mock_mode = llm_service.is_mock_mode()
    active_model = "mock" if mock_mode else llm_service.get_active_model()
    total_input = 0
    total_output = 0
    total_cache_creation = 0
    total_cache_read = 0
    used_models: list[str] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        for filename, raw_bytes in uploaded_items:
            tmp_path = os.path.join(tmp_dir, filename)
            try:
                with open(tmp_path, "wb") as f:
                    f.write(raw_bytes)

                prepared = prepare_photo(tmp_path)
                if not mock_mode:
                    # 이전 사진의 사용량이 남아 이중 집계되지 않도록 초기화
                    llm_service.reset_last_vision_usage()
                analysis = analyze_with_gemini(
                    prepared,
                    model=llm_service.get_active_model(),
                    hint=hint,
                )

                tags = analysis.get("aesthetic_tags", [])
                if isinstance(tags, dict):
                    flattened = []
                    for v in tags.values():
                        if isinstance(v, list):
                            flattened.extend(v)
                    tags = flattened
                tags = _clean_tag_items(tags) if isinstance(tags, (list, tuple)) else []
                analysis["aesthetic_tags"] = tags
                # CSV 계약 컬럼(tags)은 aesthetic_tags와 동일 내용의 별도 리스트
                analysis["tags"] = list(tags)

                captured_at = analysis.get("captured_at")
                if not (isinstance(captured_at, str) and captured_at.strip()) and isinstance(prepared, dict):
                    safe_exif = prepared.get("safe_exif")
                    if isinstance(safe_exif, dict):
                        captured_at = safe_exif.get("captured_at")
                if isinstance(captured_at, str) and captured_at.strip():
                    stripped_dt = captured_at.strip()
                    if ":" in stripped_dt[:10]:
                        analysis["captured_at"] = stripped_dt[:10].replace(":", "-")
                    else:
                        analysis["captured_at"] = stripped_dt
                else:
                    analysis["captured_at"] = None  # EXIF 촬영일 없음 → 컬럼은 유지

                analysis["filename"] = filename
                # CSV 기준 컬럼 id: 업로드 파일명(중복 시 순번을 붙여 유일하게 유지)
                photo_id = filename
                existing = {r["id"] for r in results}
                suffix = 2
                while photo_id in existing:
                    photo_id = f"{filename}#{suffix}"
                    suffix += 1
                analysis["id"] = photo_id

                if not mock_mode:
                    photo_usage = llm_service.get_last_vision_usage()
                    total_input += int(photo_usage.get("input_tokens", 0) or 0)
                    total_output += int(photo_usage.get("output_tokens", 0) or 0)
                    total_cache_creation += int(photo_usage.get("cache_creation_input_tokens", 0) or 0)
                    total_cache_read += int(photo_usage.get("cache_read_input_tokens", 0) or 0)
                    if photo_usage.get("model"):
                        used_models.append(str(photo_usage["model"]))
                results.append(analysis)

            except (ValueError, OSError):
                # UI에 그대로 표시되므로 경로나 응답 원문이 담길 수 있는 예외는 전달하지 않는다.
                errors.append({
                    "filename": filename,
                    "error": "손상된 파일인지 확인하고, 정상 파일이면 다시 시도해 주세요.",
                })
            # AuthenticationError/RateLimitError/APIConnectionError/
            # APITimeoutError/RuntimeError는 전파됨 (except하지 않음)

    if mock_mode:
        usage: dict[str, int | str] = {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
            "model": "mock",
        }
    else:
        unique_models = list(dict.fromkeys(used_models))
        usage = {
            "input_tokens": total_input,
            "output_tokens": total_output,
            "cache_creation_input_tokens": total_cache_creation,
            "cache_read_input_tokens": total_cache_read,
            "model": ", ".join(unique_models) if unique_models else active_model,
        }
    return pd.DataFrame(results), errors, usage


def format_vision_results_for_csv(df_eval: pd.DataFrame) -> pd.DataFrame:
    """Vision 평가 결과 DataFrame을 탭 2 CSV 스키마와 호환되는 내보내기용 복사본으로 변환한다."""
    if df_eval is None or df_eval.empty:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    export = df_eval.copy()
    if "id" not in export.columns:
        if "filename" in export.columns:
            export["id"] = export["filename"]
        else:
            export["id"] = [f"photo_{i + 1}" for i in range(len(export))]
    if "final_score" not in export.columns:
        export["final_score"] = None
    if "captured_at" not in export.columns:
        export["captured_at"] = ""
    else:
        export["captured_at"] = [
            "" if val is None or (not isinstance(val, str) and pd.isna(val)) else str(val)
            for val in export["captured_at"].tolist()
        ]

    if "tags" not in export.columns and "aesthetic_tags" in export.columns:
        export["tags"] = export["aesthetic_tags"]
    if "tags" not in export.columns:
        export["tags"] = ["[]"] * len(export)
    else:
        export["tags"] = [
            json.dumps(_normalize_tags(val), ensure_ascii=False)
            for val in export["tags"].tolist()
        ]

    extra_cols = [
        col for col in export.columns
        if col not in REQUIRED_COLUMNS and col != "aesthetic_tags"
    ]
    return export[[*REQUIRED_COLUMNS, *extra_cols]].copy()
