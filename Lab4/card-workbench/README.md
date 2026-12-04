# card-workbench — робоче місце геймдизайнера InsideTheScreen

Лабораторна робота № 4 з дисципліни «Штучний інтелект у програмній інженерії».
Вебінтерфейс на Streamlit поверх бази знань kb-vault (ЛР 2) і команди
проєктування карти (ЛР 3).

```bash
uv sync                                          # залежності
cp .env.example .env                             # далі заповнити .env
uv run streamlit run streamlit_app.py            # http://localhost:8501
PYTHONPATH=. uv run streamlit run tests/demo_app.py   # демо без ключа API
uv run pytest -q                                 # тести без звернень до API
uv run python -m eval.sus eval/sus_responses.csv # оцінка SUS
uv run python -m kb.indexer                      # переіндексація після збереження в Inbox
```

Шари: `streamlit_app.py` (інтерфейс) → `workbench/service.py` (сценарії) →
`app/` (граф агентів, асистент), `kb/` (Chroma, сховище), `workbench/storage.py`
(журнал SQLite), `workbench/exporters.py` (CardData .json, нотатка в Inbox).
