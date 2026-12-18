import logging
import re
from datetime import timedelta
import college
import vk
from documents import VK
from schedule import today,dates

log = logging.getLogger("kgk")


def command(message,owner):
    chat = message.get("chat",{})
    if chat.get("type")!="private" or chat.get("id")!=owner or message.get("from",{}).get("id")!=owner:
        return None
    s = message.get("text","").lower().replace("ё","е")
    if re.search(r"\b(?:не|нет|отмена|позавчера|вчера)\b",s):
        return None
    if not re.search(r"\b(?:расписани\w*|расписух\w*|распис|расписон|расп|пары|пар|экзамен\w*|сесси\w*|schedule)\b",s):
        return None
    if not re.search(r"\b(?:пришли|пришлите|скинь\w*|кинь\w*|проверь\w*|отправ\w*|дай|покажи\w*|есть|вылож\w*|опубликуй\w*|перешли|хочу|нужно)\b",s) and not re.fullmatch(r"\s*/?(расписание|расп|пары|экзамены|сессия|schedule)(?: на)?(?: сегодня| завтра| послезавтра)?[.!? ]*",s):
        return None
    if re.search(r"\b(?:не надо|как|почему|зачем|когда)\b",s):
        return None
    target = next(dates(s),None)
    if not target and re.search(r"\d{1,2}[./]\d{1,2}",s):
        return None
    for word,n in [("послезавтра",2),("завтра",1),("сегодня",0)]:
        if re.search(r"\b"+word+r"\b",s):
            target = today()+timedelta(days=n)
            break
    return target,bool(re.search("экзамен|сесси",s))


def gather(cfg):
    plans,errors,failed = [],[],[]
    sessions = cfg.get("SESSION_ENABLED","1")=="1"
    urls = [college.SITE]+([college.SESSION] if sessions else [])
    for url in urls:
        try:
            result = college.read(url)
            log.info("КГК %s, найдено %d", "занятия" if url==college.SITE else "сессия",len(result))
            plans.extend(result)
        except Exception as e:
            failed.append("занятия КГК" if url==college.SITE else "сессия КГК")
            log.warning("КГК %s",type(e).__name__)
    try:
        result,errors = vk.read(today(),cfg.get("VK_MOBILE")=="1")
        plans.extend(result)
        log.info("ВК, найдено %d, ошибок файлов %d",len(result),len(errors))
    except Exception as e:
        failed.append("ВК")
        log.warning("ВК %s",type(e).__name__)
    if len(failed)==len(urls)+1:
        errors.append("Источники расписания недоступны.")
    return [p for p in plans if sessions or not p.exam],errors,failed


def choose(plans,target=None,exam_only=False):
    candidates = [p for p in plans if p.day>=today() and (not exam_only or p.exam)
                  and (not target or (target>=today() and any(i.day==target for i in p.items)))]
    return max(candidates,key=lambda p:(target or p.day,p.source==VK,not p.exam),default=None)
