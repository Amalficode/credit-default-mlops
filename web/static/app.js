const el = id => document.getElementById(id);
const form=el('inputs'), buttons=[...document.querySelectorAll('.tabs button')];
const percent = n => (n*100).toLocaleString('ru-RU',{maximumFractionDigits:2})+'%';
const statuses=['Нет долга','В срок','Без проср.',...Array.from({length:8},(_,i)=>(i+1)+' мес.')];
let seq=0, samples;
for(let n=1;n<=6;n++){
  const period=n===1?'Последний':(n-1)+' мес. назад';
  el('history').insertAdjacentHTML('beforeend',
    '<span class="period">'+(n===1?'Последний':'−'+(n-1)+' мес.')+'</span>'+
    '<select aria-label="Статус, '+period+'" name="PAY_'+(n===1?0:n)+'">'+
    statuses.map((s,i)=>'<option value="'+(i-2)+'">'+s+'</option>').join('')+'</select>'+
    '<input aria-label="Счёт, '+period+'" name="BILL_AMT'+n+'" type="number" step="any" min="-100000000" max="100000000" required>'+
    '<input aria-label="Платёж, '+period+'" name="PAY_AMT'+n+'" type="number" step="any" min="0" max="100000000" required>');
}
function reset(message){
  el('pd').textContent='—';el('fill').style.width='0%';el('decision').textContent=message;
  document.querySelector('.result').style.removeProperty('--tone');
}
async function score(){
  if(!form.reportValidity())return;
  const id=++seq;
  const data=Object.fromEntries([...new FormData(form)].map(([k,v])=>[k,Number(v)]));
  el('compute').disabled=true;
  reset('Выполняется расчёт…');
  try {
    const res=await fetch('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    if(!res.ok)throw Error(res.status===422?'Проверь значения в форме':'Нет ответа от модели. Повтори расчёт.');
    const r=await res.json(); if(id!==seq)return;
    el('state').textContent='Модель доступна';el('state').className='online';
    el('pd').textContent=percent(r.probability);
    el('fill').style.width=(r.probability*100)+'%';
    el('decision').textContent=r.prediction?'Повышенный риск':'Риск ниже порога';
    document.querySelector('.result').style.setProperty('--tone',r.prediction?'#ffbf90':'#bcecaa');
    el('mark').style.left=el('limit').style.left=(r.threshold*100)+'%';
    el('mark').style.display='block';el('limit').textContent='Порог '+percent(r.threshold);
    el('model').textContent=r.model;el('dim').textContent='23 → 98';
  }catch(e){if(id===seq){reset(e.message);el('state').textContent='Проверь подключение';el('state').className='';}}
  finally{if(id===seq)el('compute').disabled=false;}
}
function select(i){
  for(const [k,v] of Object.entries(samples[i]))form.elements.namedItem(k).value=v;
  buttons.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));score();
}
form.addEventListener('input',()=>{seq++;reset('Нажми «Рассчитать риск»');el('compute').disabled=false; buttons.forEach(b=>b.setAttribute('aria-pressed','false'));});
form.addEventListener('submit',async e=>{e.preventDefault();await score();if(innerWidth<861)el('pd').scrollIntoView({block:'center',behavior:'smooth'});});
fetch('/static/examples.json').then(r=>r.json()).then(data=>{samples=data;buttons.forEach((b,i)=>b.onclick=()=>select(i));select(0);}).catch(()=>reset('Обнови страницу для загрузки примеров'));
