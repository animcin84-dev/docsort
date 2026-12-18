# ДокСорт

Локальная система учёта и классификации PDF-документов. Принимает обычные PDF и сканы, распознаёт текст (OCR: русский, английский, казахский) и автоматически проставляет один из трёх типов документа:

- **Договор**
- **Счет на оплату**
- **Отчет**

Веб-интерфейс работает без экрана входа и пароля. Сервис классификации не публикует собственный веб-интерфейс наружу и управляется настройками из `.env`.

Публичный репозиторий: https://github.com/animcin84-dev/docsort

## Состав

| Сервис | Назначение | Доступ |
|---|---|---|
| `app` | ДокСорт — движок документов, OCR, веб-интерфейс и REST API | http://localhost:8000 (только `127.0.0.1`) |
| `classifier` | Фоновая классификация PDF по трём типам через Ollama | порт 3000 только внутри Docker-сети, без входа/UI |
| `db` | PostgreSQL 18 | только внутри Docker-сети |
| `broker` | Valkey 9 | только внутри Docker-сети |
| Ollama | LLM на хосте (не в Docker), модель `qwen2.5:3b` | http://localhost:11434 (127.0.0.1) |

## Запуск

Требования: Docker Desktop, установленный и запущенный [Ollama](https://ollama.com/download) на Windows, PowerShell 5.1+.

Первичная настройка или полное воспроизведение с нуля:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
```

Скрипт создаёт `.env` (если его нет), поднимает `db`, `broker`, `app`, получает API-токен, создаёт ровно три типа документов, проверяет Ollama и запускает `classifier`.

Обычный запуск и остановка:

```powershell
docker compose up -d        # запустить или пересоздать контейнеры
docker compose ps           # статусы и health
docker compose logs -f classifier
docker compose down         # остановить; данные в volume сохраняются
```

После перезагрузки компьютера убедитесь, что запущены Docker Desktop и Ollama, затем выполните `docker compose up -d`. Первый холодный запрос классификации на этой машине занимает до ~2–3 минут (модель загружается в память), следующие документы обрабатываются за 2–5 секунд. Таймаут — 300 секунд.

## Вход и доступ

- Откройте http://localhost:8000 — браузер автоматически получает сессию администратора. Экран входа отключён, логин и пароль не запрашиваются; кнопка выхода и ссылки на старую документацию скрыты.
- Служебные учётные данные нужны только для REST API, скриптов и администрирования и лежат в `.env`:

```powershell
Select-String -Path .env -Pattern 'PASSWORD|_USER|API_TOKEN'
```

- `classifier` не имеет опубликованного порта и входа: его параметры задаются в `docker-compose.yml` и `.env`.

## Обучающий тур

При первом открытии пустого дашборда «ДокСорт» сам предлагает короткий тур (11 шагов по интерфейсу). Тур можно повторять в любой момент:

- плавающая кнопка **«Тур»** в правом нижнем углу экрана (скрывается, пока тур уже идёт);
- или **Настройки → «Начать тур»** в шапке страницы.

Флаг `tour_complete` влияет только на автопредложение при пустом дашборде; кнопки запускают тур заново без ограничений. Реализация: `branding/apply_branding.py` публикует Angular-сервис тура как `window.__docsortTour` и добавляет кнопку в `index.html` (шаблон Django), поэтому после пересборки образа она появляется на всех страницах.

## Загрузка PDF

Любым из трёх способов:

1. **Веб-интерфейс** http://localhost:8000 → кнопка *Upload*.
2. **Папка `./consume`** — положите PDF в `consume\`; движок подхватит файл автоматически.
3. **REST API**:

```powershell
$token = (Select-String -Path .env -Pattern '^PAPERLESS_API_TOKEN=(.+)$').Matches.Groups[1].Value
curl.exe -X POST "http://localhost:8000/api/documents/post_document/" `
  -H "Authorization: Token $token" `
  -F "document=@C:\path\to\file.pdf;type=application/pdf"
```

После OCR документ обрабатывается классификатором в течение ~1 минуты. Тип документа виден в карточке документа и через API:

```powershell
curl.exe -s "http://localhost:8000/api/documents/?page_size=10" -H "Authorization: Token $token"
```

## Классификация и настройки

- **Промпт** хранится в `.env` в переменной `SYSTEM_PROMPT` и переопределяет настройки классификатора. Он требует вернуть строго один из типов: `Договор`, `Счет на оплату`, `Отчет`, по содержанию текста.
- **Типы документов** созданы заранее через API: `Договор`, `Счет на оплату`, `Отчет`. Автосоздание новых типов отключено (`RESTRICT_TO_EXISTING_DOCUMENT_TYPES=yes`).
- **Изменения после классификации**: записывается только `document_type`. Теги, корреспонденты, заголовок и дата не изменяются (`ACTIVATE_TAGGING=no`, `ACTIVATE_CORRESPONDENTS=no`, `ACTIVATE_TITLE=no`, `ACTIVATE_DOCUMENT_DATE=no`, и т. д.).
- **Проверка новых документов**: `SCAN_INTERVAL='*/1 * * * *'`.
- После правки `SYSTEM_PROMPT` или других переменных:

```powershell
docker compose up -d --force-recreate classifier
```

- **OCR**: `PAPERLESS_OCR_LANGUAGE=rus+eng+kaz`, `PAPERLESS_OCR_LANGUAGES='rus kaz'`. Языковые пакеты `rus` и `kaz` доустанавливаются при первом старте контейнера `app`.
- **LLM**: по умолчанию `AI_PROVIDER=ollama`, `OLLAMA_API_URL=http://host.docker.internal:11434`, `OLLAMA_MODEL=qwen2.5:3b`. Для облачного OpenAI-совместимого API замените провайдера и ключи в `.env`/`docker-compose.yml`; ключи в репозиторий не попадают.

## Проверка

```powershell
# Проверка брендирования, авто-входа, кнопки повтора тура, отсутствия старого имени в UI и закрытого порта classifier
powershell -ExecutionPolicy Bypass -File scripts\verify-branding.ps1

# End-to-end: генерирует 4 русских PDF (3 текстовых + скан без текстового слоя),
# загружает через API, ждёт OCR и классификацию, сверяет document_type
powershell -ExecutionPolicy Bypass -File scripts\smoke-test.ps1
```

Результаты последнего прогона: `verify-branding.ps1` — 19/19 проверок (включая кнопку повтора тура), `smoke-test.ps1` — 4/4 документа (`contract.pdf` → `Договор`, `invoice.pdf` → `Счет на оплату`, `report.pdf` → `Отчет`, скан `scan_invoice.pdf` → `Счет на оплату`). Отчёты: `.logs\smoke-test.json`, `.logs\verify-branding.json`.

## Брендирование и лицензии

- Внешний вид, название «ДокСорт», логотип, иконки, manifest и тексты интерфейса заменены на уровне производного Docker-образа: `branding/Dockerfile` + `branding/apply_branding.py`. Исходники движка не пересобираются.
- `classifier` использует производный образ `docsort/classifier:4.11.0` без публикации веб-интерфейса.
- Исходные репозитории для сборки не требуются.
- Авторские права и обязательные лицензионные уведомления сохранены в `licenses/` (AGPL-3.0 для движка документов, MIT для классификатора); текст лицензий не удалён. Внутренние идентификаторы пакетов и API (`paperless`, `PaperlessTask` и т. п.) не переименовывались, чтобы не ломать совместимость API и миграций; они не отображаются как бренд в интерфейсе.

## Структура

```
docker-compose.yml         сервисы docsort (db, broker, app, classifier)
.env                       секреты и настройки (не коммитится)
.env.example               шаблон всех переменных
branding/                  Dockerfile и патч брендирования, ассеты логотипа
licenses/                  сохранённые лицензии и сведения об upstream
scripts/bootstrap.ps1      воспроизводимый запуск и первичная настройка
scripts/smoke-test.ps1     end-to-end проверка классификации
scripts/verify-branding.ps1 проверка брендирования, авто-входа и закрытых портов
scripts/generate_test_pdfs.py генератор тестовых PDF
consume/                   папка автоимпорта PDF
export/                    папка экспорта
test-data/                 тестовые PDF (генерируются)
```
