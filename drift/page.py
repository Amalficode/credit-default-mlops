"""Standalone UTF-8 report. Only aggregates enter the browser."""
import json


def render(result):
    return PAGE.replace("DATA_HERE",json.dumps(result,ensure_ascii=False,allow_nan=False).replace("<","\\u003c"))


PAGE = """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Кредитный скоринг · Дрифт</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f4;color:#163936;font:16px/1.5 system-ui}
main{width:min(1120px,94%);margin:32px auto}header{background:#103f3b;color:white;padding:26px 32px;border-radius:20px}
header small{color:#b4e8cf;letter-spacing:2px}h1{font-size:clamp(25px,4vw,36px);margin:7px 0}
h2{font-size:20px;margin:0 0 12px}p{margin:6px 0}nav{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 10px}
button{color:#175449;background:white;border:1px solid #b1c9be;padding:11px 16px;font:inherit;border-radius:12px;cursor:pointer}
button[aria-pressed=true]{background:#196758;color:white}.cards,.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:17px 0}
.grid{grid-template-columns:1fr 1fr}section{border:1px solid #dfe6e2;background:white;border-radius:16px;padding:20px;min-width:0;overflow:auto}
b.big{display:block;font-size:30px;color:#116c58}b.warn,.warn{color:#a03916}small{color:#49675f}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:right;font-variant-numeric:tabular-nums}
th,td{padding:9px 4px;border-bottom:1px solid #e6eeea}th:first-child,td:first-child{text-align:left}
.bar{display:grid;align-items:center;grid-template-columns:102px 1fr 60px;gap:10px;font:13px monospace;margin:12px 0}
.bar i{height:10px;border-radius:5px;background:#eef3f1}.bar span{display:block;height:100%;border-radius:5px}
details{margin-top:14px}summary{cursor:pointer;color:#166652}footer{margin:18px 0;color:#44665e}
@media(max-width:740px){.cards,.grid{grid-template-columns:1fr}section{padding:14px}header{padding:18px}button{font-size:14px}}
</style>
<main><header><small>КРЕДИТНЫЙ СКОРИНГ · 06</small><h1>Изменились ли данные и качество модели?</h1>
<p>UCI · 3 000 заявок в эталоне · MLP ONNX · порог 30%</p></header>
<nav id="tabs"></nav><p id="note"></p><div class="cards" id="stats"></div>
<div class="grid"><section><h2>Сдвиг признаков · Evidently</h2><small>Пять наибольших расстояний. Оранжевый цвет означает достижение порога 0,10.</small><div id="bars"></div>
<details><summary>Все 23 признака и методы</summary><div id="cols"></div></details></section>
<section><h2>Качество по известным исходам</h2><div id="quality"></div><p id="reason"></p>
<details><summary>Ошибки по диапазонам риска</summary><div id="res"></div><small>Δ — изменение средней разности между исходом и прогнозом. Сигнал требует проверки.</small></details></section></div>
<section><h2>A/B и теневое сравнение · только контрольная выборка</h2>
<p>Сначала каждая заявка попала в одну группу. Затем обе модели получили одни и те же 3 000 заявок.</p><div id="ab"></div>
<p id="conclusion"></p></section>
<footer>Учебная симуляция на отложенных данных. Периоды сформированы случайно. Автоматическая замена модели отключена.</footer></main>
<script>
const data=DATA_HERE, el=id=>document.getElementById(id), f=x=>x.toFixed(3).replace('.',','), pct=x=>(100*x).toFixed(1).replace('.',',')+'%';
const tabs={control:['Контроль','Исходная выборка UCI с известными исходами. Обе группы выделены случайно.'],
mix:['Больше просрочек','Симуляция. Заявки с PAY_0 ≥ 2 получили в восемь раз больший вес при повторной выборке.'],
concept:['Изменение исходов','Симуляция. Для 450 заявок с низким прогнозом исход заменён на дефолт. Признаки сохранены.'],
current:['Новый пакет','Пользовательская размеченная выборка. Проверьте происхождение и полноту меток.']};
function table(id,head,rows){el(id).innerHTML='<table><tr>'+head.map(v=>'<th>'+v+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>'}
function show(k){
const s=data.scenarios[k], a=s.flags,m=s.metrics,r=data.reference;
for(const b of el('tabs').children)b.setAttribute('aria-pressed',b.id===k);
el('note').textContent=tabs[k][1];
el('stats').innerHTML=[['Сдвиг данных',s.drifted+' из 23',a.data,'Сигнал от 6 признаков'],['Связь признаков с исходом',a.concept_proxy?'Проверить':'Без сигнала',a.concept_proxy,'По группам прогнозируемого риска'],['Качество модели',a.decay?'Проверить':'Без сигнала',a.decay,'По ROC-AUC и ошибке Brier']].map(([t,v,w,n])=>'<section>'+t+'<b class="big '+(w?'warn':'')+'">'+v+'</b><small>'+n+'</small></section>').join('');
el('bars').innerHTML=s.columns.slice(0,5).map(c=>'<div class="bar">'+c.column+'<i><span style="background:'+(c.alarm?'#db7644':'#258675')+';width:'+100*c.value/Math.max(.15,s.columns[0].value)+'%"></span></i>'+f(c.value)+'</div>').join('');
table('cols',['Поле','Метод','Значение'],s.columns.map(c=>[c.column,c.method,f(c.value)]));
table('quality',['Метрика','Эталон','Пакет'],[['Заявки',r.n,m.n],['ROC-AUC ↑',f(r.auc),f(m.auc)],['F1 ↑',f(r.f1),f(m.f1)],['Brier ↓',f(r.brier),f(m.brier)],['Дефолты',pct(r.prevalence),pct(m.prevalence)]]);
el('reason').textContent={mix:'ROC-AUC вырос, но ошибка Brier увеличилась. Проверьте калибровку и состав выборки.',concept:'Входные данные не изменились относительно контроля. Падение качества видно только после получения исходов.',control:'Пороговые значения не превышены. Продолжаем наблюдение.',current:'Сравните метрики и проверьте сигналы перед переобучением.'}[k];
table('res',['Риск','Эталон','Пакет','Δ'],s.bands.map(b=>[pct(b.low)+'–'+pct(b.high),b.n_ref,b.n_cur,f(b.delta)+(b.alarm?' !':'')]))}
for(const k of Object.keys(data.scenarios)){let b=document.createElement('button');b.textContent=tabs[k][0];b.id=k;b.onclick=()=>show(k);el('tabs').appendChild(b)}
show('control');
table('ab',['Группа','Заявки','ROC-AUC','F1','Brier'],Object.entries({A:'A · FP32',B:'B · INT8',shadow_A:'Тень · FP32',shadow_B:'Тень · INT8'}).map(([k,t])=>{let v=data.ab[k];return [t,v.n,v.auc.toFixed(5),f(v.f1),v.brier.toFixed(5)]}));
el('conclusion').textContent='При пороге 30% различий в классах на одинаковых заявках — '+data.ab.changed+'. Разницу между независимыми группами нельзя приписать только версии модели.';
</script></html>"""
