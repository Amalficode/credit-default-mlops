from automation.logic import write
from html import escape


def render(record,path):
    a,b = record["incumbent"], record["candidate"]
    reason = {"manual":"вручную","weekly":"новая неделя","new_data":"новый пакет","drift":"сигнал дрифта"}
    triggers = " · ".join(reason[k] for k in record["plan"]["causes"])
    ok = record["gate"]
    title = "Кандидат прошёл проверку" if ok else "Кандидат отклонён"
    same = record["sha256"] == record["incumbent_sha256"]
    text = ("Файлы ONNX совпадают побайтово. Повторное обучение воспроизвело рабочую модель."
            if same else "Получена другая версия ONNX. Проверьте результаты перед принятием решения.")
    rows = "".join(f"<tr><td>{label}</td><td>{a[k]:.5f}</td><td>{b[k]:.5f}</td><td>{b[k]-a[k]:+.5f}</td></tr>"
                   for k,label in [("auc","ROC-AUC ↑"),("f1","F1 ↑"),("brier","Brier ↓")])
    page = f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Airflow · Кредитный скоринг</title>
<style>body{{margin:0 auto;padding:4vw;max-width:920px;background:#f1f5f3;color:#193e38;font:16px/1.5 system-ui}}
header,section{{border-radius:18px;padding:24px;margin:12px 0;background:white;overflow:auto}}
header{{background:{'#103f39' if ok else '#813f23'};color:white}}h1,h2{{margin:8px 0}}small{{letter-spacing:1.5px}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}td,th{{text-align:right;padding:10px 6px;border-bottom:1px solid #dfe9e5}}
td:first-child,th:first-child{{text-align:left}}code{{overflow-wrap:anywhere}}b{{color:#1d6b58}}</style>
<header><small>КРЕДИТНЫЙ СКОРИНГ · 07 / APACHE AIRFLOW</small><h1>{title}</h1>
Запуск {escape(record["plan"]["key"])} · {escape(record["plan"]["week"])} · {triggers}</header>
<section><b>01 Условия запуска → 02 Обучение → 03 Оценка → 04 Регистрация</b>
<h2>Сравнение на отложенных данных UCI</h2>
Обучение · {record["train"]:,} строк &nbsp; / &nbsp; Тест · {record["test"]:,} строк &nbsp; / &nbsp; Эпохи · {record["epochs"]}
<table><tr><th>Метрика</th><th>Рабочая</th><th>Кандидат</th><th>Δ</th></tr>{rows}</table>
<p>Допустимо снижение ROC-AUC до 0,005 и F1 до 0,010, рост Brier до 0,005. Порог классификации 30%.</p></section>
<section><h2>Рабочая версия сохранена</h2>{text} Автоматическая публикация отключена.
<p>SHA-256 кандидата<br><code>{record["sha256"]}</code></p></section></html>"""
    path.write_text(page,encoding="utf-8")
