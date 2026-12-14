#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Генератор страниц расписания для GitHub Pages.
Группы: СА-09-25 (2 курс) и СА-11-26 (1 курс), Политехнический колледж СахГУ.

Запуск: python update_schedule.py
При любой ошибке (сайт недоступен, структура изменилась) существующие
HTML-страницы НЕ трогаются — сайт остаётся рабочим, а Actions покажет ошибку.
"""

import re
import sys
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timezone, timedelta
from html import escape
from bs4 import BeautifulSoup

# ======================= НАСТРОЙКИ =======================
MAIN_URL = "https://sakhgu.ru/studentam/raspisaniye/"
GROUPS = {
    "СА-09-25": {"file": "sa_09_25.html", "course": "2 курс"},
    "СА-11-26": {"file": "sa_11_26.html", "course": "1 курс"},
}
TIMEOUT = 25          # секунд на запрос
RETRIES = 3           # попыток на каждый запрос
TZ = timezone(timedelta(hours=11))   # Южно-Сахалинск (UTC+11)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
WEEKDAYS = ("ПОНЕДЕЛЬНИК", "ВТОРНИК", "СРЕДА", "ЧЕТВЕРГ", "ПЯТНИЦА",
            "СУББОТА", "ВОСКРЕСЕНЬЕ")

# ======================= СТИЛЬ СТРАНИЦ =======================
CSS = """
:root{--bg:#04070a;--panel:#0a1410;--accent:#00ff9d;--dim:#7dffb8;
      --text:#c9f7dd;--line:#123d2b}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--text);
     font-family:'Courier New',Courier,monospace;min-height:100vh;
     padding:24px;position:relative}
body::after{content:"";position:fixed;inset:0;pointer-events:none;
     background:repeating-linear-gradient(0deg,rgba(0,255,157,.03) 0 1px,
     transparent 1px 3px)}
.wrap{max-width:1100px;margin:0 auto;position:relative;z-index:1}
.topbar{display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;
     border:1px solid var(--line);padding:10px 16px;
     background:rgba(0,255,157,.04);font-size:13px;letter-spacing:1px}
.topbar .dot{color:var(--accent);animation:blink 1.2s infinite}
h1{color:var(--accent);text-shadow:0 0 12px rgba(0,255,157,.6);
     margin:28px 0 8px;font-size:26px;text-align:center}
