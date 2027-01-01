"""Projection des agrégats quotidiens de LiteLLM. Aucune métadonnée de clé dans le résultat."""

from datetime import UTC, date, datetime, timedelta

from .gateway import Uncertain
from .store import MODELS

COLUMNS = {
    "api_requests": "requests",
    "prompt_tokens": "input",
    "completion_tokens": "output",
    "failed_requests": "errors",
}


def metrics(row):
    if not isinstance(row, dict) or not isinstance(row.get("metrics"), dict):
        raise Uncertain
    values = row["metrics"]
    result = {}
    for field, column in COLUMNS.items():
        value = values.get(field)
        if type(value) is not int or not 0 <= value <= 2**53 - 1:
            raise Uncertain
        result[column] = value
    if result["errors"] > result["requests"]:
        raise Uncertain
    return result


def page_rows(response, uid, start, end, page, seen):
    meta = response.get("metadata")
    rows = response.get("results")
    if (
        not isinstance(rows, list)
        or len(rows) > 7
        or not isinstance(meta, dict)
        or type(meta.get("page")) is not int
        or meta["page"] != page
        or type(meta.get("total_pages")) is not int
        or not 0 <= meta["total_pages"] <= 7
        or meta.get("has_more") is not (page < meta["total_pages"])
        or (rows and page > meta["total_pages"])
        or (not rows and meta["total_pages"] > 0)
    ):
        raise Uncertain
    output = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("date"), str):
            raise Uncertain
        try:
            day = date.fromisoformat(row["date"])
        except ValueError:
            raise Uncertain from None
        if not start <= day <= end or day in seen or day.isoformat() != row["date"]:
            raise Uncertain
        seen.add(day)
        breakdown = row.get("breakdown")
        if not isinstance(breakdown, dict):
            raise Uncertain
        entities, groups = breakdown.get("entities"), breakdown.get("model_groups")
        if (
            not isinstance(entities, dict)
            or set(entities) != {uid}
            or not isinstance(groups, dict)
            or not groups
            or not set(groups) <= set(MODELS)
        ):
            raise Uncertain
        totals = metrics(row)
        parts = {model: metrics(info) for model, info in groups.items()}
        if metrics(entities[uid]) != totals or any(
            sum(part[k] for part in parts.values()) != v for k, v in totals.items()
        ):
            raise Uncertain
        for model, values in parts.items():
            output.append(
                {"day": (day - date(1970, 1, 1)).days, "model": model, **values}
            )
    return output, meta["total_pages"]


def daily_activity(fetch, uid, start_timestamp):
    start = datetime.fromtimestamp(start_timestamp, UTC).date()
    end = start + timedelta(days=6)
    seen = set()
    rows = []
    pages = None
    for page in range(1, 8):
        result = fetch(
            "GET",
            "/user/daily/activity",
            {
                "user_id": uid,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "page": page,
                "page_size": 7,
            },
        )
        records, count = page_rows(result, uid, start, end, page, seen)
        if pages is not None and count != pages:
            raise Uncertain
        pages = count
        rows.extend(records)
        if page >= pages:
            return rows
    raise Uncertain
