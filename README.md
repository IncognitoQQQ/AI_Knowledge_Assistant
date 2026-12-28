# AI Knowledge Assistant

A local-first desktop app for indexing PDF/TXT documents, asking questions about them, and keeping searchable chat history.

[English](#english) · [Українська](#українська)

## English

### What it does

- Indexes PDF and TXT files into a local PostgreSQL + `pgvector` store.
- Retrieves relevant passages for a question and generates a cited answer with OpenAI.
- Stores conversations locally. Search in **History** is a case-insensitive text search over chat titles and messages; it does not call an AI model.
- Supports Ukrainian and English UI, optional local OCR for scanned PDFs, and optional Opik tracing.

### How a question is answered

```mermaid
flowchart LR
    F[PDF / TXT] --> I[Load, hash, chunk]
    I --> E[OpenAI embeddings]
    E --> V[(Local PostgreSQL + pgvector)]
    Q[Question] --> QE[Query embedding]
    QE --> R[Vector search and reranking]
    V --> R
    R --> G[OpenAI answer generation]
    G --> A[Answer with citations]
```

1. **Ingestion:** PDF text is extracted with PDFium. TXT files are read as UTF-8. If a PDF page has no usable text, the optional local Tesseract OCR can recognize it. The document is SHA-256 hashed, split into structure-aware chunks (about 800 estimated tokens), and embedded with OpenAI `text-embedding-3-small`.
2. **Storage:** PostgreSQL and `pgvector` run locally with the app. The database stores document names and paths, extracted chunks, page numbers, and vectors. The original PDF/TXT bytes are not copied into the database.
3. **Retrieval:** A question is embedded, up to 40 nearest vector candidates are retrieved, and the best passages are reranked. Up to five passages are sent to the answer model, with a preference for passages from different documents when several documents match.
4. **Generation:** OpenAI `gpt-4o-mini` answers in the question's language. It cites claims supported by retrieved passages and separates document evidence from cautious general explanation when the document is incomplete. Prior chat messages are saved for history but are not included as context in later model requests.
5. **Chat history:** New user and assistant messages are saved locally. A chat can be reopened and continued or deleted from the History page.

### Requirements

#### To run a packaged Windows app

- 64-bit Windows 10 or Windows 11.
- The complete `build\windows` output folder. Do not copy only the `.exe`; it needs the adjacent runtime folders and DLLs.
- An OpenAI API key entered under **Settings → Embedding Model** to index files and generate answers.
- Internet access for OpenAI embeddings and answer generation.
- An OpenAI API account with available quota; API usage may incur charges.
- Optional: Tesseract plus the requested `.traineddata` language files for scanned PDFs. OCR itself runs locally.
- Optional: an Opik account/API key for remote traces.

Python, `uv`, and the build toolchain are not needed on a computer that only runs the packaged app.

#### To develop or build on Windows

- 64-bit Windows 10/11.
- Python 3.14 or newer.
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) for the project environment and dependencies.
- Visual Studio 2022 or 2026 with the **Desktop development with C++** workload to build the Windows desktop runner. Flet downloads its matching Flutter SDK on the first build when it is not already available.

The app's API-key storage uses Windows Credential Manager. For full end-to-end development and file-drop support, run the Windows build. WSL is suitable for editing and Python-side development, but the app's credential store is Windows-only.

### Run from source

Open PowerShell in the repository root:

```powershell
uv sync
uv run python main.py
```

The app opens its desktop window and starts its local PostgreSQL cluster on first run. Add an OpenAI API key in Settings before indexing or asking questions.

### Build for Windows

From PowerShell at the repository root:

```powershell
uv sync
uv run flet build windows . --yes
Copy-Item .\docker-compose.yml .\build\windows\docker-compose.yml -Force
```

Or use the project script:

```powershell
.\build_windows.ps1
```

The complete portable build is written to `build\windows`. Launch `build\windows\ai-knowledge-assistant.exe` while keeping the rest of that folder beside it. Windows Explorer drag-and-drop is available in this native Windows build; WSLg does not support dropping files from Windows Explorer into a Linux window.

### Configuration and local data

