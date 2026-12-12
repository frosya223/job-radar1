import os
import re
import html
import logging
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any
import xml.etree.ElementTree as ET

import requests
from dotenv import load_dotenv
from openai import OpenAI


# ============================================================
# НАСТРОЙКИ
# ============================================================

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "qwen/qwen3.8-27b"
).strip()

REGION = "Калужская область"
REGION_CODE = "40"

DAYS_BACK = 14
MAX_JOBS = 10                 # максимум вакансий в Telegram-дайджесте
MAX_AI_JOBS = 20              # максимум карточек, передаваемых ИИ
MAX_AI_DESCRIPTION_CHARS = 350  # ограничение описания в запросе к ИИ

REQUEST_TIMEOUT = 30

TRUDVSEM_URL = (
    f"https://opendata.trudvsem.ru/api/v1/vacancies/region/{REGION_CODE}"
)

HIMALAYAS_URL = "https://himalayas.app/jobs/api/search"

HH_RSS_URL = "https://hh.ru/search/vacancy/rss"
JOBICY_URL = "https://jobicy.com/api/jobs"
REMOTEOK_URL = "https://remoteok.com/api"
WWR_RSS_URL = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


# ============================================================
# IT-КЛЮЧЕВЫЕ СЛОВА
# ============================================================

IT_KEYWORDS = [
    "python",
    "программист",
    "разработчик",
    "developer",
    "software engineer",
    "frontend",
    "front-end",
    "backend",
    "back-end",
    "fullstack",
    "full-stack",
    "тестировщик",
    "тестирование",
    "qa engineer",
    "qa tester",
    "аналитик данных",
    "data analyst",
    "data science",
    "machine learning",
    "машинное обучение",
    "искусственный интеллект",
    "нейросет",
    "devops",
    "системный администратор",
    "web-разработчик",
    "веб-разработчик",
    "javascript",
    "java developer",
    "c++",
    "c#",
    "sql",
    "php",
    "информационные технологии",
    "it-специалист",
    "техническая поддержка",
    "системный аналитик",
    "1с-программист",
]


# ============================================================
# КЛЮЧЕВЫЕ СЛОВА ТОЛЬКО ДЛЯ СТАЖИРОВОК
# ============================================================

INTERNSHIP_KEYWORDS = [
    "стажер",
    "стажёр",
    "стажировка",
    "стажерская программа",
    "стажёрская программа",
    "internship",
    "trainee",
    "практикант",
    "производственная практика",
    "учебная практика",
    "преддипломная практика",
    "практика для студентов",
    "студенческая практика",
    "программа практики",
    "практика в it",
    "it intern",
    "developer intern",
    "software engineer intern",
    "qa intern",
    "python intern",
]


SEARCH_TERMS_TRUDVSEM = [
    "программист стажер",
    "разработчик стажер",
    "тестировщик стажер",
    "стажировка IT",
    "практикант программист",
    "стажер техническая поддержка",
    "аналитик данных стажер",
    "junior программист",
    "junior разработчик",
    "разработчик без опыта",
    "тестировщик без опыта",
    "аналитик данных без опыта",
]

SEARCH_TERMS_HIMALAYAS = [
    "software engineer intern",
    "python intern",
    "developer intern",
    "frontend intern",
    "backend intern",
    "QA intern",
    "data analyst intern",
    "junior software engineer",
    "junior python developer",
    "junior QA",
    "entry level developer",
    "entry level data analyst",
]


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================

def clean_text(value: Any) -> str:
    if value is None:
        return ""

    if isinstance(value, list):
        return " ".join(clean_text(x) for x in value)

    if isinstance(value, dict):
        return " ".join(clean_text(x) for x in value.values())

    text = html.unescape(str(value))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def parse_date(value: Any):
    if not value:
        return None

    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(
                value,
                tz=timezone.utc
            )

        text = str(value).strip()

        if text.isdigit():
            return datetime.fromtimestamp(
                int(text),
                tz=timezone.utc
            )

        try:
            result = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            # RSS обычно использует дату RFC 822, например:
            # Tue, 10 Dec 2026 09:30:00 +0000
            result = parsedate_to_datetime(text)

        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)

        return result

    except (ValueError, TypeError, OverflowError):
        return None


def is_recent(date_value: Any) -> bool:
    parsed = parse_date(date_value)

    # Если дата отсутствует, не отбрасываем вакансию автоматически.
    if parsed is None:
        return True

    cutoff = (
        datetime.now(timezone.utc)
        - timedelta(days=DAYS_BACK)
    )

    return parsed >= cutoff


