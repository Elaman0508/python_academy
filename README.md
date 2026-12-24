# Python Академия

Современное SPA на React + TypeScript с analytics-дашбордом на Recharts. Django
используется только как JSON API и раздаёт собранный фронтенд. Django-шаблонов
в интерфейсе нет.

## Запуск

```bash
cd ~/Desktop/python-academy
source .venv/bin/activate
python manage.py migrate
python manage.py seed_stages
python manage.py import_stage_questions --stage 1 --reset
python manage.py import_stage_questions --stage 2 --reset
npm install --prefix frontend
npm run build --prefix frontend
python manage.py runserver
```

Откройте http://127.0.0.1:8000/ — готовый SPA-интерфейс.

Для разработки фронтенда:

```bash
npm run dev --prefix frontend
```

Vite поднимается на http://localhost:5173/ и проксирует `/api` на Django.
Проверка: `npm run build --prefix frontend`, `python manage.py check`,
`python manage.py test`.

Администратор: `demo-admin` / `Academy-Admin-2026!`. После входа доступен
дашборд `/admin` и раздел «Аналитика» в боковом меню.

## Деплой на Vercel + Neon (бесплатно)

Vercel запускает Django как serverless-функцию с файловой системой только для
чтения, поэтому SQLite там не работает. База — бесплатный Postgres на Neon.
Фронтенд берётся из закоммиченного `frontend/dist`: перед пушем пересобирайте
его (`npm run build --prefix frontend`), если меняли `frontend/src`.

