// Enabled by trips.json only after the private inbox has been deployed and tested.
(() => {
  'use strict';
  const self=document.currentScript;
  const trip=self.dataset.trip, tags=JSON.parse(self.dataset.sources||'{}');
  const endpoint='https://leads.shunyata-club.ru/v1/leads';
  const direct='https://t.me/vsemaya';
  const policy='https://shunyata-club.ru/privacy.html';
  const existing=document.getElementById('lead-form');
  let form=existing;
  if(!crypto.randomUUID)return;
  if(!form){
    const mount={club:'.contact',tibet:'#price',kanchenjunga:'#final-cta'}[trip];
    const section=document.querySelector(mount);
    if(!section)return;
    const container=document.createElement('section');
    container.id='club-request';
    container.innerHTML=`
      <style>
      #club-request{background:#f8f6f1;color:#242321;padding:clamp(28px,6vw,80px) 20px;font:16px/1.5 system-ui;scroll-margin-top:76px}
      #club-request form{display:grid;gap:14px;max-width:560px;margin:0 auto}
      #club-request h2{color:inherit;margin:0;font:normal clamp(30px,5vw,46px)/1.07 Georgia;letter-spacing:-.03em}
      #club-request p{margin:0;font-size:16px;color:inherit}
      #club-request input:not([type=checkbox]){background:white;border:1px solid #948f85;border-radius:4px;padding:12px;width:100%;margin-top:4px;color:#242321;font:inherit;box-sizing:border-box}
      #club-request button{font:600 16px system-ui;color:#fff;background:#7a3429;border:none;padding:14px 18px;cursor:pointer}
      #club-request a{color:inherit;text-decoration:underline}
      #club-request input[type=checkbox]{width:18px;height:18px;vertical-align:middle}
      </style>
      <form method="post" id="lead-form">
        <h2>Оставить заявку</h2>
        <p>Андрей свяжется с вами, чтобы обсудить поездку.</p>
        <label>Имя<input name="name" autocomplete="name" maxlength="90" required></label>
        <label>Telegram или WhatsApp<input name="contact" maxlength="100" placeholder="@username или +7…" required></label>
        <label>Вопрос или пожелание, если есть<input name="comment" maxlength="1200"></label>
        <input hidden name="website" autocomplete="off" tabindex="-1">
        <label><input name="consent" type="checkbox" required> Согласен на обработку данных согласно <a href="${policy}" target="_blank" rel="noopener">политике конфиденциальности</a>.</label>
        <button type="submit">Отправить заявку</button>
        <p role="status" aria-live="polite" data-form-status></p>
        <a href="${direct}" target="_blank" rel="noopener">Написать Андрею в Telegram</a>
      </form>`;
    section.before(container);
    form=container.querySelector('form');
    if(trip==='kanchenjunga'){
      document.querySelectorAll('a[data-cta="telegram"]').forEach(a=>{
        if(!a.textContent.includes('Оставить заявку'))return;
        a.removeAttribute('target');a.href='#club-request';
      });
    }
    if(trip==='club'||trip==='tibet'){
      const point=document.querySelector(trip==='club'?'.hero-cta':'.price-intro');
      if(point){
        const a=document.createElement('a');a.textContent='Оставить заявку';a.href='#club-request';
        a.style.cssText='display:inline-block;color:inherit;text-decoration:underline;text-underline-offset:5px;font:500 16px/1.4 system-ui;padding:8px 0';
        point.append(a);
      }
    }
  }
  const button=form.querySelector('button[type="submit"]');
  const status=form.querySelector('[data-form-status]');
  if(!button||!status)return;
  form.querySelector('[data-handoff-note]')?.remove();
  button.textContent='Отправить заявку';
  form.noValidate=false;
  for(const [name,max] of Object.entries({name:90,contact:100,comment:1200,email:150})){
    if(form.elements.namedItem(name))form.elements.namedItem(name).maxLength=max;
  }
  let sending=false, previous='', handle='';
  form.addEventListener('submit',async e=>{
    e.preventDefault();e.stopImmediatePropagation();
    if(sending||!form.reportValidity())return;
    const data=new FormData(form);
    const field=k=>String(data.get(k)||'').trim();
    if(field('website'))return;
    if(!field('name')||field('contact').length<3||!data.has('consent')){
      status.textContent='Укажите имя и контакт, затем подтвердите согласие.';return;
    }
    let source='';
    try{source=new URL(document.referrer).hostname.slice(0,120)}catch{}
    const payload={trip,tags,source,consent:true};
    for(const k of ['name','contact','comment','mode','island','email'])payload[k]=field(k);
    const fingerprint=JSON.stringify(payload);
    if(previous!==fingerprint){handle=crypto.randomUUID();previous=fingerprint}
    sending=true;button.disabled=true;status.textContent='Отправляем…';
    const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),12000);
    try{
      const res=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},referrerPolicy:'no-referrer',credentials:'omit',signal:controller.signal,body:JSON.stringify({...payload,handle})});
      if(!res.ok||(await res.json()).saved!==true)throw Error('not confirmed');
      status.dataset.tone='ok';status.textContent='Заявка получена. Андрей свяжется с вами.';
      form.reset();previous='';handle='';
      document.dispatchEvent(new Event('club:received'));
    }catch{
      status.dataset.tone='error';
      status.textContent='Не удалось подтвердить отправку. Попробуйте ещё раз или ';
      const a=document.createElement('a');a.href=direct;a.target='_blank';a.rel='noopener';
      a.textContent='напишите Андрею в Telegram';a.style.textDecoration='underline';status.append(a);
    }finally{
      clearTimeout(timeout);button.disabled=false;sending=false;
    }
  },true);
})();
