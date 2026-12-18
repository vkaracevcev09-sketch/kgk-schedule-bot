"""Один запуск планировщика. Обработка без отправки по умолчанию."""
import logging
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from bot import Telegram
from config import BASE, GROUP_ID, config
from documents import VK
from history import History
from log_config import setup
from picture import render
from service import command, gather, choose

log = logging.getLogger("kgk")
LOCAL = timezone(timedelta(hours=5))


def automatic(plans, now):
    # Отдельная проверка каждого учебного дня и полной таблицы сессии.
    by_day = {}
    for p in plans:
        if p.day < now.date():
            continue
        if p.day == now.date():
            active = [i for i in p.items if i.title and i.day == p.day]
            finish = (active[-1].start if p.exam else active[-1].end) if active else ""
            if finish and finish <= now.strftime("%H:%M"):
                continue
        key = (p.day,p.exam)
        if key not in by_day or (p.source == VK and by_day[key].source != VK):
            by_day[key] = p
    return [by_day[key] for key in sorted(by_day)]


def publish(api, db, plans, live, explicit=False):
    db.db.execute("CREATE TABLE IF NOT EXISTS pending(digest TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP)")
    for p in plans:
        if not db.needed(p,explicit):
            continue
        image = render(p)
        if not live:
            log.info("Предпросмотр %s, PNG %d байт",p.caption,len(image))
            continue
        # При обрыве связи после sendPhoto результат неизвестен. Исключаем повтор.
        with db.db:
            inserted = db.db.execute("INSERT OR IGNORE INTO pending(digest) VALUES (?)",(p.digest,))
        if not inserted.rowcount:
            log.warning("Требуется сверить отправку за %s",p.day)
            continue
        try:
            message = api.photo(p)
        except RuntimeError as err:
            if str(err) == "Telegram":
                with db.db:
                    db.db.execute("DELETE FROM pending WHERE digest=?",(p.digest,))
            raise
        db.save(p,message)
        with db.db:
            db.db.execute("DELETE FROM pending WHERE digest=?",(p.digest,))
        log.info("Telegram подтвердил отправку %s, сообщение %s",p.day,message)


def tick(live):
    cfg = config()
    if int(cfg.get("GROUP_CHAT_ID") or 0) != GROUP_ID or not cfg.get("BOT_TOKEN"):
        raise ValueError("Проверьте .env")
    owner = int(cfg.get("OWNER_ID") or 0)
    api = Telegram(cfg["BOT_TOKEN"])
    db = History()
    db.db.execute("CREATE TABLE IF NOT EXISTS status(name TEXT PRIMARY KEY, value INTEGER)")
    def get(key):
        row = db.db.execute("SELECT value FROM status WHERE name=?",(key,)).fetchone()
        return row[0] if row else 0
    def put(key,value):
        with db.db:
            db.db.execute("INSERT OR REPLACE INTO status VALUES (?,?)",(key,value))
    def warn(msg):
        if live and owner and time.time()-get("alert")>21600:
            api.call("sendMessage",chat_id=owner,text=msg)
            put("alert",int(time.time()))
    try:
        if not live:
            user = api.call("getMe")
            group = api.call("getChat",chat_id=GROUP_ID)
            member = api.call("getChatMember",chat_id=GROUP_ID,user_id=user["id"])
            log.info("Бот @%s, группа %s, статус %s",user["username"],group["title"],member["status"])
            if member["status"] in ("left","kicked"):
                raise ValueError("Нет доступа к группе")
        plans,errors,failed = gather(cfg)
        if failed:
            log.warning("Не ответили: %s",", ".join(failed))
        if errors:
            log.warning("Ошибок источников: %s",len(errors))
        selected = automatic(plans,datetime.now(LOCAL))
        if not live:
            for p in plans:
                render(p)
                state = "новое" if db.needed(p) else "уже отправлено"
                log.info("%s: %s",p.caption,state if p in selected else "пропущено по дате или приоритету")
        publish(api,db,selected,live)
        if errors:
            warn(errors[0])
        if live and owner:
            for update in api.call("getUpdates",timeout=0,offset=get("offset"),allowed_updates='["message"]'):
                msg = update.get("message",{})
                intent = command(msg,owner)
                if intent and time.time()-msg.get("date",0)<1200:
                    p = choose(plans,*intent)
                    if p:
                        publish(api,db,[p],True,bool(intent[0]))
                put("offset",update["update_id"]+1)
        if live:
            put("last_check",int(time.time()))
        log.info("Проверка завершена. Отправка %s", "разрешена" if live else "отключена")
        return 1 if errors and not plans else 0
    except Exception as exc:
        log.error("Ошибка проверки: %s",type(exc).__name__)
        try:
            warn("Ошибка расписания. Проверьте журнал и последние сообщения группы.")
        except Exception:
            pass
        return 1
    finally:
        db.db.close()


if __name__=="__main__":
    os.chdir(BASE)
    os.umask(0o077)
    os.environ["KGK_SERVER"]="1"
    setup()
    live = sys.argv[1:]==["--send"]
    if live:
        import fcntl
        lock = Path("data/cloud.lock").open("a")
        try:
            fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit(0)
    sys.exit(tick(live))
