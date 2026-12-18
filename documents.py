from io import BytesIO
import re
import struct
from zipfile import ZipFile
from schedule import clean, dates, tables
from college import parse

VK = "ВКонтакте"


def binary_doc(data):
    """Word 97–2003, основной текст по таблице фрагментов CLX, без запуска Word."""
    import olefile
    with olefile.OleFileIO(BytesIO(data)) as ole:
        word = ole.openstream("WordDocument").read()
        flags = struct.unpack_from("<H",word,10)[0]
        if flags & 0x100:
            raise ValueError("Защищённый DOC")
        table = ole.openstream("1Table" if flags & 512 else "0Table").read()
        offset,size = struct.unpack_from("<II",word,418)
        clx = table[offset:offset+size]
        pos = 0
        while clx[pos]==1:
            pos += 3+struct.unpack_from("<H",clx,pos+1)[0]
        if clx[pos]!=2:
            raise ValueError("Нет таблицы фрагментов")
        size = struct.unpack_from("<I",clx,pos+1)[0]
        buf = clx[pos+5:pos+5+size]
        count = (len(buf)-4)//12
        if not 0<count<100000:
            raise ValueError("Повреждённый DOC")
        cp = struct.unpack_from(f"<{count+1}I",buf)
        chunks = []
        if cp[-1]>10_000_000 or any(b<a for a,b in zip(cp,cp[1:])):
            raise ValueError("Неверная длина")
        for i in range(count):
            fc = struct.unpack_from("<I",buf,4*(count+1)+8*i+2)[0]
            compressed = fc & 0x40000000
            start = (fc & 0x3fffffff)//(2 if compressed else 1)
            length = (cp[i+1]-cp[i])*(1 if compressed else 2)
            chunks.append(word[start:start+length].decode("cp1251" if compressed else "utf-16le","replace"))
        return "".join(chunks)


def extract(data, hint=None):
    stream = BytesIO(data)
    blocks = []
    if data.startswith(b"PK"):
        from docx import Document
        from docx.table import Table
        with ZipFile(stream) as z:
            if sum(i.file_size for i in z.infolist())>50_000_000:
                raise ValueError("Большой архив")
        doc = Document(stream)
        parts = list(doc.iter_inner_content())
        for i,part in enumerate(parts):
            if isinstance(part,Table):
                rows = [[c.text for c in r.cells] for r in part.rows]
                before = " ".join(getattr(p,"text","") for p in parts[max(0,i-5):i])
                after = " ".join(getattr(p,"text","") for p in parts[i+1:i+6])
                blocks.append((rows,before,after))
    elif data.startswith(b"%PDF"):
        import pdfplumber
        with pdfplumber.open(stream) as pdf:
            for page in pdf.pages:
                for t in page.find_tables():
                    above = page.crop((0,0,page.width,t.bbox[1])).extract_text() if t.bbox[1]>0 else ""
                    blocks.append((t.extract(),above,page.extract_text()))
    elif data.startswith(b"\xd0\xcf\x11\xe0"):
        raw = binary_doc(data)
        # Двойной знак также бывает у пустой ячейки. Разделяем только перед началом строки.
        header = re.search(r"(?:\x07|\r)(?:\s*1\s*пара|\s*группа\s*\x07)",raw,re.I)
        if header:
            tail = raw[header.start():]
            if tail.startswith("\r"):
                tail = tail[1:]
            if tail.startswith("\x07") and tail[1:].lstrip().lower().startswith("группа"):
                tail = tail[1:]
            rows = re.split(r"\x07\x07(?=\s*(?:время|группа|\d+\s*[А-ЯЁ]{2,}\s*[-–]|\d{1,2}[. ]|начало|$))",tail,flags=re.I)
            rows = [r.split("\x07") for r in rows]
            blocks.append((rows,raw[:header.start()],raw.rsplit("\x07",1)[-1]))
    elif b"<table" in data[:100000].lower():
        return list(parse(data,VK,hint))
    if not blocks:
        raise ValueError("Нет читаемых таблиц")
    plans = []
    for rows,before,after in blocks:
        ds = list(dates(before))
        note = " ".join(clean(x) for x in after.splitlines() if re.match(r"\s*(важно|внимание|объявление)",x,re.I))
        plans.extend(tables(rows,VK,ds[-1] if ds else hint,clean(after),note))
    return plans
