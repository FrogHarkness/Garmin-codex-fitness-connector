"""Normalize the user's Garmin body composition and fitness estimates."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from math import isfinite

from garmin_api import DATASETS, SOURCE, GarminAPI, GarminError, parse_date


BODY_FIELDS = (
    ("weight", "weight_kg", 1000),
    ("bmi", "bmi", 1),
    ("bodyFat", "body_fat_percent", 1),
    ("bodyWater", "body_water_percent", 1),
    ("boneMass", "bone_mass_kg", 1000),
    ("muscleMass", "muscle_mass_kg", 1000),
    ("metabolicAge", "metabolic_age_years", 1),
    ("visceralFat", "visceral_fat_index", 1),
    ("physiqueRating", "physique_rating", 1),
)
METRICS = ("body_composition", "vo2_max", "fitness_age")
VO2_CATEGORIES = ("generic", "cycling", "rowing")
SPORTS = ("running", "walking", "cycling", "rowing", "generic")


def _positive(value: object) -> float | int | None:
    if (type(value) is int or (type(value) is float and isfinite(value))) and value > 0:
        return value
    return None


def _local_date(value: object) -> date | None:
    if not isinstance(value, str) or len(value) < 10:
        return None
    try:
        return parse_date(value[:10])
    except GarminError:
        return None


def _utc_timestamp(value: object) -> str | None:
    milliseconds = _positive(value)
    if milliseconds is None:
        return None
    try:
        return datetime.fromtimestamp(milliseconds / 1000, timezone.utc).isoformat()
    except (OSError, OverflowError, ValueError):
        return None


def _date_windows(start: date, end: date, maximum_days: int) -> Iterator[tuple[date, date]]:
    while start <= end:
        last = start + timedelta(days=min(maximum_days - 1, (end - start).days))
        yield start, last
        if last == end:
            return
        start = last + timedelta(days=1)


def _read_ranges(api: GarminAPI, dataset: str, start: date, end: date):
    # Garmin's all-weigh-ins route enforces 364 days. Use the same bounded
    # windows for VO₂ estimates to keep requests small on long histories.
    max_days = DATASETS[dataset].get("max_days", 364)
    for first, last in _date_windows(start, end, max_days):
        params = {"startDate": first.isoformat(), "endDate": last.isoformat()}
        try:
            response = api.read(dataset, params)
        except GarminError as error:
            if str(error).startswith("Garmin data request returned HTTP 404."):
                yield first, last, None
                continue
            raise
        if response is None:
            response = []
        if not isinstance(response, list) or any(not isinstance(row, dict) for row in response):
            raise GarminError(f"Garmin returned an unexpected response for {dataset}.")
        yield first, last, response


def _body_rows(rows: list[dict], first: date, last: date) -> Iterator[dict]:
    for row in rows:
        timestamp = _utc_timestamp(row.get("timestampGMT"))
        # Calendar date is in the user's Garmin timezone. Use the documented
        # local epoch date only if Garmin omitted the ISO calendar date.
        recorded = _local_date(row.get("calendarDate")) or _local_date(_utc_timestamp(row.get("date")))
        if recorded is None or not first <= recorded <= last:
            continue
        values = {}
        for original, normalized, divisor in BODY_FIELDS:
            value = _positive(row.get(original))
            if value is None or (normalized.endswith("_percent") and value > 100):
                continue
            # Garmin's Swagger describes `weight` as kilograms. Its live
            # response sends grams, consistent with the other mass fields.
            values[normalized] = value if divisor == 1 else value / divisor
        if values:
            yield {"date": recorded.isoformat(), "timestamp_utc": timestamp, **values}


def _vo2_rows(rows: list[dict], first: date, last: date, sport: str | None) -> Iterator[dict]:
    for row in rows:
        for category in VO2_CATEGORIES:
            estimate = row.get(category)
            if not isinstance(estimate, dict):
                continue
            recorded = _local_date(estimate.get("calendarDate"))
            value = _positive(estimate.get("vo2MaxPreciseValue")) or _positive(estimate.get("vo2MaxValue"))
            if recorded is None or not first <= recorded <= last or value is None:
                continue
            reported_sport = estimate.get("sport")
            reported_sport = reported_sport.lower() if isinstance(reported_sport, str) else None
            # The generic score covers Garmin's running/walking estimate.
            # Some devices report FIT sport INVALID; keep the generic score.
            activity = reported_sport if category == "generic" and reported_sport in ("running", "walking") else category
            if sport is not None and (category if sport == "generic" else activity) != sport:
                continue
            yield {
                "date": recorded.isoformat(), "category": category, "sport": activity,
                "vo2_max_ml_kg_min": value,
            }


def _range_metric(api: GarminAPI, metric: str, start: date, end: date, sport: str | None) -> dict:
    dataset = "weight_all" if metric == "body_composition" else "vo2_max"
    records: list[dict] = []
    unavailable: list[dict] = []
    completed = 0
    for first, last, raw in _read_ranges(api, dataset, start, end):
        if raw is None:
            unavailable.append({"start_date": first.isoformat(), "end_date": last.isoformat()})
            continue
        completed += 1
        if metric == "body_composition":
            records.extend(_body_rows(raw, first, last))
        else:
            records.extend(_vo2_rows(raw, first, last, sport))
    records.sort(key=lambda row: (row["date"], row.get("timestamp_utc") or ""), reverse=True)
    if metric == "body_composition":
        counts = {name: sum(name in entry for entry in records) for _, name, _ in BODY_FIELDS}
    else:
        by_sport = Counter(entry["sport"] for entry in records)
        counts = {name: by_sport[name] for name in SPORTS}
    if unavailable:
        status = "partial" if completed else "unavailable"
    else:
        status = "available" if records else "no_data"
    return {"status": status, "counts": counts, "records": records, "unavailable_ranges": unavailable}


def _fitness_age(api: GarminAPI, end: date) -> dict:
    result = {"status": "no_data", "as_of_date": end.isoformat(), "records": []}
    try:
        response = api.read("fitness_age", {"calendarDate": end.isoformat(), "fullHistoryScan": True})
    except GarminError as error:
        if str(error).startswith("Garmin data request returned HTTP 404."):
            return {**result, "status": "unavailable"}
        raise
    if response is None:
        return result
    rows = response if isinstance(response, list) else [response]
    if any(not isinstance(row, dict) for row in rows):
        raise GarminError("Garmin returned an unexpected response for fitness_age.")
    measurements = []
    for row in rows:
        fitness_age = _positive(row.get("fitnessAge"))
        recorded = _local_date(row.get("lastUpdated"))
        if fitness_age is None or (recorded and recorded > end):
            continue
        measurements.append({
            "date": recorded.isoformat() if recorded else None,
            "fitness_age_years": fitness_age,
        })
    if measurements:
        result["status"] = "available"
        result["records"] = [max(measurements, key=lambda row: row["date"] or "")]
    return result


def read_health_metrics(
    api: GarminAPI,
    start_date: str,
    end_date: str,
    metric: str = "all",
    sport: str | None = None,
) -> dict:
    """Read body composition and VO₂ by date, plus Fitness Age as of end_date."""
    start, end = parse_date(start_date), parse_date(end_date)
    if start > end:
        raise GarminError("end_date must be on or after start_date.")
    if metric not in ("all", *METRICS):
        raise GarminError("metric must be all, body_composition, vo2_max, or fitness_age.")
    if sport is not None:
        sport = sport.lower() if isinstance(sport, str) else None
        if sport not in SPORTS or metric not in ("all", "vo2_max"):
            raise GarminError("sport filters VO₂ max: use running, walking, cycling, rowing, or generic.")
    result = {"source": SOURCE, "start_date": start_date, "end_date": end_date}
    for name in METRICS if metric == "all" else (metric,):
        result[name] = _fitness_age(api, end) if name == "fitness_age" else _range_metric(api, name, start, end, sport)
    return result
