from __future__ import annotations

from .joins import _left_join, _safe_number, _clamp_01


def _build_oee_dataframe(
    shifts_for_oee: list[dict],
    plan_for_oee: list[dict],
    production_table: list[dict],
    rejection_table: list[dict],
    tasks_for_oee: list[dict],
    line_name_map: dict[int, str],
    productivity_map: dict[int, int],
) -> list[dict]:
    key_fields = ["line_id", "date", "shift"]

    oee_rows: list[dict] = [dict(row) for row in shifts_for_oee]
    _left_join(oee_rows, plan_for_oee, key_fields)
    _left_join(oee_rows, shifts_for_oee, key_fields)
    _left_join(oee_rows, production_table, key_fields)
    _left_join(oee_rows, rejection_table, key_fields)
    _left_join(oee_rows, tasks_for_oee, key_fields)

    numeric_fields = [
        "available_time",
        "plan_production",
        "production",
        "rejection",
        "Технические простои",
        "Организационные простои",
        "Плановые простои",
        "Переналадка",
        "Другие причины",
        "Плановые простои (факт)",
        "Внеплановые простои (факт)",
        "Всего простои (факт)",
    ]

    for row in oee_rows:
        line_id = row.get("line_id")
        row["line_name"] = line_name_map.get(line_id)
        row["max_productivity"] = _safe_number(productivity_map.get(line_id))

        for field in numeric_fields:
            if field not in row or row[field] is None:
                row[field] = 0
            row[field] = _safe_number(row[field])

        available_time = row["available_time"]
        planned_downtime = row["Плановые простои (факт)"]
        total_downtime = row["Всего простои (факт)"]
        production = row["production"]
        rejection = row["rejection"]
        max_productivity = row["max_productivity"]

        calc_time = max(0.0, available_time - planned_downtime)
        fact_time = max(0.0, available_time - total_downtime)

        if fact_time > 0:
            fact_productivity = production / fact_time * 60
        else:
            fact_productivity = 0.0
        if calc_time > 0:
            availability = fact_time / calc_time
        else:
            availability = 0.0
        if fact_time > 0 and max_productivity > 0:
            performance = production / ((fact_time / 60) * max_productivity)
        else:
            performance = 0.0
        if production > 0:
            quality = (production - rejection) / production
        else:
            quality = 0.0
        oee = availability * performance * quality

        row["calc_time"] = _safe_number(calc_time)
        row["fact_time"] = _safe_number(fact_time)
        row["fact_productivity"] = _safe_number(fact_productivity)
        row["A"] = _clamp_01(_safe_number(availability))
        row["P"] = _clamp_01(_safe_number(performance))
        row["Q"] = _clamp_01(_safe_number(quality))
        row["OEE"] = _clamp_01(_safe_number(oee))

    return oee_rows
