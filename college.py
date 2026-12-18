import re
from lxml import html
from network import fetch
from schedule import clean, dates, tables

SITE = "https://kumgk.ru/raspisanie-zanyatij"
SESSION = SITE+"/raspisanie-sessii"
NAME = "Сайт КГК"


def content(node):
    return clean(" ".join(node.itertext()))


def parse(data, source=NAME, hint=None):
    doc = html.fromstring(data,parser=html.HTMLParser(encoding="utf-8"))
    body = (doc.xpath('//*[@itemprop="articleBody"]') or [doc])[0]
    found = body.xpath("descendant-or-self::table")
    if not found:
        raise ValueError("Нет таблиц")
    for t in found:
        before = t.xpath("preceding-sibling::p[position()<=5]")
        following = t.xpath("following-sibling::p[position()<=5]")
        after = clean(" ".join(content(p) for p in following))
        heading = next((d for p in reversed(before) for d in dates(content(p))
                        if not re.search("приказ",content(p),re.I)),hint)
        note = " ".join(content(p) for p in before+following
                        if re.search(r"внимание|важно|объявлен|собрани|ВПР|классный час",content(p),re.I)
                        and not re.search(r"\d[А-ЯЁ]{2,}-\d\d",content(p).replace("1ИСП-25","")))
        rows = [[content(c) for c in r.xpath('./td|./th')] for r in t.xpath('./tr|./tbody/tr|./thead/tr')]
        yield from tables(rows,source,heading,after,note)


def read(url):
    return list(parse(fetch(url,["kumgk.ru"])))
