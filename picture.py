import os
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from schedule import DAYS, MONTHS, GROUP

BG, NAVY, INK, GRAY, BLUE = "#eef1f7","#152b4c","#1a293e","#495c74","#28537f"
W = 1280


@lru_cache(None)
def font(size,bold=False):
    folder = Path(os.getenv("WINDIR",r"C:\Windows"))/"Fonts"
    path = folder/("verdanab.ttf" if bold else "verdana.ttf")
    if not path.is_file() or os.getenv("KGK_SERVER")=="1":
        path = Path(__file__).parent/("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    return ImageFont.truetype(str(path),size)


def wrap(text,width,f):
    result = []
    line = ""
    for word in text.split():
        trial = (line+" "+word).strip()
        if f.getlength(trial)<=width:
            line = trial
            continue
        if line:
            result.append(line)
        line = ""
        for char in word:
            if f.getlength(line+char)>width:
                result.append(line)
                line = ""
            line += char
    if line:
        result.append(line)
    return result


NAMES = "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь".split()


def plural(n, forms):
    return forms[2 if 11 <= n%100 <= 14 else 0 if n%10 == 1 else 1 if 2 <= n%10 <= 4 else 2]


def period(plan):
    a,b = min(i.day for i in plan.items),plan.day
    if not plan.exam:
        return f"{b.day} {MONTHS[b.month-1]} {b.year}".upper()
    if a.year != b.year:
        return f"{a:%m.%Y} – {b:%m.%Y}"
    return ((NAMES[a.month-1]+" – " if a.month!=b.month else "")+NAMES[b.month-1]+f" {b.year}").upper()


def render(plan, badge=""):
    ops = []

    def rect(box,color):
        ops.append(lambda d:d.rectangle(box,fill=color))

    def text(x,y,s,size,color=INK,bold=True,right=False,width=None):
        while width and size>16 and font(size,bold).getlength(s)>width:
            size -= 1
        f = font(size,bold)
        ops.append(lambda d:d.text((x,y),s,font=f,fill=color,anchor="rt" if right else "lt"))

    def block(x,y,s,width,size,color,bold):
        for line in wrap(s,width,font(size,bold)):
            text(x,y,line,size,color,bold)
            y += size+8
        return y

    rect((28,28,1252,225),NAVY)
    text(74,71,GROUP,66,"white")
    text(74,156,"Расписание сессии" if plan.exam else "Расписание занятий",36,"#dae6fb")
    text(1166,96,period(plan),27,"#e0eafc",True,True,610)
    if badge:
        text(1166,160,badge,21,"#ccdcf3",True,True,580)
    rect((28,226,1252,294),"#e2eaf6")
    text(74,247,"ДАТА И ВРЕМЯ" if plan.exam else "ПАРА И ВРЕМЯ",21,GRAY)
    text(367,247,"ЭКЗАМЕН" if plan.exam else "ЗАНЯТИЕ",21,GRAY)
    text(979,247,"АУДИТОРИЯ",21,GRAY)

    actual = [i for i in plan.items if i.title]
    y = 295
    for n,i in enumerate(plan.items):
        index = len(ops)
        if plan.exam:
            text(74,y+28,f"{i.day.day} {MONTHS[i.day.month-1]}",33,width=248)
            text(74,y+78,DAYS[i.day.weekday()],26,GRAY,False)
            text(74,y+117,i.start or "—",26,BLUE)
        else:
            text(74,y+31,i.label+" пара" if i.label.isdigit() else i.label,33,width=246)
            interval = (i.start or "—")+("–"+i.end if i.end else "")
            text(74,y+87,interval,26,BLUE,width=247)
        gap = any(t.title for t in plan.items[:n]) and any(t.title for t in plan.items[n+1:])
        title = i.title or ("Окно" if gap else "Нет пары")
        title = title.replace("Основы алгоритмизации и программ-я","Основы алгоритмизации и программирования")
        size = 33
        while size>28 and len(wrap(title,550,font(size,True)))>2:
            size -= 1
        lines = wrap(title,550,font(size,True))
        for j in range(len(lines)-1):
            lead,sep,word = lines[j].rpartition(" ")
            moved = word+" "+lines[j+1]
            if sep and word.lower() in ("и","с","в","по","на","к","из") and font(size,True).getlength(moved)<=550:
                lines[j],lines[j+1] = lead,moved
        step = size+3
        h = max(171 if plan.exam else 144,56+step*len(lines)+(43 if i.teacher else 0))
        teachers = wrap(i.teacher,550,font(26))
        h += max(0,len(teachers)-1)*34
        top = y+26 if len(lines)>1 else y+(h-(size+50 if teachers else size))//2
        for line in lines:
            text(367,top,line,size,INK if i.title else GRAY)
            top += step
        for j,line in enumerate(teachers):
            text(367,y+h-52-(len(teachers)-j-1)*34,line,26,GRAY,False)
        text(979,y+h//2-(45 if i.building else 15),("Ауд. "+i.room) if i.room else "—",32,width=244)
        if i.building:
            text(979,y+h//2+10,"Корпус "+i.building,26,GRAY,False,width=244)
        rect((28,y,1252,y+h-1),"#f3f6fb" if n%2 else "white")
        ops.insert(index,ops.pop())
        for x in (336,950):
            rect((x,y,x+1,y+h-1),"#dce2eb")
        y += h
        rect((28,y-2,1252,y-1),"#dce2eb")

    if plan.note:
        y = block(74,y+25,plan.note,1125,26,BLUE,True)+18
        rect((28,y-2,1252,y-1),"#dce2eb")
    n = len(actual)
    forms = ("экзамен","экзамена","экзаменов") if plan.exam else ("занятие","занятия","занятий")
    summary = f"{n} {plural(n,forms)}  •  время местное"
    if not plan.exam and actual and actual[-1].end:
        summary += "  •  до "+actual[-1].end
    source = "сайт КУМГК" if plan.source=="Сайт КГК" else plan.source
    text(74,y+32,summary,24,GRAY,width=664)
    text(1156,y+32,"Источник: "+source,24,GRAY,True,True,398)
    height = y+109
    if height>8700:
        raise ValueError("Слишком длинная таблица")
    sheet = Image.new("RGB",(W,height),"white")
    draw = ImageDraw.Draw(sheet)
    for op in ops:
        op(draw)
    image = Image.new("RGB",sheet.size,BG)
    mask = Image.new("L",sheet.size)
    ImageDraw.Draw(mask).rounded_rectangle((28,28,1252,height-28),36,fill=255)
    image.paste(sheet,mask=mask)
    stream = BytesIO()
    image.save(stream,format="PNG")
    return stream.getvalue()

