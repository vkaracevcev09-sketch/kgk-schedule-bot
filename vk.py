import json
import re
from urllib.parse import urljoin
import requests
from lxml import html
from network import fetch
from schedule import dates,clean
from documents import extract

MOBILE = "https://m.vk.ru/topic-70238888_40393105"
DESKTOP = "https://vk.ru/topic-70238888_40393105?offset=0"
DOMAINS = ["vk.ru","vk.com","vkuser.net","userapi.com","vk-cdn.net","vkuseraudio.net"]


def attachments(data,url):
    raw = data.decode("utf8","replace")
    found = {}
    for match in re.finditer(r'\{\s*"method"\s*:\s*"board.getComments"',raw):
        obj = json.JSONDecoder().raw_decode(raw[match.start():])[0]
        req = obj["request"]
        if str(req["group_id"])!="70238888" or str(req["topic_id"])!="40393105":
            continue
        for post in obj["response"]["items"]:
            for a in post.get("attachments",[]):
                d = a.get("doc",{})
                if d.get("ext","").lower() in ("doc","docx","pdf") and not d.get("is_unsafe"):
                    found[d["url"]] = (d["title"],post["date"])
    if not found:
        for a in html.fromstring(raw).xpath("//a[@href]"):
            title = clean(a.text_content() or a.get("title",""))
            if re.search(r"\.(?:docx?|pdf)\b",title,re.I):
                found[urljoin(url,a.get("href"))] = (title,0)
    return sorted(((stamp,title,link) for link,(title,stamp) in found.items()),reverse=True)


def download(url):
    data = fetch(url,DOMAINS)
    if data.lstrip().startswith(b"<") and b"<table" not in data.lower():
        doc = html.fromstring(data)
        for a in doc.xpath("//a[@href]"):
            if a.get("download") is not None or re.search("скачать|download",a.text_content(),re.I):
                return fetch(urljoin(url,a.get("href")),DOMAINS)
    return data


def read(since, mobile=False):
    url = MOBILE if mobile else DESKTOP
    try:
        page = fetch(url,DOMAINS)
    except (requests.Timeout,requests.ConnectionError):
        url = DESKTOP if mobile else MOBILE
        page = fetch(url,DOMAINS)
    links = attachments(page,url)
    if not links:
        raise ValueError("ВК не показал тему")
    plans,errors = [],[]
    for _,title,link in links:
        hint = next(dates(title),None)
        if hint and hint<since and not re.search(r"сесси|экзам|\d+\s*[-–]\s*\d+[.]",title,re.I):
            continue
        try:
            plans.extend(extract(download(link),hint))
        except Exception:
            errors.append("Не удалось прочитать документ ВК"+(f" на {hint:%d.%m.%Y}" if hint else "")+".")
    return plans,errors