def normalize_job(
    title="",
    company="",
    description="",
    url="",
    salary="",
    location="",
    date=None,
    source="",
    experience="",
):
    return {
        "title": clean_text(title) or "Название не указано",
        "company": clean_text(company) or "Работодатель не указан",
        "description": clean_text(description),
        "url": clean_text(url),
        "salary": clean_text(salary) or "Не указана",
        "location": clean_text(location) or "Не указано",
        "date": date,
        "source": source,
        "experience": clean_text(experience),
    }


# ============================================================
# ПРОВЕРКА: IT-ВАКАНСИЯ ИЛИ НЕТ
# ============================================================

def is_it_job(job: dict) -> bool:
    text = " ".join([
        job["title"],
        job["description"],
        job["experience"],
    ]).lower()

    return any(
        keyword in text
        for keyword in IT_KEYWORDS
    )


# ============================================================
# ПРОВЕРКА: ИМЕННО СТАЖИРОВКА
# ============================================================

def is_internship(job: dict) -> bool:
    text = " ".join([
        job["title"],
        job["description"],
        job["experience"],
    ]).lower()

    # Русские обозначения стажировки
    russian_match = any(
        keyword in text
        for keyword in INTERNSHIP_KEYWORDS
    )

    # Английское intern проверяем как отдельное слово,
    # чтобы не принимать, например, internal за internship.
    english_match = bool(
        re.search(
            r"\b(intern|internship|trainee)\b",
            text
        )
    )

    return russian_match or english_match


# ============================================================
# РАБОТА РОССИИ
# ============================================================

def extract_trudvsem_vacancies(data: dict) -> list:
    results = data.get("results", {})
    vacancies = results.get("vacancies", [])

    if isinstance(vacancies, dict):
        vacancies = [vacancies]

    normalized = []

    for item in vacancies:
        vacancy = item.get("vacancy", item)

        if not isinstance(vacancy, dict):
            continue

        salary = vacancy.get("salary", "")

        if isinstance(salary, dict):
            salary = " — ".join(
                str(value)
                for value in salary.values()
                if value
            )

        addresses = vacancy.get("addresses", "")

        if isinstance(addresses, dict):
            addresses = addresses.get("address", addresses)

        if isinstance(addresses, list):
            addresses = ", ".join(
                clean_text(x)
                for x in addresses
            )

        normalized.append(
            normalize_job(
                title=(
                    vacancy.get("job-name")
                    or vacancy.get("profession")
                ),
                company=(
                    vacancy.get("company")
                    or vacancy.get("company-name")
                ),
                description=(
                    vacancy.get("duty")
                    or vacancy.get("vacancy_text")
                    or vacancy.get("requirements")
                ),
                url=(
                    vacancy.get("vac_url")
                    or vacancy.get("url")
                ),
                salary=salary,
                location=(
                    addresses
                    or vacancy.get("region")
                    or REGION
                ),
                date=(
                    vacancy.get("creation-date")
                    or vacancy.get("creation_date")
                ),
                source="Работа России",
                experience=(
                    vacancy.get("experience")
                    or vacancy.get("experience-name")
                ),
            )
        )

    return normalized


def fetch_trudvsem() -> list:
    logging.info("Поиск IT-вакансий для начинающих на Работа России...")

    all_jobs = []
    seen = set()

    for term in SEARCH_TERMS_TRUDVSEM:
        try:
            response = requests.get(
                TRUDVSEM_URL,
                params={
                    "text": term,
                    "limit": 100,
                    "offset": 0,
                },
                headers={
                    "User-Agent": "JobRadar/1.0"
                },
                timeout=REQUEST_TIMEOUT,
            )

            response.raise_for_status()
            data = response.json()

            jobs = extract_trudvsem_vacancies(data)

            for job in jobs:
                key = (
                    job["title"].lower(),
                    job["company"].lower(),
                    job["url"],
                )

                if key not in seen:
                    seen.add(key)
                    all_jobs.append(job)

            logging.info(
                "Работа России | %s | найдено: %s",
                term,
                len(jobs),
            )

        except requests.RequestException as error:
            logging.warning(
                "Ошибка Работа России: %s",
                error
            )

        except (ValueError, AttributeError, TypeError) as error:
            logging.warning(
                "Ошибка обработки Работа России: %s",
                error
            )

    return all_jobs


# ============================================================
# HIMALAYAS
# ============================================================

