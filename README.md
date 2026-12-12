Job Radar — автоматизированный поиск IT-вакансий
Job Radar — Python-приложение для автоматического поиска, фильтрации и AI-анализа вакансий для начинающих IT-специалистов.

Проект собирает вакансии из нескольких открытых источников, обрабатывает и объединяет полученные данные, отбирает предложения для Internship, Junior и кандидатов без опыта, а затем отправляет краткий дайджест в Telegram.

GitHub: https://github.com/frosya223/job-radar

Возможности
Поиск IT-вакансий по нескольким внешним источникам.
Поддержка категорий Internship, Junior и вакансий без опыта.
Фильтрация по региону, направлению и дате публикации.
Нормализация данных из разных источников в единый формат.
Удаление дубликатов вакансий.
AI-анализ и формирование краткого дайджеста с помощью Groq API и модели Qwen.
Отправка результатов в Telegram с прямыми ссылками на вакансии.
Автоматический ежедневный запуск через GitHub Actions.
Источники вакансий
Приложение получает данные из восьми источников:

Источник	Способ получения данных
Работа России	REST API
HeadHunter	RSS
Himalayas	REST API
Jobicy	REST API
Remote OK	REST API
We Work Remotely	RSS
Arbeitnow	REST API
Remotive	REST API
Данные из источников приводятся к единой структуре для дальнейшей обработки.

Как работает приложение
Сбор данных. Python отправляет HTTP-запросы к API и RSS-источникам и получает информацию о вакансиях.
Обработка. Полученные данные разбираются, нормализуются и объединяются в общий список.
Фильтрация. Приложение отбирает вакансии по IT-направлениям, уровню опыта, региону и дате публикации.
Дедупликация. Повторяющиеся вакансии удаляются.
AI-анализ. Отобранные вакансии передаются в Groq API, где модель Qwen анализирует их и помогает сформировать структурированный дайджест.
Отправка. Результат отправляется пользователю через Telegram Bot API.
Автоматизация. GitHub Actions запускает приложение по расписанию или вручную.
Технологический стек
Python — основная логика приложения.
Requests — HTTP-запросы к внешним сервисам.
JSON / XML / RSS — получение и обработка данных.
Groq API / Qwen — AI-анализ и классификация вакансий.
OpenAI Python SDK — взаимодействие с AI API через совместимый интерфейс.
Telegram Bot API — отправка уведомлений.
GitHub Actions — автоматизация запуска приложения.
python-dotenv — работа с переменными окружения.
Запуск проекта
1. Клонирование репозитория
git clone https://github.com/frosya223/job-radar.git
cd job-radar
2. Установка зависимостей
pip install -r requirements.txt
3. Настройка переменных окружения
Создайте файл .env в корневой директории проекта:

GROQ_API_KEY=your_groq_api_key
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
Укажите собственные значения API-ключа Groq, токена Telegram-бота и ID чата.

4. Запуск
python main.py
Автоматизация через GitHub Actions
Для автоматического запуска используется GitHub Actions.

Workflow поддерживает:

ежедневный запуск по расписанию;
ручной запуск через интерфейс GitHub Actions.
Для работы автоматизации необходимо добавить следующие секреты в настройках репозитория:

GROQ_API_KEY
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
Пример результата
После обработки вакансий приложение отправляет в Telegram структурированный дайджест с категориями, информацией о регионе или доступности удалённой работы и прямыми ссылками на вакансии.

Подходят — Калужская область / РФ Подходящих вакансий не найдено.

Удалённые — доступность для РФ не подтверждена Staff Machine Learning Engineer (Credit International ML) — Affirm (Стажировка) Регион: Не указано. Причина отказа: удалённый формат не подтверждён для РФ. Ссылка: https://www.arbeitnow.co.uk/jobs/companies/affirm/staff-machine-learning-engineer-credit-international-ml-222241

Не подходят по географии/опыту Senior Business Development Manager (m/w/d) Software Engineering Services — Windhoff Group (Стажировка) Регион: Berlin. Причина отказа: требует Senior-уровня, не Калужская область. Ссылка: https://www.arbeitnow.com/jobs/companies/windhoff-group/senior-business-development-manager-software-engineering-services-berlin-13889

Graduate Product Manager — Trading212 (Junior) Регион: London. Причина отказа: нахождение в Лондоне, не Калужская область. Ссылка: https://www.arbeitnow.co.uk/jobs/companies/trading212/graduate-product-manager-london-353953

Graduate Transfer Operations Analyst — Trading212 (Стажировка) Регион: London. Причина отказа: нахождение в Лондоне, не Калужская область. Ссылка: https://www.arbeitnow.co.uk/jobs/companies/trading212/graduate-transfer-operations-analyst-london-452120

Junior Software Entwickler (m/w/d) — Knowtion GmbH (Junior) Регион: Karlsruhe. Причина отказа: нахождение в Карлсруэ, не Калужская область. Ссылка: https://www.arbeitnow.com/jobs/companies/knowtion-gmbh/junior-software-entwickler-karlsruhe-451280

Junior Fullstack-разработчик (Python, JavaScript) — Bastau Project (Junior) Регион: Астана (Казахстан). Причина отказа: регион не Калужская область, удалёнка не подтверждена. Ссылка: https://hh.ru/vacancy/140370405

Junior Functioneel Beheerder & Data Analist — The Trainee Company (Стажировка) Регион: Den Bosch, Нидерланды. Причина отказа: нахождение в Нидерландах, не Калужская область. Ссылка: https://www.arbeitnow.nl/jobs/companies/the-trainee-company/junior-functioneel-beheerder-data-analist-den-bosch-3503

Software Engineering Consultant — Netlight (Стажировка) Регион: Zurich. Причина отказа: нахождение в Цюрихе, не Калужская область. Ссылка: https://www.arbeitnow.ch/jobs/companies/netlight/software-engineering-consultant-zurich-42483

hbo-stage Analyseren kwaliteit bouwvergunningen BAG — Centraal Bureau voor de Statistiek (Стажировка) Регион: Den Haag, Нидерланды. Причина отказа: нахождение в Нидерландах, не Калужская область. Ссылка: https://www.arbeitnow.nl/jobs/companies/centraal-bureau-voor-de-statistiek/hbo-stage-analyseren-kwaliteit-bouwvergunningen-bag-den-haag-97112

IT Internship - AI Engineer (IP-Networks Routing) — Swisscom (Стажировка) Регион: Rotterdam, Нидерланды. Причина отказа: нахождение в Нидерландах, не Калужская область. Ссылка: https://www.arbeitnow.nl/j

Цель проекта
Проект разработан для решения практической задачи автоматизированного поиска подходящих IT-вакансий для начинающих специалистов.

В процессе разработки были применены навыки интеграции внешних API, обработки и фильтрации данных, работы с AI-сервисами, автоматизации задач и взаимодействия с Telegram Bot API.
