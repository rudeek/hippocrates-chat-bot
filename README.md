# Hippocrates AI Assistant — RAG чат-бот для сети аптек Hippocrates

Учебный full-stack проект интеллектуального виртуального консультанта для национальной сети аптек **Hippocrates** (Республика Молдова), построенный на архитектуре **RAG (Retrieval-Augmented Generation)**.

Ассистент отвечает на вопросы клиентов на русском и румынском языках строго на основе локальной базы знаний (`.md`-документов), используя векторный поиск в **PostgreSQL (`pgvector`)** и локальные языковые модели в **Ollama**.

---

## Основные возможности

- **Точные ответы по базе знаний (RAG):** консультации по разделам каталога, условиям онлайн-бронирования и оплаты, программе лояльности **UDS**, электронным рецептам **eRețeta**, 3D-диагностике кожи, адресам аптек и вакансиям.
- **Мультиязычный векторный поиск:** индексация заголовков и контента в 768-мерные векторы с помощью мультиязычной модели `nomic-embed-text-v2-moe` (с автоматическим разбиением и усреднением длинных фрагментов).
- **Учёт контекста диалога:** поддержка истории сообщений в рамках текущей сессии чата.
- **Медицинская безопасность:** системный промпт исключает постановку диагнозов и назначение рецептурных препаратов, перенаправляя пользователя к врачу или в колл-центр при сложных вопросах.
- **Готовый веб-интерфейс:** адаптивный лендинг сети аптек со встроенным плавающим чат-виджетом, быстрыми подсказками и настройкой URL бэкенда.
- **Автоматизированное тестирование:** покрытие REST API интеграционными тестами (`pytest`) и сквозным браузерным E2E-тестом интерфейса на **Selenium**.

---

## Технологический стек

- **Язык программирования:** Python 3.10+
- **Backend API:** FastAPI, Uvicorn, Pydantic
- **База данных:** PostgreSQL 16 + расширение `pgvector` (контейнер в Podman / Docker)
- **LLM и эмбеддинги (локально через Ollama):**
  - Эмбеддинги: `nomic-embed-text-v2-moe` (размерность `768`)
  - Генерация ответов: `qwen3:4b` (или `qwen3:1.7b`)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (единый файл `index.html`)
- **Тестирование:** `pytest`, `requests`, `selenium` (Chrome WebDriver)

---

## Структура проекта

```text
hippocrates-chat-bot/
├── files/                         # База знаний о сети аптек в формате Markdown
│   ├── aboutus.md                 # История, миссия и экосистема Hippocrates
│   ├── branches_and_contacts.md   # Колл-центр, офис и адреса филиалов по городам
│   ├── career.md                  # Вакансии, условия работы и Академия Hippocrates
│   ├── catalog.md                 # Основные категории товаров и медикаментов
│   ├── delivery_and_payment.md    # Правила онлайн-резерва, скидки и способы оплаты
│   ├── loyalty_uds.md             # Уровни кешбэка и бонусная программа UDS
│   ├── returns_and_faq.md         # Политика возврата и частые вопросы (FAQ)
│   └── services.md                # Компенсируемые лекарства (eRețeta) и 3D-диагностика
├── localdb.py                     # Парсинг .md файлов из папки files/ и запись в PostgreSQL
├── embedding.py                   # Генерация 768-мерных векторов через Ollama
├── hippocrates_assistant_api.py   # FastAPI-сервер (CRUD, векторный поиск и RAG-чат)
├── index.html                     # Демо-лендинг аптеки со встроенным виджетом чат-бота
├── hippocrates_test.py            # Интеграционные автотесты REST API и RAG-ответов
├── selenium_test.py               # Браузерный E2E-тест виджета чата на Selenium
└── README.md                      # Документация проекта
```

---

## Предварительные требования

Перед запуском убедитесь, что на компьютере установлены:
1. **Python 3.10+**
2. **Podman** (или **Docker**) — с запущенной виртуальной машиной (`podman machine start` для macOS)
3. **Ollama** (`https://ollama.com/`)
4. **Google Chrome** (необходим только для запуска браузерного E2E-теста Selenium)

---

## Установка и пошаговый запуск

### 1. Настройка виртуального окружения Python

```bash
python3 -m venv venv
source venv/bin/activate
pip install fastapi uvicorn psycopg2-binary ollama numpy requests pytest selenium
```