| Item | Location / setup |
| --- | --- |
| OpenAI API key | **Settings → Embedding Model**; stored in Windows Credential Manager |
| Opik tracing | **Settings → Observer**; optional API key, server URL, workspace, and project |
| Language and OCR preferences | `%APPDATA%\AI Knowledge Assistant\settings.json` |
| PostgreSQL data and document index | `%LOCALAPPDATA%\AI Knowledge Assistant\postgres-data` |
| Chat history | `%LOCALAPPDATA%\AI Knowledge Assistant\chat-history.sqlite3` |
| Local metrics | `%LOCALAPPDATA%\AI Knowledge Assistant\metrics.sqlite3` |

The original attached files remain at their source paths. The local vector database stores extracted text chunks and metadata for search. Chat text is kept in the local chat-history database. Back up the relevant directories if you need to preserve app data across machines.

**Data sent to OpenAI:** extracted document text is sent for embeddings; each question and its retrieved passages are sent for answer generation. Chat history search and OCR run locally. Do not index material you are not allowed to send to the configured provider.

The app emits structured JSON operation logs to stderr and keeps the latest 50 metric events locally. Opik is optional and receives operation metadata, timings, counts, and retrieval similarity values; document text, file paths, questions, and generated answers are excluded from trace metadata.

`docker-compose.yml` is provided for a standalone pgvector development service. The desktop app's default configuration uses its bundled local PostgreSQL runtime and does not connect to that Compose service.

### Tests

Run the standard-library test suite from the repository root:

```powershell
uv run python -m unittest discover -s tests -v
```

### Project layout

```text
main.py                         Desktop entry point
src/ai_assistant/application/   Runtime lifecycle and screen routing
src/ai_assistant/components/    Reusable chat and settings controls
src/ai_assistant/services/      Ingestion, retrieval, answering, storage, tracing
src/ai_assistant/views/         Application screens
src/ai_assistant/locales/       English and Ukrainian strings
tests/                          Unit and local database integration tests
```

## Українська

### Можливості

- Індексує PDF і TXT у локальній PostgreSQL-базі з `pgvector`.
- Знаходить релевантні уривки та генерує відповідь із посиланнями на джерела через OpenAI.
- Зберігає чати локально. Пошук на сторінці **Історія** — це пошук тексту без ШІ за назвами чатів і повідомленнями.
- Має український та англійський інтерфейс, необов’язковий локальний OCR сканованих PDF і необов’язкове трасування через Opik.

### Як застосунок відповідає на запитання

1. **Індексація:** текст PDF витягує PDFium, TXT читається як UTF-8. Якщо на сторінці PDF немає придатного тексту, її може розпізнати локальний Tesseract OCR. Файл хешується SHA-256, текст ділиться на структуровані фрагменти (орієнтовно по 800 оцінених токенів), а OpenAI `text-embedding-3-small` створює вектори.
2. **Зберігання:** PostgreSQL і `pgvector` запускаються локально разом із застосунком. База зберігає назви й шляхи документів, витягнуті фрагменти тексту, сторінки та вектори. Байти вихідного PDF/TXT не копіюються в базу.
3. **Пошук:** для запитання створюється embedding, знаходяться до 40 найближчих векторних кандидатів, після чого уривки ранжуються. Моделі передаються до п’яти найкращих уривків; якщо збігаються кілька документів, пошук намагається брати матеріал з різних документів.
4. **Генерація:** OpenAI `gpt-4o-mini` відповідає мовою запитання. Він цитує твердження, підтверджені уривками, та відокремлює докази з документа від обережного загального пояснення, якщо матеріалу недостатньо. Попередні повідомлення зберігаються в історії, але не додаються до контексту наступних запитів моделі.
5. **Історія чатів:** повідомлення користувача й асистента зберігаються локально. Чат можна відкрити й продовжити або видалити зі сторінки історії.

### Що потрібно

#### Для запуску готової Windows-збірки

- 64-бітна Windows 10 або Windows 11.
- Уся тека `build\windows`. Не переносіть лише `.exe`: поруч потрібні теки runtime та DLL.
- OpenAI API key, введений у **Налаштування → Embedding Model**, для індексації та відповідей.
- Доступ до інтернету для OpenAI embeddings і генерації відповідей.
- Обліковий запис OpenAI з доступною квотою; за API-запити можуть нараховуватися кошти.
- Необов’язково: Tesseract і потрібні `.traineddata` мовні файли для сканованих PDF. OCR працює локально.
- Необов’язково: обліковий запис і API key Opik для віддалених trace.

