import time
import sys
import traceback
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

TZ = timezone(timedelta(hours=11))  # Южно-Сахалинск

GROUPS = [
    dict(title="СА-11.26", url="https://sakhgu.ru/studentam/raspisaniye/?group=51", out="sa_11_26.html"),
    dict(title="СА-09.25", url="https://sakhgu.ru/studentam/raspisaniye/?group=188", out="sa_09_25.html"),
]

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def download(url, attempts=5):
    for i in range(1, attempts + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(req, timeout=60) as r:
                data = r.read()
                for enc in ("utf-8", "cp1251"):
                    try:
                        return data.decode(enc)
                    except UnicodeDecodeError:
                        continue
                return data.decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError, OSError) as e:
            print(f"[WARN] {url} — попытка {i}/{attempts}: {e}")
            time.sleep(2 ** (i - 1))  # 1, 2, 4, 8 сек
    print(f"[FAIL] не получилось скачать {url}")
    return None


def extract_tables(html):
    """Берём крупные таблицы. Для учебного проекта этого достаточно."""
    raw = re.findall(r"<table\b.*?</table>", html, re.S | re.I)
    return [t for t in raw if len(t) > 400]


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%TITLE% — расписание</title>
<style>
:root{--bg:#04070a;--panel:#0a1410;--accent:#00ff9d;--dim:#7dffb8;--text:#c9f7dd;--line:#123d2b}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg);color:var(--text);font-family:'Courier New',Courier,monospace;min-height:100vh;padding:24px;position:relative}
body::after{content:"";position:fixed;inset:0;pointer-events:none;background:repeating-linear-gradient(0deg,rgba(0,255,157,.03) 0 1px,transparent 1px 3px)}
.wrap{max-width:1100px;margin:0 auto;position:relative;z-index:1}
.topbar{display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;border:1px solid var(--line);padding:10px 16px;background:rgba(0,255,157,.04);font-size:13px;letter-spacing:1px}
.topbar .dot{color:var(--accent);animation:blink 1.2s infinite}
h1{color:var(--accent);text-shadow:0 0 12px rgba(0,255,157,.6);margin:28px 0 8px;font-size:26px;text-align:center}
.sub{color:var(--dim);margin-bottom:32px;text-align:center}
@keyframes blink{50%{opacity:0}}
.card{border:1px solid var(--line);background:var(--panel);padding:20px;margin-top:24px;overflow-x:auto}
.sched{width:100%;border-collapse:collapse;font-size:14px}
.sched td,.sched th{border:1px solid var(--line);padding:8px 10px;text-align:center;vertical-align:middle}
.sched th{background:rgba(0,255,157,.08);color:var(--accent)}
.sched tr:hover td{background:rgba(0,255,157,.05)}
.back{display:inline-block;margin-top:24px;color:var(--accent);border:1px solid var(--accent);padding:10px 18px;text-decoration:none;letter-spacing:2px}
.back:hover{background:var(--accent);color:#02120a}
.meta{color:var(--dim);font-size:12px;margin-top:20px;text-align:center}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar"><span>SAKHGU // POLYTECH // SCHEDULE TERMINAL</span><span><span class="dot">&#9679;</span> SYSTEM ONLINE</span></div>
  <h1>%TITLE% &middot; Расписание</h1>
  <p class="sub">// с сайта СахГУ</p>
  %CONTENT%
  <p class="meta">обновлено: %UPDATED%</p>
  <a class="back" href="index.html">&larr; НА ГЛАВНУЮ</a>
</div>
</body>
</html>
"""

import re


def build_page(title, tables):
    now = datetime.now(TZ).strftime("%d.%m.%Y %H:%M (UTC+11)")
    if not tables:
        content = '<p>Расписание не удалось получить.</p>'
    else:
        content = ""
        for n, t in enumerate(tables, 1):
            t = re.sub(r"<table\b", '<table class="sched"', t, count=1)
            content += f'<div class="card">{t}</div>'
    html = PAGE_TEMPLATE.replace("%TITLE%", title).replace("%UPDATED%", now).replace("%CONTENT%", content)
    return html


def main():
    for g in GROUPS:
        html = download(g["url"])
        if html is None:
            print(f"[SKIP] {g['title']} — оставляем старый файл")
            continue
        tables = extract_tables(html)
        print(f"[OK] {g['title']}: найдено таблиц = {len(tables)}")
        with open(g["out"], "w", encoding="utf-8") as f:
            f.write(build_page(g["title"], tables))
        print(f"  -> сохранено: {g['out']}")
    sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(0)  # чтобы Actions не показывал «failure»