def fetch_himalayas() -> list:
    logging.info("Поиск IT-вакансий для начинающих на Himalayas...")

    all_jobs = []
    seen = set()

    for term in SEARCH_TERMS_HIMALAYAS:
        try:
            response = requests.get(
                HIMALAYAS_URL,
                params={
                    "q": term,
                    "country": "RU",
                    "sort": "recent",
                    "page": 1,
                },
                headers={
                    "User-Agent": "JobRadar/1.0"
                },
                timeout=REQUEST_TIMEOUT,
            )

            response.raise_for_status()
            data = response.json()

            for item in data.get("jobs", []):
                job = normalize_job(
                    title=item.get("title"),
                    company=item.get("companyName"),
                    description=(
                        item.get("description")
                        or item.get("excerpt")
                    ),
                    url=item.get("applicationLink"),
                    salary=(
                        f'{item.get("minSalary")}–'
                        f'{item.get("maxSalary")} '
                        f'{item.get("currency", "")}'
                        if (
                            item.get("minSalary")
                            or item.get("maxSalary")
                        )
                        else ""
                    ),
                    location=(item.get("location") or item.get("country") or "Удалённо"),
                    date=item.get("pubDate"),
                    source="Himalayas",
                    experience=item.get("seniority", ""),
                )

                key = item.get("guid") or (
                    job["title"].lower(),
                    job["company"].lower(),
                )

                if key not in seen:
                    seen.add(key)
                    all_jobs.append(job)

            logging.info(
                "Himalayas | %s | найдено: %s",
                term,
                len(data.get("jobs", [])),
            )

        except requests.RequestException as error:
            logging.warning(
                "Ошибка Himalayas: %s",
                error
            )

        except (ValueError, AttributeError, TypeError) as error:
            logging.warning(
                "Ошибка обработки Himalayas: %s",
                error
            )

    return all_jobs



# ============================================================
# ДОПОЛНИТЕЛЬНЫЕ ИСТОЧНИКИ: HEADHUNTER RSS, JOBICY, REMOTEOK,
# WE WORK REMOTELY, ARBEITNOW, REMOTIVE
# ============================================================

def request_headers() -> dict:
    return {"User-Agent": "JobRadar/1.1 (vacancy aggregator)"}


def extract_rss_jobs(xml_text: str, source: str, default_location: str = "") -> list:
    """Разбирает стандартную RSS-ленту и приводит записи к общей структуре."""
    result = []
    root = ET.fromstring(xml_text)

    for item in root.findall(".//item"):
        result.append(normalize_job(
            title=item.findtext("title", default=""),
            company="",
            description=item.findtext("description", default=""),
            url=item.findtext("link", default=""),
            location=default_location,
            date=item.findtext("pubDate", default=""),
            source=source,
            experience=" ".join(
                node.text or "" for node in item.findall("category")
            ),
        ))
    return result