На комп’ютері, де запускають готову збірку, Python, `uv` і засоби збірки не потрібні.

#### Для розробки або збірки на Windows

- 64-бітна Windows 10/11.
- Python 3.14 або новіший.
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) для керування середовищем і залежностями.
- Visual Studio 2022 або 2026 із компонентом **Desktop development with C++** для збірки Windows-застосунку. Якщо потрібного Flutter SDK немає, Flet завантажить відповідну версію під час першої збірки.

Застосунок зберігає API keys у Windows Credential Manager. Для повної розробки, запуску й підтримки перетягування файлів використовуйте Windows-збірку. У WSL можна редагувати код і запускати Python-частину, але сховище облікових даних застосунку доступне лише у Windows.

### Запуск із вихідного коду

Відкрийте PowerShell у корені репозиторію:

```powershell
uv sync
uv run python main.py
```

Застосунок відкриє вікно й під час першого запуску підніме локальний PostgreSQL. Перед індексацією документів або запитаннями додайте OpenAI API key у налаштуваннях.

### Збірка для Windows

У PowerShell, у корені репозиторію:

```powershell
uv sync
uv run flet build windows . --yes
Copy-Item .\docker-compose.yml .\build\windows\docker-compose.yml -Force
```

Або запустіть сценарій проєкту:

```powershell
.\build_windows.ps1
```

Повна переносна збірка буде в `build\windows`. Запускайте `build\windows\ai-knowledge-assistant.exe`, залишивши поруч решту файлів із цієї теки. Перетягування файлів з Windows Explorer підтримується нативною Windows-збіркою; WSLg не підтримує перетягування файлів з Windows Explorer у вікно Linux.

### Налаштування й локальні дані

| Дані | Де налаштувати або знайти |
| --- | --- |
| OpenAI API key | **Налаштування → Embedding Model**; зберігається у Windows Credential Manager |
| Opik tracing | **Налаштування → Observer**; необов’язкові API key, URL сервера, workspace і project |
| Мова й налаштування OCR | `%APPDATA%\AI Knowledge Assistant\settings.json` |
| Дані PostgreSQL та індекс документів | `%LOCALAPPDATA%\AI Knowledge Assistant\postgres-data` |
| Історія чатів | `%LOCALAPPDATA%\AI Knowledge Assistant\chat-history.sqlite3` |
| Локальні метрики | `%LOCALAPPDATA%\AI Knowledge Assistant\metrics.sqlite3` |

Оригінальні файли залишаються за початковими шляхами. Локальна векторна база зберігає витягнуті фрагменти тексту й метадані для пошуку. Текст чатів зберігається в локальній базі історії. Щоб перенести дані на інший комп’ютер, зробіть резервну копію відповідних тек.

**Дані, що надсилаються OpenAI:** витягнутий текст документів надсилається для створення embeddings; кожне запитання й знайдені для нього уривки надсилаються для генерації відповіді. Пошук в історії чатів і OCR працюють локально. Не індексуйте матеріали, які не маєте права надсилати налаштованому провайдеру.

Застосунок пише структуровані JSON-логи операцій у stderr і локально зберігає останні 50 подій метрик. Opik необов’язковий: він отримує назви операцій, тривалість, лічильники та схожість retrieval; текст документів, шляхи, запитання та відповіді не додаються в trace metadata.

`docker-compose.yml` містить окремий pgvector-сервіс для розробки. Стандартна desktop-збірка використовує вбудований локальний PostgreSQL і не підключається до цього Compose-сервісу.

### Тести

Запуск стандартного набору тестів із кореня репозиторію:

```powershell
uv run python -m unittest discover -s tests -v
```

### Структура проєкту

```text
main.py                         Точка входу desktop-застосунку
src/ai_assistant/application/   Життєвий цикл runtime і маршрутизація екранів
src/ai_assistant/components/    Повторно використовувані компоненти чату й налаштувань
src/ai_assistant/services/      Індексація, retrieval, відповіді, зберігання, tracing
src/ai_assistant/views/         Екрани застосунку
src/ai_assistant/locales/       Англійські й українські тексти
tests/                          Модульні й інтеграційні тести локальної БД
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
