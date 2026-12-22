"""Загрузка записей и правила проверки. Общий код для check.py и build.py."""
import datetime as dt
import re
from pathlib import Path
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).parent
STATUS = {"closed": "Закрылся", "left": "Ушёл", "blocked": "Заблокирован", "returned": "Вернулся"}
EVENTS = set(STATUS) | {"announced", "note"}
FIELDS = {"name", "category", "owner", "epitaph", "born", "summary", "events", "replacements", "notice", "checked"}
REQUIRED = {"name", "category", "owner", "summary", "events", "checked"}
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
MONTHS_NOM = "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь".split()
BYPASS = re.compile(r"\b(vpn|впн|прокси\w*|proxy|зеркал\w*|tor browser|обход\w* блокиров\w*|обойти блокиров\w*|dpi|промокод\w*)\b", re.I)
META = re.compile(r"\b(meta|instagram|facebook|инстаграм\w*|фейсбук\w*|threads)\b", re.I)


class DateLoader(yaml.SafeLoader):
    """Даты остаются строками: 2022, 2022-01 и 2022-01-15 означают разную точность."""


DateLoader.yaml_implicit_resolvers = {
    k: [(t, r) for t, r in v if t != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def read(path):
    return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=DateLoader)


def first_day(value):
    """Первый день периода. Бросает ValueError, если дата записана неверно."""
    s = str(value)
    if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", s):
        raise ValueError(s)
    return dt.date.fromisoformat((s + "-01-01")[:10])


def human(value):
    p = str(value).split("-")
    if len(p) == 1:
        return f"{p[0]} год"
    if len(p) == 2:
        return f"{MONTHS_NOM[int(p[1]) - 1]} {p[0]}"
    return f"{int(p[2])} {MONTHS[int(p[1]) - 1]} {p[0]}"


def turning_point(rec):
    """Последнее событие, которое определяет статус."""
    return [e for e in rec["events"] if e["type"] in STATUS][-1]


def texts(rec):
    yield from (str(rec.get(k, "")) for k in ("name", "owner", "epitaph", "summary"))
    yield from (str(e.get("text", "")) for e in rec["events"])
    for r in rec.get("replacements") or []:
        yield f"{r.get('name', '')} {r.get('note', '')}"


def validate(slug, rec, categories, banned, today=None):
    """Возвращает список ошибок одной записи."""
    today = today or dt.date.today()
    if not isinstance(rec, dict):
        return ["файл пуст или это не набор полей"]
    err = [f"нет поля {f}" for f in sorted(REQUIRED) if not rec.get(f)]
    err += [f"неизвестное поле {f}" for f in sorted(set(rec) - FIELDS)]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        err.append("имя файла: только латиница, цифры и дефис")
    if rec.get("category") and rec["category"] not in categories:
        err.append(f"нет такой категории: {rec['category']}")

    def link(url, where):
        parts = urlsplit(str(url))
        host = (parts.hostname or "").lower()
        if parts.scheme != "https" or "." not in host:
            err.append(f"{where}: нужна полная ссылка https, а не {url}")
        elif any(host == d or host.endswith("." + d) for d in banned):
            err.append(f"{where}: источник {host} не принимаем, найдите другой")

    def date(value, where):
        try:
            d = first_day(value)
        except ValueError:
            err.append(f"{where}: дата {value!r}, а нужна ГГГГ, ГГГГ-ММ или ГГГГ-ММ-ДД")
            return None
        if d > today:
            err.append(f"{where}: дата {value} ещё не наступила")
        return d

    events = rec.get("events")
    if events and (not isinstance(events, list) or not all(isinstance(e, dict) for e in events)):
        return err + ["events: нужен список событий"]
    prev = None
    for n, e in enumerate(events or [], 1):
        where = f"событие {n}"
        if e.get("type") not in EVENTS:
            err.append(f"{where}: тип {e.get('type')!r}, а можно {', '.join(sorted(EVENTS))}")
        if extra := set(e) - {"date", "type", "text", "sources", "partial"}:
            err.append(f"{where}: лишние поля {', '.join(sorted(extra))}")
        if not e.get("text"):
            err.append(f"{where}: нет текста")
        if not isinstance(e.get("sources"), list) or not e["sources"]:
            err.append(f"{where}: нет источника")
        else:
            for url in e["sources"]:
                link(url, where)
        d = date(e.get("date"), where)
        if d and prev and d < prev:
            err.append(f"{where}: события должны идти по порядку дат")
        prev = d or prev
    if events and not any(e.get("type") in STATUS for e in events):
        err.append("нет события, которое задаёт статус")
    if born := rec.get("born"):
        if not isinstance(born, dict) or not born.get("year") or not born.get("source"):
            err.append("born: нужны year и source")
        else:
            date(born["year"], "born")
            link(born["source"], "born")
    if rec.get("checked"):
        date(rec["checked"], "checked")
    reps = rec.get("replacements") or []
    if not isinstance(reps, list) or not all(isinstance(r, dict) and r.get("name") and set(r) <= {"name", "note"} for r in reps):
        return err + ["replacements: у каждой замены нужно name, можно добавить note, ссылки не ставим"]
    if events:
        joined = " ".join(texts(rec))
        if m := BYPASS.search(joined):
            err.append(f"слово «{m[0]}»: способы обхода и рекламу не публикуем")
        if META.search(joined) and "экстремистск" not in str(rec.get("notice", "")):
            err.append("упомянута Meta или её сервисы: добавьте в notice пометку об экстремистской организации")
    return err


def load():
    """Все записи и ошибки: ({slug: запись}, [строки ошибок])."""
    categories = read(ROOT / "data/categories.yaml")
    banned = read(ROOT / "data/blocked_domains.yaml")
    recs, errors, names = {}, [], {}
    for path in sorted((ROOT / "data/services").glob("*.y*ml")):
        slug = path.stem
        try:
            rec = read(path)
        except yaml.YAMLError as e:
            errors.append(f"{path.name}: не читается YAML: {e}")
            continue
        errors += [f"{path.name}: {e}" for e in validate(slug, rec, categories, banned)]
        if isinstance(rec, dict):
            key = str(rec.get("name", "")).casefold()
            if key in names:
                errors.append(f"{path.name}: такой сервис уже есть в {names[key]}")
            names[key] = path.name
            recs[slug] = rec
    return recs, errors
