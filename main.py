"""Один процесс. Таймер отсчитывается от начала проверки."""

import os
import sys
import time
import logging
from pathlib import Path
from config import BASE,config
from cloud import tick
from log_config import setup

INTERVAL = 600


def poll(run=tick, clock=time.monotonic, sleep=time.sleep):
    due = clock()
    while True:
        try:
            run(True)
        except Exception as exc:
            logging.getLogger("kgk").error("Ошибка цикла: %s",type(exc).__name__)
        due += INTERVAL
        while due < clock():
            due += INTERVAL
        sleep(max(0,due-clock()))


def main():
    import fcntl
    os.chdir(BASE)
    os.umask(0o077)
    os.environ["KGK_SERVER"]="1"
    log = setup()
    cfg=config()
    with Path("data/cloud.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("Уже работает один экземпляр")
        if "--check" in sys.argv or os.getenv("CHECK_ONLY")=="1":
            sys.exit(tick(False))
        from bot import Telegram
        from config import GROUP_ID
        try:
            api=Telegram(cfg["BOT_TOKEN"])
            me=api.call("getMe")
            member=api.call("getChatMember",chat_id=GROUP_ID,user_id=me["id"])
            log.info("Telegram @%s, статус в группе: %s",me["username"],member["status"])
        except Exception as exc:
            log.warning("Не удалось проверить Telegram: %s",type(exc).__name__)
        log.info("Автоматический режим, интервал 600 секунд")
        poll()


if __name__=="__main__":
    main()

