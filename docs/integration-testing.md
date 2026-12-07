# Сквозное интеграционное тестирование PolyMeet

Сценарии отправляют HTTP-запросы к запущенному API. PostgreSQL, Redis и фоновый
обработчик работают в отдельном Compose-проекте. Имитатор Nominatim позволяет
проверять ответы и отказы геокодера без обращения к внешнему сервису.

| Тест | Что проверяет |
|---|---|
| `test_meeting_and_waitlist` | Публикация, поиск и ручное принятие заявок организатором; продвижение из листа ожидания. |
| `test_geocoding_rate_and_cache` | Интервалы между запросами к геокодеру и использование кэша при повторении адресов. |
| `test_geocoder_unavailable_and_manual_location` | Сбой геокодирования, ручная точка и последующее восстановление. |
| `test_meeting_geocoding_feed_and_waitlist` | Геокодирование, поиск по названию и радиусу, автоматическое принятие и продвижение из очереди. |
| `test_concurrent_applications_never_exceed_capacity` | Шесть одновременных заявок на два места: две приняты, четыре в очереди; счётчик равен вместимости. |

Тесты находятся в [test_scenarios.py](../backend/tests/e2e/test_scenarios.py).
Команда `./run.sh test` запускает тестовый Compose-проект.
После неё `python3 scripts/summarize_integration.py` собирает
`reports/summary.md` из `reports/junit-e2e.xml`.

Покрытие в `reports/coverage.xml` относится к отдельному прогону unit и
integration. Для сквозного прогона покрытие процессов API и worker не измеряется.