1. **Neon** (https://neon.tech): создайте проект и скопируйте строку
   подключения (Connection string, вида `postgresql://...?sslmode=require`).

2. **Заполните базу один раз с локальной машины.** Добавьте строку в `.env`
   как `DATABASE_URL=...` и выполните (подшелл не оставит переменные в
   терминале):

   ```bash
   source .venv/bin/activate
   pip install -r requirements.txt
   (set -a; source .env; set +a
    python manage.py migrate
    python manage.py seed_stages --reset
    for n in $(seq 1 13); do python manage.py import_stage_questions --stage "$n" --reset; done
    python manage.py createsuperuser)
   ```

   Затем уберите `DATABASE_URL` из `.env`, если локально нужен SQLite.

   После правки файлов `stages/questions/stage_XX.json` на уже работающем сайте
   используйте не `--reset`, а синхронизацию: убранные вопросы выключаются,
   а не удаляются, поэтому история ответов и XP учеников сохраняются.

   ```bash
   (set -a; source .env; set +a; export DATABASE_URL="$DATABASE_URL_UNPOOLED"
    python manage.py sync_question_bank --dry-run   # посмотреть изменения
    python manage.py sync_question_bank)
   ```

3. **Vercel** (https://vercel.com): Add New → Project → импортируйте
   репозиторий. В Environment Variables задайте:

   ```env
   DATABASE_URL=<строка из Neon>
   DJANGO_SECRET_KEY=<сгенерированный ключ>
   ```

   Адреса `*.vercel.app` добавляются в `ALLOWED_HOSTS` автоматически, `DEBUG`
   на Vercel по умолчанию выключен. Для своего домена задайте
   `DJANGO_ALLOWED_HOSTS` и `DJANGO_CSRF_TRUSTED_ORIGINS`.

4. Deploy. Проверьте `/`, `/login`, `/api/bootstrap/`.

Маршруты описаны в `vercel.json`: `/api/*` — Django, `/assets/*` — статика,
всё остальное — `index.html` SPA. Новые миграции применяйте так же, как в шаге 2.

## Деплой на PythonAnywhere Free

Free-аккаунт подходит для демо: адрес будет `https://<username>.pythonanywhere.com`,
свой домен недоступен, web app нужно продлевать раз в месяц, диск — 512 MB.
Данные хранятся в `db.sqlite3` на диске аккаунта; делайте копию базы вручную.

1. Локально соберите фронтенд и подготовьте архив без `.venv`, `node_modules`,
   `db.sqlite3` и `.env`:

   ```bash
   npm ci --prefix frontend
   npm run build --prefix frontend
   ```

2. На PythonAnywhere: **Web → Add a new web app → Manual Configuration → Python 3.10**.

3. В Bash console:

   ```bash
   mkvirtualenv --python=/usr/bin/python3.10 academy-env
   pip install -r requirements.txt
   ```

4. Загрузите код в `/home/<username>/python-academy` и создайте `.env` по
   `.env.example`. Секрет можно сгенерировать командой:

   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   Пример `.env`:

   ```env
   DJANGO_DEBUG=False
   DJANGO_SECRET_KEY=your-generated-secret
   DJANGO_ALLOWED_HOSTS=<username>.pythonanywhere.com
   DJANGO_CSRF_TRUSTED_ORIGINS=https://<username>.pythonanywhere.com
   ```

5. В разделе **Web → Code → WSGI configuration file** укажите:

   ```python
   import os
   import sys
   from pathlib import Path

   from dotenv import load_dotenv

   project_dir = Path("/home/<username>/python-academy")
   if str(project_dir) not in sys.path:
       sys.path.insert(0, str(project_dir))
   load_dotenv(project_dir / ".env")
   os.environ["DJANGO_SETTINGS_MODULE"] = "academy.settings"

   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```

6. В разделе **Web → Virtualenv** укажите `academy-env`. Дополнительно можно
   добавить static mapping `/assets/` → `/home/<username>/python-academy/frontend/dist/assets`.

7. В Bash console:

   ```bash
   cd ~/python-academy
   set -a; source .env; set +a
   python manage.py migrate
   python manage.py seed_stages --reset
   for n in $(seq 1 13); do python manage.py import_stage_questions --stage "$n" --reset; done
   python manage.py createsuperuser
   python manage.py check --deploy
   python manage.py test --noinput
   ```

   Если демо-администратор уже есть, замените пароль: `python manage.py changepassword demo-admin`.

8. Нажмите **Reload** и проверьте `/`, `/login`, `/admin`, `/api/bootstrap/`,
   `/api/admin/analytics/`.

Обслуживание: раз в месяц нажимайте **Run website for another month** в Web tab.
Перед каждым деплоем и раз в неделю сохраняйте базу:

```bash
mkdir -p ~/backups
cp ~/python-academy/db.sqlite3 ~/backups/db-$(date +%F).sqlite3
```

## Маршруты SPA

```
/                          карта 13 этапов
/login                     вход
/register                  регистрация
/stage/<slug>/             урок и задания этапа
/stage/<slug>/test/        тест на 20 вопросов
/stage/<slug>/result/      результат с разбором
/progress                  мой прогресс и динамика
/admin                     аналитика, студенты, экспорт
/admin/student/<id>/       профиль студента
/support                   поддержка: ошибки, вопросы, идеи
/leaderboard               рейтинг учеников (значки, кнопка «Вызвать»)
/students/<id>             публичный профиль: ранг, достижения, этапы, дуэли
/duels                     дуэли: ваш ход, ожидание, история
/duels/<id>                игра дуэли и разбор ответов
/videos                    видеоуроки с YouTube (учитель добавляет по ссылке)
/practice                  практические задания по этапам и их статус
/practice/<id>             условие, отправка решения, оценка и комментарий учителя
/certificate               сертификат после всех 13 этапов (печать → PDF)
/admin/practice            учитель: проверка работ, оценка 3–5 или возврат
/exam                      экзаменационные билеты
/account                   мой профиль: фото, имя, о себе, смена пароля
/admin/feedback            обращения учеников
```

Этап открывается после сдачи предыдущего на 80% (16 из 20). Прогресс хранится
в сессии и в базе (`StudentProgress`, `StageResult`), поэтому не теряется при
очистке браузера.

Все 13 этапов заполнены уроками, заданиями и банками по 100 вопросов — всего
1300 вопросов с RU/KY-текстами и объяснениями.

## Геймификация

- XP начисляются за правильные ответы, сдачу этапа и первое прохождение.
- Каждые 500 XP дают новый уровень и звание.
- Серия дней подряд хранится по датам попыток.
- Значки выдаются за первый тест, сдачу этапа, серии 3/7 дней, половину пути
  и завершение всех 13 этапов.

## Время и слабые темы

- Время попытки считается на сервере от старта теста до отправки ответов.
- Длительность видна в результате, истории попыток, отчете студента и CSV.
- Слабые темы считаются из сохраненных деталей ответов и показываются в
  прогрессе и админке.
- Кнопка «Повторить» запускает тренировку по ошибкам выбранной темы: без XP,
  без разблокировки этапа и без влияния на основную статистику.

## Админская аналитика

Дашборд показывает:

- KPI: студенты, активные, средний прогресс, проходимость, средний балл,
  среднее время попытки;
- активность по дням;
- распределение баллов;
- воронку прохождения этапов;
- сложность вопросов и слабые темы по доле верных ответов;
- топ студентов и последние попытки;
- список студентов с поиском и фильтрами;
- профиль студента с историей всех попыток;
- экспорт сводки в CSV.

## JSON API

```
GET  /api/bootstrap/              пользователь, язык, метаданные
POST /api/auth/login/             вход
POST /api/auth/register/          регистрация ученика (сразу выполняет вход)
POST /api/auth/logout/            выход
POST /api/lang/                   RU/KY
GET  /api/stages/                 карта этапов и прогресс
GET  /api/stages/<slug>/          урок этапа
POST /api/stages/<slug>/start/    старт теста
POST /api/stages/<slug>/retry/    тренировка по слабой теме
GET  /api/stages/<slug>/attempt/  текущая попытка
POST /api/stages/<slug>/submit/   проверка ответов
GET  /api/progress/               прогресс ученика
GET  /api/admin/analytics/        аналитика и список студентов
GET  /api/admin/students/<id>/    профиль студента
GET  /api/admin/students/export/  CSV
GET  /api/leaderboard/            рейтинг по XP (?period=week — за 7 дней)
GET  /api/students/<id>/         публичный профиль ученика
GET  /api/daily/                 вопрос дня (POST — ответить, один раз в день)
GET  /api/duels/                 мои дуэли (POST {opponent} — вызвать)
GET  /api/duels/<id>/            дуэль и разбор после игры
POST /api/duels/<id>/start/      начать (таймер идёт с первого открытия)
POST /api/duels/<id>/submit/     отправить ответы
POST /api/duels/<id>/decline/    отклонить вызов
GET  /api/practice/               задания по этапам и мои отправки
GET  /api/practice/<id>/          задание (POST {code, note} — отправить решение)
GET  /api/admin/practice/?status= учитель: очередь работ (submitted/returned/accepted)
POST /api/admin/practice/<id>/    учитель: {status: accepted, grade 3–5 | returned, teacher_comment}
GET  /api/announcements/          объявления (POST {text} — учитель)
POST /api/announcements/<id>/hide/ учитель: убрать объявление
GET  /api/videos/                 видеоуроки, нужен вход (POST {title, url} — учитель)
POST /api/videos/<id>/hide/       учитель: убрать видео
GET  /api/certificate/            данные сертификата или сколько этапов осталось
GET  /api/exam-tickets/           15 экзаменационных билетов
POST /api/auth/password/          смена своего пароля
POST /api/profile/                имя, фамилия, «о себе»
POST /api/profile/avatar/         загрузить фото (DELETE — удалить)
GET  /api/avatars/<key>/          фото профиля
POST /api/admin/students/<id>/reset-password/  временный пароль ученику (staff)
GET  /api/feedback/               мои обращения в поддержку
POST /api/feedback/               новое обращение (до 5 в час)
GET  /api/admin/feedback/         все обращения (staff)
POST /api/admin/feedback/<id>/    ответ и статус обращения (staff)
```

Все POST-запросы используют CSRF-токен из cookie `csrftoken`.

## Практика и проверка работ

У каждого этапа 5 заданий и 2 мини-проекта (`stages/data/stages.json`, порядок 6–7).
Ученик отправляет код, учитель в «Проверке работ» принимает с оценкой 3/4/5
(+20/40/60 XP) или возвращает с комментарием. Принятое решение больше не меняется.
Новые задания добавляются без потери отправок: `manage.py seed_stages` **без** `--reset`.

### Автопроверка

Код ученика запускается прямо в браузере через Pyodide (Python в WebAssembly):
на сервер он не попадает. Примеры «ввод → ожидаемый вывод» для каждого задания
лежат в `stages/data/checks.json` (ключ «этап.задание»), формат описан в
`frontend/src/autocheck/harness.py`. Ученик нажимает «Проверить код»; перед
отправкой проверка запускается сама, а при ошибках решение всё равно можно
отправить. У учителя в «Проверке работ» проверка повторяется в его браузере.
Сравнение не учитывает пробелы, пустые строки и знаки препинания. Программа,
которая работает дольше 6 секунд, останавливается. Тест
`AutoCheckTests` проверяет, что эталонные решения проходят свои примеры.
После изменения `checks.json` запустите `manage.py seed_stages` без `--reset`.

### Подсказки

У каждого задания есть подсказка (`hint_ru` / `hint_ky` в `stages/data/stages.json`).
Ученик может открыть её сам, но тогда оценка за задание — не выше 4: сервер не даст поставить 5,
а учитель видит отметку «Ученик открыл подсказку».

### Итоговый проект и галерея

Открывается вместе с последним этапом (`/project`). Ученик пишет свою программу, учитель
проверяет её во вкладке «Итоговые проекты» на странице «Проверка работ». Принятые проекты
попадают в галерею (`/gallery`): их можно запустить прямо в браузере и лайкнуть.
За проект: 3 → 100 XP, 4 → 150 XP, 5 → 200 XP.

### Серия дней

Серия считается по любым занятиям: тест, тренировка, вопрос дня, дуэль, отправка задания или проекта.
В профиле и на странице прогресса видно серию, лучшую серию и последние 7 дней.

## Telegram: вход и уведомления

1. В Telegram откройте @BotFather → `/newbot` → придумайте имя и логин бота (например `python_academy_kg_bot`).
2. Там же: `/setdomain` → выберите бота → `python-academy-six.vercel.app`.
3. В Vercel → Settings → Environment Variables добавьте `TELEGRAM_BOT_TOKEN` (токен от BotFather)
   и `TELEGRAM_BOT_USERNAME` (логин бота без @), затем Redeploy.

После этого на страницах входа и регистрации появится кнопка «Войти через Telegram», а в профиле — «Привязать».
Бот пишет ученику, когда учитель принял или вернул работу и ответил на обращение, а учителю (если он привязал Telegram) —
когда пришла новая работа или обращение. Если Telegram недоступен, проверка работ всё равно сохраняется.

## Кыргызский интерфейс

Кнопка KY переводит материалы курса (с сервера) и интерфейс. Строки интерфейса —
словарь `frontend/src/i18n.ky.ts` (русская строка → кыргызская, `{0}` — любое
значение, `{#0}` — только число). Новую русскую строку в интерфейсе нужно добавить туда.

## Структура проекта

```
frontend/
  src/pages/          карта, урок, тест, результат, прогресс, логин, админка
  src/api.ts          типизированный клиент JSON API + CSRF
  src/types.ts        типы данных API
  src/styles.css      единая дизайн-система
  dist/               production-сборка, которую раздаёт Django
stages/
  api.py / api_urls.py  JSON API сайта и админки
   analytics.py          метрики, списки студентов, CSV
   gamification.py       XP, уровни, серии, значки
   grading.py            проверка и сохранение попыток
  models.py             этапы, вопросы, прогресс, результаты
  utils.py              выбор 20 вопросов, блокировки, синхронизация
  i18n.py               строки интерфейса RU/KY
  data/stages.json      13 этапов: заголовки, уроки, задания
  questions/stage_01.json … stage_13.json  13 банков по 100 вопросов
  management/commands/  загрузка этапов и вопросов
```

## Банк вопросов

Один вопрос в `stages/questions/stage_XX.json`:

```json
{
  "kind": "single",
  "q": "Что выведет print(\"Привет\")?",
  "q_ky": "print(\"Салам\") эмнени чыгарат?",
  "code": "print(\"Привет\")",
  "a": "Привет",
  "b": "print",
  "c": "Ничего",
  "d": "4",
  "a_ky": "Салам",
  "b_ky": "print",
  "c_ky": "Эч нерсе",
  "d_ky": "4",
  "correct": "a",
  "explain_ru": "print выводит строку без кавычек.",
  "explain_ky": "print сапты кавычкасыз чыгарат.",
  "topic": "Введение, print и комментарии"
}
```

Поле `topic` необязательно: если его нет, импортер подставляет название этапа.

Типы вопросов: `single`, `multiple`, `output`, `debug`.
Вопросы простые: по теме этапа, с одним ответом. В каждом этапе не меньше 50
вопросов. Вопрос, на который после 5 и более ответов верно отвечают реже 60%,
попадает в «Самые сложные вопросы» на странице аналитики — его стоит упростить
или убрать из файла.

Уроки в `stages/data/stages.json` пишутся в простом Markdown: заголовки, списки,
цитаты, `код` и блоки кода (блок с пометкой `text` показывается как вывод).

Порог сдачи: 80%. В попытке 20 случайных вопросов без повторов, пока банк не
исчерпан.