### 2. Загрузка локальных моделей в Ollama

Убедитесь, что приложение Ollama запущено, и скачайте модели для эмбеддингов и чата:

```bash
ollama pull nomic-embed-text-v2-moe
ollama pull qwen3:4b
```
*(Если в `hippocrates_assistant_api.py` указана модель `qwen3:1.7b`, выполните `ollama pull qwen3:1.7b`).*

### 3. Запуск PostgreSQL с `pgvector` (Podman / Docker)

Создайте контейнер с именованным томом `hippocrates_pgdata` на порту `5433`:

```bash
docker run \
  -e POSTGRES_USER=root \
  -e POSTGRES_PASSWORD=abc \
  -e POSTGRES_DB=hippocrates_data_db \
  -v hippocrates_pgdata:/var/lib/postgresql/data \
  --name hippocrates_postgres \
  -p 5433:5432 \
  -d pgvector/pgvector:pg16
```

Активируйте расширение `vector` и создайте таблицу `hippocrates_data`:

```bash
docker exec -it hippocrates_postgres psql -U root -d hippocrates_data_db -c "
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS hippocrates_data (
  id              SERIAL PRIMARY KEY,
  page            TEXT,
  title           TEXT,
  context         TEXT,
  page_vector     vector(768),
  title_vector    vector(768),
  context_vector  vector(768)
);"
```

### 4. Наполнение базы знаний и расчёт эмбеддингов

Загрузите разделы всех `.md`-файлов из папки `files/` в таблицу и рассчитайте для них векторы:

```bash
python localdb.py
python embedding.py
```

> **Обновление базы знаний:** при добавлении или редактировании файлов в папке `files/` просто повторно выполните `python localdb.py` и `python embedding.py`.

### 5. Запуск Backend-сервера (FastAPI)

```bash
uvicorn hippocrates_assistant_api:app --reload --port 8000
```

После старта интерактивная документация Swagger UI будет доступна по адресу:
`http://127.0.0.1:8000/docs`

### 6. Запуск веб-сайта с чат-виджетом

Откройте файл `index.html` в браузере или запустите лёгкий HTTP-сервер во втором окне терминала:

```bash
python3 -m http.server 3000
```

Перейдите по адресу `http://localhost:3000` и нажмите кнопку **«Помощник Hippocrates»** в правом нижнем углу страницы.

---

## Основные эндпоинты API

| Метод | Маршрут | Описание |
| :--- | :--- | :--- |
| `GET` | `/hippocrates_data/` | Получить все записи и векторы из базы знаний |
| `GET` | `/hippocrates_data/{page_id}` | Получить конкретную запись по `id` |
| `POST` | `/hippocrates_data/` | Добавить новый раздел с автоматическим расчётом векторов |
| `PUT` | `/hippocrates_data/{page_id}` | Обновить существующий раздел и пересчитать векторы |
| `DELETE` | `/hippocrates_data/{page_id}` | Удалить запись по `id` |
| `GET` | `/hippocrates_data/search?query=...` | Найти наиболее близкие фрагменты контекста по запросу |
| `GET` | `/hippocrates_data/answer?question=...` | Получить одиночный RAG-ответ от ассистента |
| `POST` | `/hippocrates_data/answer` | Получить RAG-ответ с учётом истории диалога (`List[str]`) |

---

## Запуск автотестов

Убедитесь, что база данных, Ollama и сервер `uvicorn` (`127.0.0.1:8000`) запущены, после чего выполните команды в отдельном окне терминала:

### 1. Интеграционные тесты API и поиска (`pytest`)
Проверяют CRUD-операции, коды валидации (`400`, `404`), векторный поиск и генерацию ответа по базе знаний:

```bash
pytest hippocrates_test.py -v
```

### 2. Сквозной браузерный E2E-тест (`Selenium`)
Автоматически поднимает локальный веб-сервер, открывает `index.html` в Google Chrome, разворачивает виджет чата, отправляет вопрос и проверяет корректность полученного ответа:

```bash
pytest selenium_test.py -v
```
*(Для запуска в фоновом режиме без открытия окна браузера используйте `HEADLESS=1 pytest selenium_test.py -v`).*

---

## Дисклеймер

Данный проект создан исключительно в образовательных и демонстрационных целях. Информация, предоставляемая чат-ботом, носит справочный характер и не заменяет очную консультацию квалифицированного врача или фармацевта.