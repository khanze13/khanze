# -*- coding: utf-8 -*-
"""
update_schedule.py — обновляет расписание групп, скачивая его с sakhgu.ru.

Логика:
  1. Качает страницу расписания СахГУ с повторами (сайт иногда отдаёт 502).
  2. Ищет в выпадающем списке ID нужных групп по названиям из GROUPS.
  3. Качает страницу каждой группы (?group=ID) и вытаскивает оттуда таблицы.
  4. Собирает готовые HTML-страницы в дизайне сайта и записывает их.
Если сайт недоступен или группу не нашли — старые страницы остаются,
скрипт завершается успешно (exit 0), чтобы Actions не падал.
"""

import re
import sys
import time
import traceback
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError

BASE_URL = "https://sakhgu.ru/studentam/raspisaniye/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

# --- НАСТРОЙКИ ГРУПП -------------------------------------------------------
# aliases: под какими названиями группа может числиться на сайте СахГУ.
# Если ни один алиас не найдётся — скрипт напечатает в лог весь список групп
# (строки [DIAG]), и мы подставим точное название сюда.
GROUPS = [
    dict(
        title="СА-09-25",
        course="2 курс",
        aliases=["СнТ-09-25", "СнТ-09-25-А", "СА-09-25"],
        out="sa_09_25.html",
    ),
    dict(
        title="СА-11-26",
        course="1 курс",
        aliases=["СнТ-11-26", "СнТ-09-26", "СА-11-26"],
        out="sa_11_26.html",
    ),
]

TZ = timezone(timedelta(hours=11))  # Южно-Сахалинск, UTC+11


def download(url, attempts=5, pause=120):
    """Скачивает URL с повторами. Возвращает текст страницы или None."""
    last_err = None
    for i in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                return decode(r.read())
        except (HTTPError, URLError, TimeoutError, OSError) as e:
            last_err = e
            print(f"[WARN] попытка {i}/{attempts} не удалась: {e}; жду {pause} сек")
            time.sleep(pause)
    print(f"[FAIL] не удалось скачать {url} ({last_err}) — оставляю прежнее расписание")
    return None


def decode(data):
    for enc in ("utf-8", "cp1251"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


def list_options(html):
    """Все пункты выпадающих списков: [(value, название)]."""
    out = []
    for m in re.finditer(
        r"<option[^>]*value=[\"']([^\"']*)[\"'][^>]*>(.*?)</option>",
        html, re.S | re.I,
    ):
        name = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        out.append((m.group(1).strip(), name))
    return out


def find_group(option_list, aliases):
    for value, name in option_list:
        for alias in aliases:
            if alias.lower() in name.lower():
                return value, name
    return None, None


def extract_tables(html):
    """Вытаскивает крупные таблицы (служебные мелкие отсеивает)."""
    tables = re.findall(r"<table\b.*?</table>", html, re.S | re.I)
    return [t for t in tables if len(t) > 500]


def build_page(title, course, tables):
    now = datetime.now(TZ).strftime("%d.%m.%Y %H:%M (UTC+11)")
    body_tables = ""
    for n, t in enumerate(tables, 1):
        t = re.sub(r"<table", '<table class="sched"', t, count=1)
        caption = (
            f'<div class="plaquebox"><span class="plaque">ТАБЛИЦА {n}</span></div>'
            if len(tables) > 1 else ""
        )
        body_tables += f'{caption}<div class="card">\n{t}\n</div>'
    html = PAGE_TEMPLATE
    html = html.replace("%TITLE%", title)
    html = html.replace("%COURSE%", course)
    html = html.replace("%UPDATED%", now)
    html = html.replace("%TABLES%", body_tables or "<p>Таблица не найдена</p>")
    return html


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%TITLE% — расписание</title>
<style>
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
@keyframes blink{50%{opacity:0}}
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
.back{display:inline-block;margin-top:24px;color:var(--accent);
     border:1px solid var(--accent);padding:10px 18px;
     text-decoration:none;letter-spacing:2px}
.back:hover{background:var(--accent);color:#02120a}
.meta{color:var(--dim);font-size:12px;margin-top:20px;text-align:center}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar"><span>SAKHGU // POLYTECH // SCHEDULE TERMINAL</span><span><span class="dot">&#9679;</span> SYSTEM ONLINE</span></div>
  <h1>%TITLE% &middot; %COURSE%</h1>
  <p class="sub">// расписание с сайта СахГУ (sakhgu.ru), обновляется автоматически</p>
  %TABLES%
  <p class="meta">данные: sakhgu.ru &middot; обновлено: %UPDATED%</p>
  <a class="back" href="index.html">&larr; НА ГЛАВНУЮ</a>
</div>
</body>
</html>
"""


def main():
    print("[INFO] скачиваю страницу расписания СахГУ...")
    index_html = download(BASE_URL)
    if index_html is None:
        sys.exit(0)  # сайт лежит — старые страницы остаются, Actions зелёный

    options = list_options(index_html)
    print(f"[INFO] в списках найдено вариантов: {len(options)}")

    made_any = False
    for g in GROUPS:
        group_id, site_name = find_group(options, g["aliases"])
        if group_id is None:
            print(f"[DIAG] не нашёл {g['title']} ({g['aliases']}) в списке групп")
            continue
        print(f"[INFO] {g['title']} -> на сайте: {site_name!r}, ID={group_id}")

        page_html = download(f"{BASE_URL}?group={group_id}")
        if page_html is None:
            continue

        tables = extract_tables(page_html)
        if not tables:
            print(f"[WARN] на странице группы {site_name!r} таблиц не найдено")
            continue
        print(f"[INFO] найдено таблиц: {len(tables)}")

        html = build_page(g["title"], g["course"], tables)
        with open(g["out"], "w", encoding="utf-8") as f:
            f.write(html)
        print(f"[OK] записан {g['out']}")
        made_any = True

    if not made_any:
        print("[DIAG] все группы из списка, чтобы сверить названия:")
        for value, name in options:
            print(f"    value={value!r}  name={name!r}")
        print("[FAIL] ни одна группа не обновлена — старые страницы остались")
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        sys.exit(0)  # даже при сбое парсинга не красним Actions
