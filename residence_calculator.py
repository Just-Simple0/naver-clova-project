"""Coordinate-based residence suitability calculations for EV charger data."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd


RESIDENCE_WORD = "거주"
SUITABILITY_WORDS = ("적합", "적합성", "정합", "정합성")
DEFAULT_RADII_KM = (0.5, 1.0, 2.0)
DAEGU_ANALYSIS_POLYGONS = (
    (
        (35.60, 128.33),
        (35.78, 128.31),
        (35.95, 128.46),
        (36.03, 128.61),
        (36.02, 128.78),
        (35.90, 128.76),
        (35.80, 128.72),
        (35.62, 128.68),
    ),
    (
        (36.00, 128.44),
        (36.33, 128.44),
        (36.34, 128.84),
        (36.05, 128.86),
    ),
    (
        (35.855, 128.735),
        (35.895, 128.735),
        (35.900, 128.765),
        (35.865, 128.775),
    ),
)
REQUIRED_COLUMNS = (
    "lat",
    "lng",
    "statId",
    "is_public",
    "is_fast",
    "is_available",
    "is_charging",
    "busiNm",
)
NUMBER_PATTERN = r"[-+]?\d+(?:\.\d+)?"
LAT_LABEL_RE = re.compile(rf"(?:위도|lat(?:itude)?)\s*[:=]?\s*({NUMBER_PATTERN})", re.I)
LNG_LABEL_RE = re.compile(rf"(?:경도|lng|lon|long(?:itude)?)\s*[:=]?\s*({NUMBER_PATTERN})", re.I)
NUMBER_RE = re.compile(NUMBER_PATTERN)


@dataclass(frozen=True)
class Coordinates:
    lat: float
    lng: float


@dataclass(frozen=True)
class ResidenceAnswer:
    answer: str
    context: str
    score: float


def is_residence_suitability_question(question: str) -> bool:
    """Return True when a question asks for residence suitability."""
    compact = question.replace(" ", "")
    return RESIDENCE_WORD in compact and any(word in compact for word in SUITABILITY_WORDS)


def parse_coordinates(text: str) -> Optional[Coordinates]:
    """Parse latitude and longitude from common Korean/English coordinate forms."""
    lat_match = LAT_LABEL_RE.search(text)
    lng_match = LNG_LABEL_RE.search(text)
    if lat_match and lng_match:
        return _make_coordinates(float(lat_match.group(1)), float(lng_match.group(1)))

    numbers = [float(match.group(0)) for match in NUMBER_RE.finditer(text)]
    for first, second in zip(numbers, numbers[1:]):
        coords = _make_coordinates(first, second)
        if coords is not None:
            return coords
        coords = _make_coordinates(second, first)
        if coords is not None:
            return coords
    return None


def maybe_answer_residence_question(question: str, processed_path: Path) -> Optional[ResidenceAnswer]:
    """Return a calculation answer for residence questions, or None for normal RAG."""
    if not is_residence_suitability_question(question):
        return None

    coords = parse_coordinates(question)
    if coords is None:
        return ResidenceAnswer(
            answer=(
                "거주 적합성을 계산하려면 위도/경도를 함께 입력해 주세요. "
                "예: `위도 35.8906 경도 128.6121 거주 적합성 알려줘`"
            ),
            context="",
            score=0.0,
        )

    if not processed_path.exists():
        return ResidenceAnswer(
            answer=(
                f"전처리 데이터가 없습니다: `{processed_path}`\n\n"
                "`notebooks/01_data_analysis.ipynb`를 먼저 실행해 "
                "`data/processed/charger_clean.csv`를 생성해 주세요."
            ),
            context="",
            score=0.0,
        )

    try:
        df = load_charger_data(processed_path)
        if not is_within_analysis_bounds(df, coords):
            context = format_bounds_context(df, coords, processed_path)
            return ResidenceAnswer(
                answer=(
                    f"입력 좌표(위도 {coords.lat:.4f}, 경도 {coords.lng:.4f})는 "
                    "현재 대구광역시 충전소 데이터의 분석 범위 밖으로 보입니다. "
                    "이 프로젝트는 대구광역시 9개 구/군 충전소 데이터만 기준으로 계산합니다."
                ),
                context=context,
                score=1.0,
            )

        rows, verdict = residence_report(df, coords.lat, coords.lng)
    except Exception as exc:
        return ResidenceAnswer(
            answer=f"거주 적합성 계산 중 오류가 발생했습니다: {exc}",
            context="",
            score=0.0,
        )

    answer = format_residence_answer(coords, rows, verdict)
    context = format_residence_context(coords, rows, verdict, processed_path)
    return ResidenceAnswer(answer=answer, context=context, score=1.0)


@lru_cache(maxsize=4)
def load_charger_data(path: Path) -> pd.DataFrame:
    """Load and normalize the processed charger CSV."""
    df = pd.read_csv(path)
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"전처리 데이터에 필요한 컬럼이 없습니다: {', '.join(missing)}")

    normalized = df.loc[:, REQUIRED_COLUMNS].copy()
    normalized["lat"] = pd.to_numeric(normalized["lat"], errors="coerce")
    normalized["lng"] = pd.to_numeric(normalized["lng"], errors="coerce")
    normalized = normalized.dropna(subset=["lat", "lng"])
    for column in ("is_public", "is_fast", "is_available", "is_charging"):
        normalized[column] = to_bool_series(normalized[column])
    return normalized


def haversine_km(lat1: float, lng1: float, lat2: Sequence[float], lng2: Sequence[float]) -> np.ndarray:
    """Calculate great-circle distance in kilometers."""
    radius_km = 6371.0
    p1 = np.radians(lat1)
    p2 = np.radians(lat2)
    delta_p = np.radians(np.asarray(lat2) - lat1)
    delta_l = np.radians(np.asarray(lng2) - lng1)
    a = np.sin(delta_p / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(delta_l / 2) ** 2
    return 2 * radius_km * np.arcsin(np.sqrt(a))


def find_nearby(df: pd.DataFrame, lat: float, lng: float, radius_km: float = 2.0) -> pd.DataFrame:
    """Return chargers within the requested radius, sorted by distance."""
    nearby = df.copy()
    nearby["distance_km"] = haversine_km(lat, lng, nearby["lat"].values, nearby["lng"].values)
    return nearby[nearby["distance_km"] <= radius_km].sort_values("distance_km")


def nearby_summary(df: pd.DataFrame, lat: float, lng: float, radius_km: float = 2.0) -> Dict[str, object]:
    """Summarize charger infrastructure around a coordinate."""
    nearby = find_nearby(df, lat, lng, radius_km)
    public = nearby[nearby["is_public"]]
    return {
        "반경(km)": radius_km,
        "충전기수": len(nearby),
        "충전소수": nearby["statId"].nunique(),
        "급속충전기수": int(nearby["is_fast"].sum()),
        "급속비율(%)": percent(nearby["is_fast"]),
        "이용가능비율(%)": percent(nearby["is_available"]),
        "공용충전기수": len(public),
        "공용_급속_이용가능수": int((public["is_fast"] & public["is_available"]).sum()),
        "충전중비율(%)": percent(nearby["is_charging"]),
        "사업자수": nearby["busiNm"].nunique(),
        "최근접거리(km)": round(float(nearby["distance_km"].min()), 2) if len(nearby) else None,
    }


def residence_report(
    df: pd.DataFrame,
    lat: float,
    lng: float,
    radii: Iterable[float] = DEFAULT_RADII_KM,
) -> Tuple[List[Dict[str, object]], str]:
    """Return radius summaries and the existing 2km residence suitability verdict."""
    rows = [nearby_summary(df, lat, lng, radius) for radius in radii]
    summary_2km = next(
        (row for row in rows if float(row["반경(km)"]) == 2.0),
        nearby_summary(df, lat, lng, 2.0),
    )
    public_fast_available = int(summary_2km["공용_급속_이용가능수"])
    congestion = float(summary_2km["충전중비율(%)"])

    if int(summary_2km["공용충전기수"]) >= 20 and public_fast_available >= 3:
        verdict = "적합: 근처 공용 충전 인프라가 충분함"
    elif int(summary_2km["공용충전기수"]) >= 8:
        verdict = "보통: 충전 가능하나 선택지가 제한적"
    else:
        verdict = "부족: 근처 공용 충전기가 적어 불편할 수 있음"

    if congestion >= 25:
        verdict += " / 혼잡(충전중 비율 높음)"
    return rows, verdict


def format_residence_answer(coords: Coordinates, rows: List[Dict[str, object]], verdict: str) -> str:
    """Format the calculation result as a user-facing Markdown answer."""
    basis = next((row for row in rows if float(row["반경(km)"]) == 2.0), rows[-1])
    return "\n\n".join(
        [
            f"입력 좌표(위도 {coords.lat:.4f}, 경도 {coords.lng:.4f}) 기준 거주 적합성 계산 결과입니다.",
            format_markdown_table(rows),
            f"판정: {verdict}",
            (
                "근거: 2km 반경 내 공용 충전기 "
                f"{int(basis['공용충전기수']):,}기, 즉시 이용 가능한 공용 급속충전기 "
                f"{int(basis['공용_급속_이용가능수']):,}기, 충전중 비율 "
                f"{basis['충전중비율(%)']}%입니다."
            ),
            "분석 한계: 충전기 상태는 수집 시점 스냅샷이므로 시간대별 실제 혼잡도와 다를 수 있습니다.",
        ]
    )


def format_residence_context(
    coords: Coordinates,
    rows: List[Dict[str, object]],
    verdict: str,
    processed_path: Path,
) -> str:
    """Format calculation evidence for the reference panel."""
    return "\n".join(
        [
            f"[source: {processed_path.name}, calculation: residence_suitability]",
            f"input_lat: {coords.lat:.6f}",
            f"input_lng: {coords.lng:.6f}",
            "radii_km: 0.5, 1.0, 2.0",
            "",
            format_markdown_table(rows),
            "",
            f"verdict: {verdict}",
            "method: 2km 기준 공용충전기수와 공용_급속_이용가능수로 판정, 충전중비율 25% 이상이면 혼잡 표시",
        ]
    )


def format_bounds_context(df: pd.DataFrame, coords: Coordinates, processed_path: Path) -> str:
    """Format data bounds used for out-of-scope coordinate handling."""
    bounds = polygon_bounds(DAEGU_ANALYSIS_POLYGONS)
    data_bounds = coordinate_bounds(df)
    return "\n".join(
        [
            f"[source: {processed_path.name}, calculation: residence_suitability]",
            f"input_lat: {coords.lat:.6f}",
            f"input_lng: {coords.lng:.6f}",
            (
                "analysis_bounds: "
                f"lat {bounds[0]:.6f}..{bounds[1]:.6f}, "
                f"lng {bounds[2]:.6f}..{bounds[3]:.6f}"
            ),
            (
                "raw_data_bounds: "
                f"lat {data_bounds[0]:.6f}..{data_bounds[1]:.6f}, "
                f"lng {data_bounds[2]:.6f}..{data_bounds[3]:.6f}"
            ),
            "result: out_of_analysis_bounds",
        ]
    )


def format_markdown_table(rows: List[Dict[str, object]]) -> str:
    headers = [
        "반경(km)",
        "충전기수",
        "충전소수",
        "급속충전기수",
        "급속비율(%)",
        "이용가능비율(%)",
        "공용충전기수",
        "공용_급속_이용가능수",
        "충전중비율(%)",
        "사업자수",
        "최근접거리(km)",
    ]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        values = [format_value(row.get(header)) for header in headers]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def is_within_analysis_bounds(df: pd.DataFrame, coords: Coordinates, margin: float = 0.0) -> bool:
    del df, margin
    return any(point_in_polygon(coords, polygon) for polygon in DAEGU_ANALYSIS_POLYGONS)


def point_in_polygon(coords: Coordinates, polygon: Tuple[Tuple[float, float], ...]) -> bool:
    """Return True when a coordinate is inside a lat/lng polygon."""
    y = coords.lat
    x = coords.lng
    inside = False
    previous_y, previous_x = polygon[-1]

    for current_y, current_x in polygon:
        crosses = (current_y > y) != (previous_y > y)
        if crosses:
            boundary_x = (
                (previous_x - current_x) * (y - current_y) / (previous_y - current_y)
                + current_x
            )
            if x < boundary_x:
                inside = not inside
        previous_y, previous_x = current_y, current_x

    return inside


def polygon_bounds(polygons: Tuple[Tuple[Tuple[float, float], ...], ...]) -> Tuple[float, float, float, float]:
    points = [point for polygon in polygons for point in polygon]
    lats = [lat for lat, _ in points]
    lngs = [lng for _, lng in points]
    return min(lats), max(lats), min(lngs), max(lngs)


def coordinate_bounds(df: pd.DataFrame) -> Tuple[float, float, float, float]:
    return (
        float(df["lat"].min()),
        float(df["lat"].max()),
        float(df["lng"].min()),
        float(df["lng"].max()),
    )


def percent(series: pd.Series) -> float:
    return round(float(series.mean() * 100), 1) if len(series) else 0.0


def to_bool_series(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype(str).str.strip().str.lower().isin(("true", "1", "y", "yes"))


def format_value(value: object) -> str:
    if value is None or pd.isna(value):
        return "-"
    if isinstance(value, float):
        return f"{value:.1f}" if value == round(value, 1) else f"{value:.2f}"
    return str(value)


def _make_coordinates(lat: float, lng: float) -> Optional[Coordinates]:
    if 33.0 <= lat <= 39.0 and 124.0 <= lng <= 132.0:
        return Coordinates(lat=lat, lng=lng)
    return None
