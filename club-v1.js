// Shared public catalogue. If unavailable, keep the static HTML and messenger links usable.
(() => {
  'use strict';
  const page = document.currentScript.dataset.trip;
  const trip = page === 'cambodia' && /^\/retreat\/?$/.test(location.pathname) ? 'kohrong' : page;
  if (!['/','/index.html','/retreat','/retreat/','/gory/','/gory/index.html'].includes(location.pathname)) return;
  const origin = 'https://shunyata-club.ru';
  const $ = sel => document.querySelector(sel);
  const all = sel => Array.from(document.querySelectorAll(sel));
  const set = (el, v) => { if(el) el.textContent = v; };
  const write = (sel,v) => all(sel).forEach(el => set(el,v));
  const money = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g,'\u00a0');
  const eur = n => money(n)+' €';
  const euro = n => '€'+money(n);
  const plural=new Intl.PluralRules('ru');
  const seats=n=>n+' '+({one:'место',few:'места'}[plural.select(n)] || 'мест');
  const active = t => t.price || t.van || (t.earlyRemaining ? t.early : t.standard);
  const early = t => t.earlyRemaining > 0;
  function replaceText(sel,pattern,repl) {
    for(const el of all(sel)) {
      const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
      while(w.nextNode()) w.currentNode.data=w.currentNode.data.replace(pattern,repl);
    }
  }
  function notice(t,id) {
    if(t.remaining===0) return 'Группа набрана, мест нет';
    if(t.remaining!=null) return 'Осталось '+seats(t.remaining);
    if(early(t) && (t.earlyRemaining<=2 || id==='tibet'))
      return seats(t.earlyRemaining)+(id==='tibet'?' по '+eur(t.early):' по ранней цене');
    return '';
  }
  function applyPrices(cfg){
    const t=cfg.tours[trip], k=cfg.tours.kohrong;
    const d=new Date(cfg.asOf+'T12:00:00Z');
    const asOf=d.getUTCDate()+' '+['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'][d.getUTCMonth()]+' '+d.getUTCFullYear();
    if(trip==='club'){
      $('#as-of').dateTime=cfg.asOf;
      set($('#as-of'), asOf);
      for(const row of all('.season-list li')){
        const p=cfg.tours[row.id]; if(!p)continue;
        const currency=p.currency||cfg.currency, amount=active(p);
        if(!['EUR','RUB'].includes(currency)||!Number.isSafeInteger(amount)||amount<=0)continue;
        const prefix=early(p)||p.van||p.priceFrom===true?'от ':'';
        set(row.querySelector('[data-price]'),prefix+money(amount)+(currency==='RUB'?' ₽':' €'));
        set(row.querySelector('[data-availability]'),notice(p,row.id));
      }
      return;
    }
    const price=active(t), available=early(t);
    const heading=$('#stoimost h2, #price h2');
    if(heading && !$('#club-as-of')){
      const stamp=document.createElement('time');
      stamp.id='club-as-of';stamp.dateTime=cfg.asOf;
      stamp.style.cssText='display:block;margin:12px 0 20px;font:400 14px/1.45 system-ui;color:inherit;letter-spacing:normal;text-transform:none';
      stamp.textContent='Цены и места на '+asOf;
      heading.after(stamp);
    }
    if(trip==='kanchenjunga'){
      const vals={priceEarly:price,priceRegular:t.standard,spotsLeft:t.earlyRemaining,deposit:t.deposit};
      for(const [key,value] of Object.entries(vals))write('[data-cfg="'+key+'"]',money(value));
      write('[data-cfg-plural="spotsLeft"]',seats(t.earlyRemaining).split(' ')[1]);
      if(!available){
        write('.price-card__early-label','за участие');
        write('.offer-band__item:last-child .offer-band__value','По обычной цене');
        all('.price-card__regular, .price-note:has([data-cfg="spotsLeft"])').forEach(el=>el.style.display='none');
      }
    }
    if(trip==='tibet'){
      write('.price-option.regular strong s',eur(t.soldPrice));
      const first=$('.price-option.first-five strong');
      if(first)first.firstChild.nodeValue=money(t.early)+' ';
      write('.price-option.regular strong:not(:has(s))',eur(t.standard));
      const rows=all('.payment-row strong');
      set(rows[0],eur(t.deposit));
      set(rows[1],(available?money(t.early-t.deposit)+' / ':'')+eur(t.standard-t.deposit));
      write('.price-availability',available?' · ОСТАЛОСЬ '+seats(t.earlyRemaining).toUpperCase():'');
      write('.price-seal',available?'Осталось '+seats(t.earlyRemaining):'Тариф закрыт');
      if(!available) $('.price-option.first-five').style.display='none';
      replaceText('.flight-badge,.price-addons,.coverage-note,.faq',/500\s*€/g,eur(t.flight));
      replaceText('.price-addons,.coverage-note',/600\s*€/g,eur(t.single));
    }
    if(trip==='china'){
      const prices=all('.tier__amount'), labels=all('.tier__label');
      set(prices[0],eur(t.early));set(prices[1],eur(t.standard));
      set(labels[0],'Доступно по ранней цене · '+seats(t.earlyRemaining));
      if(!available) $('.tier--first').style.display='none';
      set(all('.summary__fact dd').find(e=>e.textContent.includes('€')),available?eur(t.early)+' ('+seats(t.earlyRemaining)+'), затем '+eur(t.standard):eur(t.standard));
      replaceText('.pricing__note',/предоплата\s+[\d\s]+€/i,'предоплата '+eur(t.deposit));
      replaceText('.pricing__line,.faq__a',/600\s*€/g,eur(t.single));
    }
    if(trip==='cambodia'){
      const d=t.increaseOn && new Date(t.increaseOn+'T00:00:00+03:00');
      const more=d && d>Date.now() && t.remaining!==0? 'С '+d.toLocaleDateString('ru-RU',{timeZone:'Europe/Moscow',day:'numeric',month:'long',year:'numeric'})+' стоимость вырастет.':'';
      write('.hero__seats,.pricing__seats',[notice(t,trip),more].filter(Boolean).join('. '));
      replaceText('.hero__price',/€[\d\s]+/,euro(t.van));
      write('.hero__price-note',euro(t.motorcycle)+' на байке · '+euro(t.van)+' в микроавтобусе');
      const prices=all('.price__amount');
      set(prices[0],euro(t.motorcycle));set(prices[1],euro(t.van));
      write('.price__prepay','Предоплата '+euro(t.deposit));
      replaceText('.incl__payment li,.faq__a p',/Предоплата €[\d\s]+для/g,'Предоплата '+euro(t.deposit)+' для');
      replaceText('.incl__payment li,.faq__a p',/€[\d\s]+за байк или €[\d\s]+за микроавтобус/g,euro(t.motorcycle-t.deposit)+' за байк или '+euro(t.van-t.deposit)+' за микроавтобус');
      const extras=all('.incl__price');
      [t.single,t.upgrade,k.price].forEach((v,i)=>set(extras[i],'+'+euro(v)));
      write('.upgrade__price','+'+euro(t.upgrade));
      write('.island__price','+ '+euro(k.price));
      replaceText('.faq__a p',/стоимостью \+€[\d ]+\./g,'стоимостью +'+euro(k.price)+'.');
    }
    if(trip==='kohrong'){
      write('.price__value span',euro(price));
      replaceText('.rhero__fact dd, .faq__a p, #zayavka p',/€1\s000(?=\s+(при двухместном|с человека))/g,euro(price));
      replaceText('dd,.faq__a p',/(редоплат(?:а|ой) )€1\s000/g,'$1'+euro(t.deposit));
      replaceText('dd,.faq__a p',/€500/g,euro(t.single));
    }
    if(t.remaining!==null && trip!=='cambodia'){
      const el=$('#zayavka h2,.price-intro h2,.price-card,.price__value');
      if(el){const note=document.createElement('p');note.textContent=notice(t,trip);el.after(note)}
    }
    for(const el of all('script[type="application/ld+json"]')){
      const schema=JSON.parse(el.textContent),o=schema.offers;
      if(!o)continue;
      if(Array.isArray(o)){o.forEach((v,i)=>v.price=String(i?t.van:t.motorcycle))}
      else if(o.lowPrice){o.lowPrice=String(price);o.highPrice=String(t.standard);o.offerCount=available?2:1}
      else o.price=String(price);
      if(t.remaining===0)[].concat(o).forEach(v=>v.availability='https://schema.org/SoldOut');
      el.textContent=JSON.stringify(schema);
    }
  }
  const query=new URLSearchParams(location.search);
  const sources={};
  for(const key of ['utm_source','utm_medium','utm_campaign','utm_content']){
    const v=query.get(key);if(v && /^[\p{L}\p{N}_. -]{1,80}$/u.test(v))sources[key]=v;
  }
  if(trip==='club'||trip==='guide') for(const link of all('.route-link,a[href="/gory/"],a[href="/#season"]')){
    const u=new URL(link.href);
    for(const [key,v] of Object.entries(sources)) u.searchParams.set(key,v);
    link.href=u.href;
  }
  function analytics(id){
    if(!Number.isSafeInteger(id)||id<1)return;
    const run=()=>{
      if(window.ym)return;
      const ym=window.ym=function(){(ym.a=ym.a||[]).push(arguments)};ym.l=Date.now();
      const tag=document.createElement('script');tag.async=true;tag.src='https://mc.yandex.ru/metrika/tag.js?id='+id;document.head.append(tag);
      ym(id,'init',{clickmap:false,trackLinks:false,webvisor:false,accurateTrackBounce:true,params:{trip}});
      document.addEventListener('click',ev=>{
        const a=ev.target.closest('a');if(!a)return;
        const goal=a.matches('.route-link')?'tour_open':a.hostname==='t.me'?'telegram_click':a.hostname==='wa.me'?'whatsapp_click':['#zayavka','#club-request'].includes(a.hash)?'lead_open':'';
        if(goal)ym(id,'reachGoal',goal,{trip,route:a.closest('li,section')?.id||trip});
      });
      document.addEventListener('focusin',ev=>{
        if(!ev.target.closest('#lead-form')||document.documentElement.dataset.formStarted)return;
        document.documentElement.dataset.formStarted='1';
        ym(id,'reachGoal','lead_start',{trip});
      });
      document.addEventListener('club:received',()=>ym(id,'reachGoal','lead_saved',{trip}));
    };
    let choice;try{choice=localStorage.getItem('club-metrics-v1')}catch{}
    if(choice==='yes')run();
    if(choice)return;
    const bar=document.createElement('aside');
    bar.style.cssText='position:fixed;z-index:5000;left:8px;bottom:80px;background:#fff;color:#25251e;max-width:min(360px,94vw);padding:16px;box-shadow:0 3px 25px #0002;font:15px/1.45 system-ui';
    bar.textContent='Разрешить Яндекс Метрике собирать статистику посещений этого сайта? ';
    const policy=document.createElement('a');
    policy.href=origin+'/privacy.html';policy.textContent='Подробнее';
    policy.style.cssText='color:inherit;text-decoration:underline';policy.target='_blank';policy.rel='noopener';
    bar.append(policy,document.createElement('br'));
    for(const [action,label] of [['yes','Разрешить'],['no','Отказаться']]){
      const button=document.createElement('button');button.type='button';button.textContent=label;
      button.style.cssText='background:none;color:inherit;padding:10px;border:0;text-decoration:underline;cursor:pointer;font:inherit';
      button.onclick=()=>{try{localStorage.setItem('club-metrics-v1',action)}catch{} bar.remove();if(action==='yes')run()};
      bar.append(button);
    }
    document.body.append(bar);
  }
  const defaultsApplied = new Promise(resolve=>{
    if(document.readyState==='complete')resolve();
    else document.addEventListener('DOMContentLoaded',()=>setTimeout(resolve,0),{once:true});
  });
  fetch(origin+'/trips.json',{credentials:'omit',cache:'no-cache',referrerPolicy:'no-referrer'})
    .then(r=>{if(!r.ok)throw Error('catalog');return r.json()})
    .then(async cfg=>{
      // The Nepal landing page installs its static defaults at DOMContentLoaded.
      if(trip==='kanchenjunga')await defaultsApplied;
      if(cfg.version!==1||cfg.currency!=='EUR'||!/^\d{4}-\d{2}-\d{2}$/.test(cfg.asOf))return;
      const keys={cambodia:['motorcycle','van','single','upgrade'],kohrong:['price','single'],china:['early','standard','single'],kanchenjunga:['early','standard'],tibet:['early','standard','single','flight','soldPrice']};
      for(const [key,required] of Object.entries(keys)){
        const row=cfg.tours[key];
        if(!row||!['deposit',...required].every(k=>Number.isSafeInteger(row[k])&&row[k]>0)||row.deposit>active(row))return;
        if(![row.remaining,...(row.early?[row.earlyRemaining]:[])].every(n=>n===null||Number.isSafeInteger(n)&&n>=0))return;
      }
      if(trip==='guide'){ analytics(cfg.metrika); return; }
      if(cfg.leadsEnabled===true){
        const s=document.createElement('script');s.src=origin+'/leads-v1.js';s.dataset.trip=trip;
        s.dataset.sources=JSON.stringify(sources);document.head.append(s);
      }
      analytics(cfg.metrika);
      applyPrices(cfg);
      document.documentElement.dataset.catalog=cfg.asOf;
    }).catch(()=>{document.documentElement.dataset.catalog='fallback'});
})();
