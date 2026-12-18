import sqlite3
from pathlib import Path
from documents import VK
from baseline import PREVIOUS_SESSION


class History:
    def __init__(self,path="data/history.sqlite"):
        Path(path).parent.mkdir(exist_ok=True,parents=True)
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS sent(
          id INTEGER PRIMARY KEY, day TEXT, exam INTEGER, digest TEXT, source TEXT,
          message INTEGER, sent_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def needed(self,p,explicit=False):
        row = self.db.execute("""SELECT digest,source FROM sent WHERE day=? AND exam=?
                               ORDER BY id DESC LIMIT 1""",(p.day.isoformat(),p.exam)).fetchone()
        if row:
            return row[0]!=p.digest and not (row[1]==VK and p.source!=VK)
        if p.exam and p.digest==PREVIOUS_SESSION:
            return False
        last = self.db.execute("SELECT max(day) FROM sent WHERE exam=?",(p.exam,)).fetchone()[0]
        return explicit or not last or p.day.isoformat()>=last

    def save(self,p,message):
        with self.db:
            self.db.execute("INSERT INTO sent(day,exam,digest,source,message) VALUES (?,?,?,?,?)",
                            (p.day.isoformat(),p.exam,p.digest,p.source,message))
