"""Build a Markdown summary from the saved end-to-end pytest report."""

import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree
from zoneinfo import ZoneInfo


E2E_SCENARIOS = {
    "test_meeting_and_waitlist": (
        "Публикация и поиск встречи, ручное решение организатора по заявкам и лист ожидания."
    ),
    "test_meeting_geocoding_feed_and_waitlist": (
        "Создание встречи, фоновое геокодирование и публикация; поиск в ленте "
        "по названию и радиусу; две принятые заявки, лист ожидания и переход "
        "участника из очереди после отзыва заявки."
    ),
    "test_geocoding_rate_and_cache": (
        "При создании встреч проверяется интервал между обращениями к геокодеру. "
        "Повторные адреса обслуживаются из кэша."
    ),
    "test_geocoder_unavailable_and_manual_location": (
        "При сбое геокодера создание встречи остается доступным; организатор "
        "задает точку вручную. После восстановления геокодера новые адреса "
        "обрабатываются, а ручные координаты сохраняются."
    ),
    "test_concurrent_applications_never_exceed_capacity": (
        "Шесть участников одновременно подают заявки на два места: "
        "ровно двое приняты, четверо попадают в лист ожидания, "
        "счетчик мест не превышает вместимость."
    ),
}


def suite(path: Path) -> tuple[int, int, int, int, float, list[str]]:
    root = ElementTree.parse(path).getroot()
    node = root if root.tag == "testsuite" else root.find("testsuite")
    if node is None:
        raise ValueError(f"В {path} нет элемента testsuite")
    tests = int(node.attrib["tests"])
    skipped = int(node.attrib["skipped"])
    failed = int(node.attrib["failures"])
    errors = int(node.attrib["errors"])
    passed = tests - skipped - failed - errors
    cases = [case.attrib["name"] for case in node.findall("testcase")]
    return passed, skipped, failed, errors, float(node.attrib["time"]), cases


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    args = parser.parse_args()
    e2e = suite(args.reports / "junit-e2e.xml")
    revision = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
    timestamp = datetime.now(ZoneInfo("Europe/Moscow")).strftime("%d.%m.%Y %H:%M МСК")
    lines = [
        "# Интеграционное тестирование PolyMeet",
        "",
        f"Сводка сформирована {timestamp} (текущая ревизия Git на момент формирования: `{revision}`).",
        "Рабочее дерево содержит незакоммиченные изменения."
        if dirty
        else "Рабочее дерево чистое.",
        "",
        "| Набор | Пройдено | Пропущено | Ошибок и падений | Время |",
        "|---|---:|---:|---:|---:|",
        f"| Сквозные HTTP-сценарии | {e2e[0]} | {e2e[1]} | {e2e[2] + e2e[3]} | {e2e[4]:.1f} с |",
        "",
        "## Сквозные сценарии",
        "",
        *[f"- `{name}` — {E2E_SCENARIOS.get(name, 'Описание не добавлено.')}" for name in e2e[5]],
        "",
        "Сквозные тесты обращались к отдельным процессам API, worker и фейкового Nominatim.",
        "Они использовали отдельные PostgreSQL и Redis из `docker-compose.test.yml`.",
        "",
        "Подробные результаты прогона сохранены в `junit-e2e.xml`.",
        "",
    ]
    output = args.reports / "summary.md"
    output.write_text("\n".join(lines), encoding="utf-8")
    print(output.read_text(encoding="utf-8"))
    print(f"Отчёт сохранён: {output}")


if __name__ == "__main__":
    main()