.sub{color:var(--dim);margin-bottom:32px;text-align:center}
.cursor::after{content:"\\25AE";animation:blink 1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
.btnrow{display:flex;gap:20px;flex-wrap:wrap;justify-content:center;
     margin:10px 0 20px}
.btn{display:block;padding:22px 28px;border:1px solid var(--accent);
     color:var(--accent);text-decoration:none;font-size:20px;
     letter-spacing:2px;text-align:center;min-width:260px;
     background:linear-gradient(180deg,rgba(0,255,157,.08),
     rgba(0,255,157,.02));transition:.2s}
.btn small{display:block;color:var(--dim);font-size:12px;margin-top:6px;
     letter-spacing:1px}
.btn:hover{background:var(--accent);color:#02120a;
     box-shadow:0 0 24px rgba(0,255,157,.5)}
.card{border:1px solid var(--line);background:var(--panel);padding:20px;
     margin-top:24px;overflow-x:auto}
.sched{width:100%;border-collapse:collapse;font-size:14px}
.sched td,.sched th{border:1px solid var(--line);padding:8px 10px;
     text-align:center;vertical-align:middle}
.sched th{background:rgba(0,255,157,.08);color:var(--accent)}
.sched tr:hover td{background:rgba(0,255,157,.05)}
.plaque{display:inline-block;border:1px solid var(--accent);color:var(--accent);
     padding:8px 18px;letter-spacing:2px;font-size:14px;margin:6px auto 4px;
     background:rgba(0,255,157,.05)}
.plaquebox{text-align:center}
.note{color:var(--dim);margin:10px 0 4px;text-align:center}
.back{display:inline-block;margin-top:24px;color:var(--accent);
     border:1px solid var(--accent);padding:10px 18px;
     text-decoration:none;letter-spacing:2px}
.back:hover{background:var(--accent);color:#02120a}
.meta{color:var(--dim);font-size:12px;margin-top:20px;text-align:center}
.err{border:1px solid #ff5555;color:#ff8080;padding:16px;
     background:rgba(255,85,85,.06);margin-top:24px}
"""

TOPBAR = ('<div class="topbar">'
          '<span>SAKHGU // POLYTECH // SCHEDULE TERMINAL</span>'
          '<span><span class="dot">&#9679;</span> SYSTEM ONLINE</span></div>')

# ======================= СЕТЬ =======================
def fetch(url):
    """Скачивает страницу с ретраями и определением кодировки."""
    import time
    last_err = None
    for attempt in range(1, RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept-Language": "ru,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
            m = re.search(r"charset=([\w-]+)", ctype, re.I)
            enc = m.group(1) if m else "utf-8"
            if enc.lower() not in ("utf-8", "utf8"):
                head = raw[:4096].decode("ascii", errors="ignore").lower()
                m2 = re.search(r'charset=["\']?([\w-]+)', head)
                if m2:
                    enc = m2.group(1)
            try:
                return raw.decode(enc, errors="replace")
            except LookupError:
                return raw.decode("utf-8", errors="replace")
        except Exception as e:
            last_err = e
            if attempt < RETRIES:
                time.sleep(3 * attempt)
    raise RuntimeError(f"не удалось скачать {url}: {last_err}")

# ======================= ПОИСК ГРУПП =======================
def norm(s):
    """Убираем точки, дефисы и пробелы: СА-11.26 == СА-11-26 == СА 11 26."""
    return re.sub(r"[\s.\-–—/]+", "", (s or "").upper())

def group_url(main_html, group):
    """Находит ссылку на страницу группы на главной странице расписания."""
    soup = BeautifulSoup(main_html, "html.parser")
    target = norm(group)
    exact, partial = [], []
    for el in soup.find_all(["option", "a"]):
        text = el.get_text(" ", strip=True)
        if not text:
            continue
        n = norm(text)
        if target == n:
            exact.append(el)
        elif target in n:
            partial.append(el)
    cands = exact or partial
    if not cands:
        return None
    el = min(cands, key=lambda e: len(e.get_text(strip=True)))
    if el.name == "option":
        val = el.get("value") or el.get_text(strip=True)
        sep = "&" if "?" in MAIN_URL else "?"
        return f"{MAIN_URL}{sep}group={urllib.parse.quote(str(val))}"
    return urllib.parse.urljoin(MAIN_URL, el["href"])

# ======================= ПАРСИНГ ТАБЛИЦ =======================
def pick_schedule_table(soup):
    """Выбирает ту таблицу, где упоминается большинство дней недели."""
    best, best_hits = None, 0
    for t in soup.find_all("table"):
        text = t.get_text(" ", strip=True).upper()
        hits = sum(d in text for d in WEEKDAYS)
        if hits > best_hits:
            best, best_hits = t, hits
    return best if best_hits >= 3 else None

def grid_from_table(table):
    """Разбирает таблицу с rowspan/colspan в сетку + карту объединений."""
    rows = table.find_all("tr")
    occupied, starts = {}, {}
    for r, tr in enumerate(rows):
        c = 0
        for cell in tr.find_all(["td", "th"]):
            while occupied.get((r, c)):
                c += 1
            rs = max(1, int(cell.get("rowspan") or 1))
            cs = max(1, int(cell.get("colspan") or 1))
            txt = re.sub(r"\s+", " ", cell.get_text(" ", strip=True))
            starts[(r, c)] = (rs, cs, txt)
            for dr in range(rs):
                for dc in range(cs):
                    occupied[(r + dr, c + dc)] = True
    nrows = len(rows)
    ncols = max((cc for _, cc in occupied), default=-1) + 1
    return starts, occupied, nrows, ncols

def render_table(starts, occupied, nrows, ncols):
    """Собирает таблицу обратно в HTML, сохраняя объединённые ячейки."""
    out = ['<table class="sched">']
    for r in range(nrows):
        out.append("<tr>")
        c = 0
        while c < ncols:
            if (r, c) in starts:
                rs, cs, txt = starts[(r, c)]
                attrs = ""
                if rs > 1:
                    attrs += f' rowspan="{rs}"'
                if cs > 1:
                    attrs += f' colspan="{cs}"'
                out.append(f"<td{attrs}>{escape(txt)}</td>")
                c += cs
            elif (r, c) in occupied:
                c += 1          # покрыто объединением — не выводим
            else:
                out.append("<td></td>")
                c += 1
        out.append("</tr>")
    out.append("</table>")
    return "\n".join(out)

def week_label(page_text):
    """Ищем по основе слова: ловит и 'знаменателю', и 'знаменатель'."""
    t = page_text.lower()
    if "знаменател" in t:
        return "ПО ЗНАМЕНАТЕЛЮ"
    if "числител" in t:
        return "ПО ЧИСЛИТЕЛЮ"
    return None

# ======================= ГЕНЕРАЦИЯ СТРАНИЦ =======================
def stamp():
    return datetime.now(TZ).strftime("%d.%m.%Y %H:%M") + " (UTC+11)"

def page_index():
    buttons = "\n".join(
        f'    <a class="btn" href="{cfg["file"]}">{escape(g)}'
        f'<small>{cfg["course"].upper()} &middot; политехнический колледж</small></a>'
        for g, cfg in GROUPS.items())
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Интерактивное расписание — Политехнический колледж СахГУ</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  {TOPBAR}
  <h1 class="cursor">Привет! Это интерактивное расписание</h1>
  <p class="sub">// выбери свою группу, чтобы открыть расписание на неделю</p>
  <div class="btnrow">
{buttons}
  </div>
  <p class="meta">данные: sakhgu.ru &middot; обновлено: {stamp()}</p>
</div>
</body>
</html>
"""

def page_group(group, cfg, table_html, week):
    plaque = (f'<div class="plaquebox"><span class="plaque">{week}</span></div>'
              if week else "")
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(group)} — расписание</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  {TOPBAR}
  <h1>{escape(group)} &middot; {cfg["course"]}</h1>
  <p class="sub">// расписание на неделю (пн–сб), как на сайте СахГУ</p>
  {plaque}
  <div class="card">
{table_html}
  </div>
  <p class="meta">данные: sakhgu.ru &middot; обновлено: {stamp()}</p>
  <a class="back" href="index.html">&larr; НА ГЛАВНУЮ</a>
</div>
</body>
</html>
"""

# ======================= MAIN =======================
def main():
    try:
        main_html = fetch(MAIN_URL)
        generated = []
        for group, cfg in GROUPS.items():
            url = group_url(main_html, group)
            if not url:
                raise RuntimeError(f"группа {group} не найдена на главной странице")
            page = fetch(url)
            soup = BeautifulSoup(page, "html.parser")
            table = pick_schedule_table(soup)
            if table is None:
                raise RuntimeError(f"таблица расписания не найдена для {group}")
            starts, occupied, nrows, ncols = grid_from_table(table)
            table_html = render_table(starts, occupied, nrows, ncols)
            week = week_label(page)
            with open(cfg["file"], "w", encoding="utf-8") as f:
                f.write(page_group(group, cfg, table_html, week))
            generated.append((group, url, len(table_html)))
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(page_index())
    except Exception as e:
        print(f"[FAIL] {e}", file=sys.stderr)
        sys.exit(1)   # сайт не тронут, Actions покажет ошибку
    for g, url, size in generated:
        print(f"[OK] {g} -> {url} (таблица {size} байт)")
    print("[OK] index.html")

if __name__ == "__main__":
    main()