def fetch_hh_rss() -> list:
    logging.info("Поиск вакансий на HeadHunter RSS...")
    terms = [
        "стажер python",
        "junior python",
        "разработчик без опыта",
        "тестировщик без опыта",
        "аналитик данных без опыта",
        "junior QA",
    ]
    jobs, seen = [], set()

    for term in terms:
        try:
            response = requests.get(
                HH_RSS_URL,
                params={
                    "area": REGION_CODE,
                    "text": term,
                    "clusters": "true",
                    "enable_snippets": "true",
                },
                headers=request_headers(),
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            batch = extract_rss_jobs(
                response.text, "HeadHunter RSS", REGION
            )
            for job in batch:
                key = job["url"] or (job["title"].lower(), term)
                if key not in seen:
                    seen.add(key)
                    jobs.append(job)
            logging.info("HeadHunter RSS | %s | найдено: %s", term, len(batch))
        except (requests.RequestException, ET.ParseError, ValueError) as error:
            logging.warning("Ошибка HeadHunter RSS (%s): %s", term, error)

    return jobs


def _items_from_payload(data: Any, keys=("jobs", "data", "vacancies", "results")) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


def fetch_jobicy() -> list:
    logging.info("Поиск вакансий на Jobicy...")
    try:
        response = requests.get(
            JOBICY_URL,
            params={"count": 50, "tag": "python"},
            headers=request_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        jobs = []

        for item in _items_from_payload(data):
            if not isinstance(item, dict):
                continue
            salary_min = item.get("salaryMin")
            salary_max = item.get("salaryMax")
            currency = item.get("salaryCurrency") or item.get("currency") or ""
            salary = ""
            if salary_min or salary_max:
                salary = f"{salary_min or ''}–{salary_max or ''} {currency}".strip(" –")

            jobs.append(normalize_job(
                title=item.get("jobTitle") or item.get("title"),
                company=item.get("companyName") or item.get("company"),
                description=item.get("jobDescription") or item.get("jobExcerpt") or item.get("description"),
                url=item.get("url") or item.get("jobUrl"),
                salary=salary,
                location=item.get("jobGeo") or item.get("location"),
                date=item.get("pubDate") or item.get("date"),
                source="Jobicy",
                experience=" ".join(str(item.get(k) or "") for k in ("jobLevel", "jobType")),
            ))
        logging.info("Jobicy | получено: %s", len(jobs))
        return jobs
    except (requests.RequestException, ValueError, TypeError) as error:
        logging.warning("Ошибка Jobicy: %s", error)
        return []


def fetch_remoteok() -> list:
    logging.info("Поиск вакансий на Remote OK...")
    try:
        response = requests.get(
            REMOTEOK_URL,
            params={"tag": "python"},
            headers=request_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        jobs = []

        # API Remote OK возвращает первым элементом служебную metadata-запись.
        for item in _items_from_payload(data):
            if not isinstance(item, dict):
                continue
            title = item.get("position") or item.get("title")
            url = item.get("url")
            if not title or not url:
                continue

            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            salary = ""
            if salary_min or salary_max:
                salary = f"{salary_min or ''}–{salary_max or ''}".strip(" –")

            jobs.append(normalize_job(
                title=title,
                company=item.get("company"),
                description=item.get("description"),
                url=url,
                salary=salary,
                location=item.get("location") or item.get("region"),
                date=item.get("date"),
                source="Remote OK",
                experience=" ".join(item.get("tags", [])) if isinstance(item.get("tags"), list) else "",
            ))
        logging.info("Remote OK | получено: %s", len(jobs))
        return jobs
    except (requests.RequestException, ValueError, TypeError) as error:
        logging.warning("Ошибка Remote OK: %s", error)
        return []


def fetch_wwr() -> list:
    logging.info("Поиск вакансий на We Work Remotely...")
    try:
        response = requests.get(
            WWR_RSS_URL,
            headers=request_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        jobs = extract_rss_jobs(response.text, "We Work Remotely", "Удалённо")
        logging.info("We Work Remotely | получено: %s", len(jobs))
        return jobs
    except (requests.RequestException, ET.ParseError, ValueError) as error:
        logging.warning("Ошибка We Work Remotely: %s", error)
        return []


def fetch_arbeitnow() -> list:
    logging.info("Поиск вакансий на Arbeitnow...")
    try:
        response = requests.get(
            ARBEITNOW_URL,
            params={"page": 1},
            headers=request_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        jobs = []

        for item in _items_from_payload(data):
            if not isinstance(item, dict):
                continue
            tags = item.get("tags") or []
            job_types = item.get("job_types") or []
            jobs.append(normalize_job(
                title=item.get("title"),
                company=item.get("company_name") or item.get("company"),
                description=item.get("description"),
                url=item.get("url"),
                location=item.get("location"),
                date=item.get("created_at") or item.get("date"),
                source="Arbeitnow",
                experience=" ".join(
                    [clean_text(tags), clean_text(job_types), "remote" if item.get("remote") else ""]
                ),
            ))
        logging.info("Arbeitnow | получено: %s", len(jobs))
        return jobs
    except (requests.RequestException, ValueError, TypeError) as error:
        logging.warning("Ошибка Arbeitnow: %s", error)
        return []


def fetch_remotive() -> list:
    logging.info("Поиск вакансий на Remotive...")
    try:
        response = requests.get(
            REMOTIVE_URL,
            params={"search": "python", "limit": 50},
            headers=request_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        jobs = []

        for item in _items_from_payload(data):
            if not isinstance(item, dict):
                continue
            jobs.append(normalize_job(
                title=item.get("title"),
                company=item.get("company_name") or item.get("company"),
                description=item.get("description"),
                url=item.get("url"),
                location=item.get("candidate_required_location") or item.get("location"),
                date=item.get("publication_date") or item.get("date"),
                source="Remotive",
                experience=" ".join(
                    str(item.get(k) or "") for k in ("job_type", "category")
                ),
            ))
        logging.info("Remotive | получено: %s", len(jobs))
        return jobs
    except (requests.RequestException, ValueError, TypeError) as error:
        logging.warning("Ошибка Remotive: %s", error)
        return []



# ============================================================
# КЛАССИФИКАЦИЯ НАЧАЛЬНЫХ IT-ВАКАНСИЙ
# ============================================================

JUNIOR_KEYWORDS = [
    "junior", "джуниор", "младший", "начинающий",
    "entry-level", "entry level", "graduate", "выпускник",
    "молодой специалист", "начальный уровень",
]

NO_EXPERIENCE_KEYWORDS = [
    "без опыта", "опыт работы не требуется", "не требуется опыт",
    "опыт не обязателен", "можно без опыта", "без предыдущего опыта",
    "no experience", "no prior experience", "no work experience",
    "no experience required", "experience not required",
    "0 лет опыта", "готовы обучать", "обучение предоставляется",
]


def classify_beginner_job(job: dict) -> str:
    title = job.get("title", "").lower()
    description = job.get("description", "").lower()
    experience = job.get("experience", "").lower()
    combined = " ".join((title, description, experience))

    if is_internship(job):
        return "Стажировка"

    # Junior определяется прежде всего по названию и полю опыта/уровня.
    junior_text = " ".join((title, experience))
    if any(word in junior_text for word in JUNIOR_KEYWORDS):
        return "Junior"

    # В описании ищем только явные формулировки об отсутствии опыта.
    if any(word in combined for word in NO_EXPERIENCE_KEYWORDS):
        return "Без опыта"

    return ""


# ============================================================
# ОБЩАЯ ФИЛЬТРАЦИЯ
# ============================================================

def filter_jobs(jobs: list) -> list:
    result = []
    seen = set()

    for job in jobs:
        if not is_it_job(job):
            continue

        category = classify_beginner_job(job)
        if not category:
            continue

        if not is_recent(job.get("date")):
            continue

        normalized_url = (job.get("url") or "").strip().rstrip("/").lower()
        key = normalized_url or (
            job.get("title", "").lower(),
            job.get("company", "").lower(),
        )
        if key in seen:
            continue

        seen.add(key)
        job["category"] = category
        result.append(job)

    result.sort(
        key=lambda job: (
            parse_date(job.get("date"))
            or datetime.min.replace(tzinfo=timezone.utc)
        ),
        reverse=True,
    )

    # В ИИ передаём не больше MAX_AI_JOBS коротких карточек.
    return result[:MAX_AI_JOBS]



# ============================================================
# GROQ + QWEN 27B
# ============================================================

def create_digest(jobs: list) -> str:
    if not jobs:
        return (
            f"Job Radar | {REGION}\n\n"
            "Новых подходящих IT-вакансий для начинающих пока не найдено."
        )

    if not GROQ_API_KEY:
        raise RuntimeError("Не указан GROQ_API_KEY в файле .env")

    client = OpenAI(
        api_key=GROQ_API_KEY,
        base_url="https://api.groq.com/openai/v1",
    )

    # Передаём ИИ только необходимые поля и короткие описания.
    jobs_text = []
    for index, job in enumerate(jobs[:MAX_AI_JOBS], start=1):
        description = clean_text(job.get("description", ""))[:MAX_AI_DESCRIPTION_CHARS]
        jobs_text.append(
            f"ВАКАНСИЯ {index}\n"
            f"Категория: {job.get('category', 'Начальная позиция')}\n"
            f"Название: {job.get('title', '')[:120]}\n"
            f"Компания: {job.get('company', '')[:100]}\n"
            f"Регион/доступность: {job.get('location', '')[:100]}\n"
            f"Зарплата: {job.get('salary', '')[:60]}\n"
            f"Опыт/уровень: {job.get('experience', '')[:100]}\n"
            f"Источник: {job.get('source', '')}\n"
            f"Описание: {description}\n"
            f"Ссылка: {job.get('url', '')}\n"
        )

    prompt = f"""
Ты анализируешь IT-вакансии для начинающих специалистов из Калужской области.

Подходят:
- Вакансии с местом работы в Калужской области.
- Удалённые вакансии, для которых прямо подтверждена доступность
  кандидатам из России.

Не считай международную удалённую вакансию подходящей,
если доступность для РФ не подтверждена.

СТРОГО СОБЛЮДАЙ ПОРЯДОК ТРЁХ РАЗДЕЛОВ:

1. **Подходят — Калужская область / РФ**
Всегда выводи этот заголовок первым.
Если подходящих вакансий нет, обязательно напиши:
«Подходящих вакансий не найдено».

2. **Удалённые — доступность для РФ не подтверждена**
Помещай сюда удалённые вакансии, если география найма
не позволяет подтвердить возможность работы из России.

3. **Не подходят по географии/опыту**
Помещай сюда вакансии из других регионов и стран,
а также позиции, которые фактически требуют опыта
выше начального уровня.

Не смешивай вакансии между разделами.
Не дублируй одну вакансию в нескольких разделах.

ФОРМАТ КАЖДОЙ ВАКАНСИИ — максимум 3 строки:

**Название — компания** (категория)
Регион: коротко. Причина отказа — если не подходит.
Ссылка: полный URL.

ОБЯЗАТЕЛЬНЫЕ ПРАВИЛА:
- Не пиши вступление, шапку и заключение.
- Не более {MAX_JOBS} вакансий суммарно.
- Не выдумывай географию и доступность для РФ.
- Не пропускай прямые ссылки на вакансии.
- Не включай вакансии, которые не относятся к стажировкам,
  Junior или позициям без опыта.
- Не считай вакансию подходящей только потому,
  что в ней не указаны требования к опыту.
- Сохраняй исходные названия компаний и вакансий.

Список вакансий:
{chr(10).join(jobs_text)}
"""

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты специалист по анализу IT-вакансий для студентов "
                    "и начинающих специалистов. Работай только с переданными данными."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_completion_tokens=900,
    )

    return response.choices[0].message.content.strip()


# ============================================================
# TELEGRAM
# ============================================================

def split_message(text: str, limit: int = 3900) -> list:
    chunks = []
    current = ""

    for paragraph in text.split("\n"):
        candidate = (
            current + "\n" + paragraph
            if current
            else paragraph
        )

        if len(candidate) > limit:
            if current:
                chunks.append(current)

            current = paragraph
        else:
            current = candidate

    if current:
        chunks.append(current)

    return chunks


def send_telegram(text: str):

    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError(
            "Не указан TELEGRAM_BOT_TOKEN"
        )

    if not TELEGRAM_CHAT_ID:
        raise RuntimeError(
            "Не указан TELEGRAM_CHAT_ID"
        )

    url = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    )

    for chunk in split_message(text):
        response = requests.post(
            url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": chunk,
                "disable_web_page_preview": True,
            },
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()

        result = response.json()

        if not result.get("ok"):
            raise RuntimeError(
                f"Ошибка Telegram: {result}"
            )



# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 55)
    print("JOB RADAR — IT ВАКАНСИИ ДЛЯ НАЧИНАЮЩИХ")
    print("=" * 55)

    source_fetchers = [
        ("Работа России", fetch_trudvsem),
        ("Himalayas", fetch_himalayas),
        ("HeadHunter RSS", fetch_hh_rss),
        ("Jobicy", fetch_jobicy),
        ("Remote OK", fetch_remoteok),
        ("We Work Remotely", fetch_wwr),
        ("Arbeitnow", fetch_arbeitnow),
        ("Remotive", fetch_remotive),
    ]

    all_jobs = []
    for source_name, fetcher in source_fetchers:
        source_jobs = fetcher()
        print(f"Получено с {source_name}: {len(source_jobs)}")
        all_jobs.extend(source_jobs)

    suitable_jobs = filter_jobs(all_jobs)

    print("\nПодходящих IT-вакансий для начинающих:", len(suitable_jobs))
    print("Передано ИИ карточек:", min(len(suitable_jobs), MAX_AI_JOBS))

    if suitable_jobs:
        for index, job in enumerate(suitable_jobs, start=1):
            print(
                f"{index}. [{job.get('category', 'Начальная позиция')}] "
                f"{job['title']} | {job['company']} | {job['source']}"
            )

    print("\nФормируем дайджест...")
    if suitable_jobs:
        message = create_digest(suitable_jobs)
    else:
        message = (
            f"Job Radar — {REGION}\n\n"
            "За последние 14 дней подходящих IT-вакансий "
            "для начинающих не найдено.\n"
            "Искались стажировки, Junior и вакансии без опыта."
        )

    print("\n" + "=" * 55)
    print(message)
    print("=" * 55)

    print("\nОтправляем в Telegram...")
    send_telegram(message)
    print("\nГотово! Дайджест отправлен.")


if __name__ == "__main__":
    try:
        main()

    except Exception as error:
        logging.exception(
            "Ошибка выполнения Job Radar: %s",
            error
        )
