import hashlib
import json
import re
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta, timezone

GROUP = "1ИСП-25"
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
DAYS = "понедельник вторник среда четверг пятница суббота воскресенье".split()
DATE = re.compile(r"(?<!\d)(\d{1,2})(?:\s+("+"|".join(MONTHS)+r")\s+|[./](\d{1,2})[./])(\d{4}|\d{2})(?!\d)", re.I)
CLOCK = re.compile(r"(?<!\d)([01]?\d|2[0-3])\s*[.:]\s*([0-5]\d)(?!\d)")
EMPTY = re.compile(r"[-—–_.\s]*|нет(?: пары| занятий)?|окно", re.I)


def today():
    return datetime.now(timezone(timedelta(hours=5))).date()


def clean(s):
    return " ".join((s or "").replace("\xad", "").split())


def is_group(s):
    return re.sub(r"\s+", "", s.upper()).translate(str.maketrans("–—‑−", "----")) == GROUP


def dates(s):
    for d, name, m, y in DATE.findall(clean(s).lower()):
        try:
            yield date(int(y) + (2000 if len(y)==2 else 0),
                       MONTHS.index(name)+1 if name else int(m), int(d))
        except ValueError:
            continue


def clocks(s):
    return [f"{int(h):02}:{m}" for h,m in CLOCK.findall(s)]


@dataclass(frozen=True)
class Item:
    day: date
    label: str
    start: str = ""
    end: str = ""
    title: str = ""
    teacher: str = ""
    room: str = ""
    building: str = ""


@dataclass(frozen=True)
class Plan:
    items: tuple
    source: str
    exam: bool = False
    note: str = ""

    @property
    def day(self):
        return max(i.day for i in self.items)

    @property
    def digest(self):
        data = [self.exam, [asdict(i) for i in self.items], self.note]
        raw = json.dumps(data, ensure_ascii=False, default=str).casefold()
        return hashlib.sha256(re.sub(r"\s+", "", raw).encode()).hexdigest()

    @property
    def caption(self):
        if self.exam:
            return f"Расписание сессии {GROUP}"
        return f"Расписание {GROUP} на {self.day:%d.%m.%Y}, {DAYS[self.day.weekday()]}"


def lesson(day, label, value, times=(), exam=False):
    s = clean(value)
    start = times[0] if times else ""
    end = times[-1] if len(times)>1 else ""
    if EMPTY.fullmatch(s):
        return Item(day,label,start,end)
    if exam:
        explicit = re.match(r"^(?:в\s*)?([0-2]?\d[:.]\d\d)(?!\d)\s+",s,re.I)
        if explicit and clocks(explicit[1]):
            start = clocks(explicit[1])[0]
            s = s[explicit.end():]
    room, building = "", ""
    # Несколько подгрупп оставляем целиком, чтобы не перепутать кабинеты.
    loc = re.search(r"(?:(?:ауд(?:итория)?|каб(?:инет)?)\.?\s*№?\s*(\d+[а-яa-z]?)\s*)?(?:кор(?:п(?:ус)?)?\.?\s*№?\s*(\d+))?\.?$",s,re.I)
    if loc and any(loc.groups()) and not re.search(r"ауд\.|каб\.|корп?\.",s[:loc.start()],re.I):
        room,building = (v or "" for v in loc.groups())
        s = s[:loc.start()].strip()
    teacher = ""
    m = re.search(r"([А-ЯЁ][а-яё-]+\s*[А-ЯЁ]\.\s*[А-ЯЁ]\.?)$",s)
    if m:
        teacher,s = m[1],s[:m.start()].strip()
    if not s:
        raise ValueError("Нет названия занятия")
    return Item(day,label,start,end,s,teacher,room,building)


def tables(rows, source, hint=None, after="", note=""):
    """Строки таблиц КГК. Новые заголовки внутри таблицы заменяют прежние."""
    columns, times, exams = {}, {}, {}
    day = hint
    starts = re.search(r"начало экзамен[аов]*\s*[:–-]?\s*(\d{1,2}[.:]\d\d)",after,re.I)
    for row in rows:
        row = [clean(c) for c in row]
        if not any(row):
            continue
        nonempty = list(dict.fromkeys(filter(None,row)))
        if len(nonempty)==1 and (ds:=list(dates(nonempty[0]))):
            day = ds[0]
            continue
        if row[0].lower()=="группа" and any(list(dates(c)) for c in row[1:]):
            exams = {j:d for j,c in enumerate(row) for d in dates(c)}
            columns = {}
            continue
        pairs = {}
        for j,c in enumerate(row):
            m = re.match(r"^(\d+)\s*пар[аы]?\b",c,re.I)
            if m:
                pairs[j] = m[1]
            elif re.match(r"^кл(?:ассный)?\.?\s*час",c,re.I):
                pairs[j] = "Кл. час"
        if pairs and any(v.isdigit() for v in pairs.values()) and not re.search(r"\d",row[0]):
            columns,exams = pairs,{}
            times = {j:clocks(row[j]) for j in pairs}
            continue
        if columns and (row[0].lower().startswith("время") or
                        (not row[0] and any(clocks(c) for c in row))):
            times = {j:clocks(c) for j,c in enumerate(row)}
            continue
        if not is_group(row[0]):
            continue
        if not (columns or exams) or max(columns or exams)>=len(row):
            raise ValueError("Неполная таблица")
        if exams:
            items = [lesson(d,"Экзамен",row[j],clocks(starts[1]) if starts else (),True)
                     for j,d in exams.items() if not EMPTY.fullmatch(row[j])]
            if items:
                extra = row[-1] if len(row)-1>max(exams) else ""
                yield Plan(tuple(sorted(items,key=lambda i:i.day)),source,True,clean(extra+" "+note))
        elif day:
            slots = []
            notices = []
            for j,label in columns.items():
                if label=="Кл. час":
                    if EMPTY.fullmatch(row[j]):
                        continue
                    if any(d!=day for d in dates(row[j])):
                        notices.append(row[j])
                        continue
                slots.append(lesson(day,label,row[j],times.get(j,())))
            items = tuple(slots)
            extra = " ".join(c for j,c in enumerate(row) if j and j not in columns and not EMPTY.fullmatch(c))
            if items and (any(i.title for i in items) or any(row[j] for j in columns) or extra):
                yield Plan(items,source,False,clean(" ".join([extra,note,*notices])))
        else:
            raise ValueError("Нет даты")

