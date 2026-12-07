"""Summarize saved Locust HTML results without changing the raw reports."""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "tests/load/profiles.json").read_text(encoding="utf-8"))
REPORTS = ROOT / "reports/load"

TARGET_P95_MS = {
    "GET /api/v1/categories": 150,
    "GET /api/v1/meetings": 200,
    "GET /api/v1/meetings (radius)": 200,
    "GET /api/v1/meetings/map": 200,
    "GET /api/v1/meetings/{id}": 150,
    "POST /api/v1/meetings": 300,
    "POST /api/v1/meetings/{id}/applications": 300,
}


def final_statistics(path: Path) -> list[dict]:
    html = path.read_text(encoding="utf-8")
    marker = "window.templateArgs = "
    if marker not in html:
        raise RuntimeError(f"В {path} нет итоговых данных Locust")
    data, _ = json.JSONDecoder().raw_decode(html.split(marker, 1)[1])
    return data["requests_statistics"]


def main() -> None:
    sections = [
        "# Нагрузочное тестирование PolyMeet",
        "",
        f"Отчёт собран {datetime.now(ZoneInfo('Europe/Moscow')):%d.%m.%Y %H:%M} МСК.",
        "Инструмент: Locust 2.47.0. Сценарий: `tests/load/locustfile.py`.",
        "Регистрация виртуальных пользователей исключена из статистики запросов.",
        "",
        "| Профиль | Пользователи | Длительность | Запросы | RPS | p95, мс | p99, мс | Ошибки | Запись |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    details: list[str] = []
    found = 0
    for name, config in PROFILES.items():
        path = REPORTS / name / "report.html"
        if not path.exists():
            continue
        found += 1
        data = final_statistics(path)
        aggregate = next((row for row in data if row["name"] == "Aggregated"), None)
        if aggregate is None:
            raise RuntimeError(f"В {path} нет итоговой строки Aggregated")
        requests = int(aggregate["num_requests"])
        failures = int(aggregate["num_failures"])
        measured = [row for row in data if row["name"] != "Aggregated"]
        writes = sum(
            int(row["num_requests"])
            for row in measured
            if row["method"] in ("POST", "PUT", "PATCH", "DELETE")
        )
        write_share = (100 * writes / requests) if requests else 0
        sections.append(
            f"| {name} | {config['users']} | {config['duration_seconds']} с | {requests} | "
            f"{aggregate['total_rps']:.2f} | {aggregate['response_time_percentile_0.95']:.0f} | "
            f"{aggregate['response_time_percentile_0.99']:.0f} | {failures} | {write_share:.1f}% |"
        )
        details.extend(["", f"## {name}: задержки по операциям", ""])
        details.extend(
            [
                "| Операция | Запросы | p95, мс | Цель p95, мс | Ошибки |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for row in measured:
            operation = row["name"]
            target = TARGET_P95_MS.get(operation)
            details.append(
                f"| {operation} | {row['num_requests']} | {row['response_time_percentile_0.95']:.0f} | "
                f"{target if target is not None else '—'} | {row['num_failures']} |"
            )

    if found == 0:
        raise RuntimeError("Нет HTML-отчётов Locust в reports/load/<profile>/report.html")
    sections.extend(
        [
            "",
            "Три прогона используют отдельные Compose-проекты и свежие тестовые базы.",
            "Locust и Docker работали на одном Mac; результаты относятся к этому стенду.",
            "Метрики взяты из итогового HTML Locust; периодический CSV может не содержать последние запросы.",
            *details,
            "",
        ]
    )
    output = REPORTS / "summary.md"
    output.write_text("\n".join(sections), encoding="utf-8")
    print(output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
