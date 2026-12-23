'use strict';
const $=id=>document.getElementById(id);
const urdu={'Private access':'نجی رسائی','Clinic sign in':'کلینک میں سائن ان','Manage your appointment calendar and patient reviews.':'اپنی اپائنٹمنٹس اور مریضوں کی آرا کا انتظام کریں۔','Clinic password':'کلینک کا پاس ورڈ','Sign in':'سائن ان','Sign out':'سائن آؤٹ','Back to website':'ویب سائٹ پر واپس جائیں','Clinic dashboard':'کلینک ڈیش بورڈ','View website':'ویب سائٹ دیکھیں','Refresh':'تازہ کریں','Appointments':'اپائنٹمنٹس','Reviews':'آرا','Appointment calendar':'اپائنٹمنٹ کیلنڈر','Pakistan time · PKT':'پاکستانی وقت','Patient reviews':'مریضوں کی آرا','Check for names, contact details and medical information before publishing.':'شائع کرنے سے پہلے نام، رابطے اور طبی تفصیلات چیک کریں۔','Go back':'واپس','Confirmed':'تصدیق شدہ','Awaiting confirmation':'تصدیق باقی','Blocked':'بند','Pending reviews':'زیر التوا آرا','All slots':'تمام اوقات','Available':'دستیاب','Pending':'زیر التوا','Published':'شائع شدہ','All reviews':'تمام آرا','All dates':'تمام دن','Find booking reference':'بکنگ نمبر تلاش کریں','Block':'بند کریں','Reopen':'بحال کریں','Cancel':'منسوخ کریں','Confirm':'تصدیق کریں','Approve':'منظور کریں','Hide':'چھپائیں','Delete':'حذف کریں','Clinic':'کلینک','Online':'آن لائن','Hold until':'عارضی بکنگ تک','No matching appointments.':'کوئی اپائنٹمنٹ نہیں ملی۔','No reviews here yet.':'ابھی کوئی رائے موجود نہیں۔','All upcoming dates':'تمام آنے والے دن','Next 14 clinic days':'اگلے ۱۴ کلینک دن','Match the reference and verify payment before confirming. Reply to the patient on WhatsApp.':'تصدیق سے پہلے بکنگ نمبر اور ادائیگی چیک کریں۔ مریض کو واٹس ایپ پر جواب دیں۔','This releases the slot. Notify the patient separately.':'یہ وقت دوبارہ دستیاب ہوگا۔ مریض کو الگ سے بتائیں۔','This makes the review public.':'یہ رائے سب کو نظر آئے گی۔','This permanently removes the review.':'یہ رائے مستقل طور پر حذف ہو گی۔','This keeps the review private.':'رائے نجی رہے گی۔','This time will be unavailable to patients.':'یہ وقت مریضوں کے لیے بند ہو جائے گا۔','This time will be available again.':'یہ وقت پھر دستیاب ہو گا۔','Updated':'تازہ کاری','Session ends in':'سیشن ختم ہونے میں','min':'منٹ','Saved':'محفوظ ہو گیا','Session expired. Sign in again.':'دوبارہ سائن ان کریں۔','Incorrect password.':'پاس ورڈ غلط ہے۔','Try again in five minutes.':'پانچ منٹ بعد دوبارہ کوشش کریں۔','Run Setup-Admin.cmd on the server first.':'پہلے سرور پر Setup-Admin.cmd چلائیں۔','Refresh and check the current status.':'تازہ کریں اور موجودہ حالت چیک کریں۔','This entry has changed. Please check again.':'اندراج بدل گیا ہے، دوبارہ چیک کریں۔'};
Object.assign(urdu,{
'History':'ریکارڈ','Confirmed bookings':'تصدیق شدہ اپائنٹمنٹس','Booking details':'اپائنٹمنٹ کی تفصیل',
'Last 7 days':'گزشتہ ۷ دن','Last 30 days':'گزشتہ ۳۰ دن','Upcoming':'آنے والی','All types':'تمام اقسام',
'Total fees':'کل فیس','Booking reference':'بکنگ کا حوالہ','Period':'مدت','Appointment type':'اپائنٹمنٹ کی قسم',
'These are scheduled fees. See Payments for recorded receipts.':'یہ مقررہ فیس ہے۔ وصولی کی تفصیل کے لیے ادائیگیاں دیکھیں۔',
'No confirmed bookings match these filters.':'ان شرائط کے مطابق کوئی تصدیق شدہ اپائنٹمنٹ نہیں ملی۔'
});
Object.assign(urdu,{
'Payments paused. Run Payments.sql in the Supabase SQL Editor, then refresh.':'ادائیگیوں کے لیے سپابیس کے ایس کیو ایل ایڈیٹر میں Payments.sql چلائیں اور صفحہ دوبارہ لوڈ کریں۔',
'Payment access is incomplete. Check the grants and policies in Payments.sql.':'ادائیگیوں تک رسائی نامکمل ہے۔ Payments.sql میں اجازتیں چیک کریں۔',
'Payment records unavailable. Check the database setup.':'ادائیگیوں کا ریکارڈ دستیاب نہیں ہے۔ ڈیٹا بیس کی ترتیبات چیک کریں۔',
'Dashboard data could not load. Check the server window.':'ڈیش بورڈ لوڈ نہیں ہوا۔ سرور کی ونڈو چیک کریں۔',
'Payment status unavailable. Check separately before cancelling.':'ادائیگی کی معلومات دستیاب نہیں ہیں۔ منسوخی سے پہلے تصدیق کریں۔'
});
let ur=false, dark=matchMedia('(prefers-color-scheme:dark)').matches;
try{ur=localStorage.getItem('dws-language')==='ur';dark=(localStorage.getItem('dws-theme')|| (dark?'dark':'light'))==='dark'}catch{}
let data=null,tab='visits',day='',filter='all',visibility='pending',locked=false,requestId=0,logoutTimer;
const t=s=>ur?(urdu[s]||s):s;
const fmt=(ts,opts)=>new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Karachi',...opts}).format(new Date(ts*1000));
const dateId=s=>fmt(s,{day:'2-digit',month:'2-digit',year:'numeric'});
const dateLabel=s=>fmt(s,{day:'numeric',month:'short'});
const clock=s=>fmt(s,{hour:'numeric',minute:'2-digit',hour12:true}).toUpperCase();
const names={held:'Awaiting confirmation',available:'Available',confirmed:'Confirmed',blocked:'Blocked',pending:'Pending',published:'Published',approve:'Approve',hide:'Hide',remove:'Delete',cancel:'Cancel',confirm:'Confirm',reopen:'Reopen',block:'Block'};
function el(tag,text,cls){let x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x}
function btn(text,fn,cls){let x=el('button',text,cls);x.onclick=fn;return x}
function options(id,keys,current){$(id).replaceChildren(...Object.entries(keys).map(([v,k])=>new Option(t(k),v,false,v===current)))}
function language(){
 document.documentElement.lang=ur?'ur':'en';document.documentElement.classList.toggle('dark',dark);
 $('lang').textContent=ur?'English':'اردو';
 document.querySelectorAll('[data-t]').forEach(x=>x.textContent=t(x.dataset.t));
 $('search').placeholder=t('Find booking reference');
 $('paySearch').placeholder=t('Name or reference');
 $('paySearch').setAttribute('aria-label',t('Booking reference'));
 $('payPeriod').setAttribute('aria-label',t('Period'));
 options('payPeriod',{'7':'Last 7 days','30':'Last 30 days'},$('payPeriod').value||'30');
 $('lookup').placeholder=t('Find booking reference');
 for(const [id,label] of [['lookup','Booking reference'],['kind','Appointment type'],['period','Period']])$(id).setAttribute('aria-label',t(label));
 options('period',{'7':'Last 7 days','30':'Last 30 days',future:'Upcoming'},$('period').value||'30');
 options('kind',{all:'All types',clinic:'Clinic',online:'Online'},$('kind').value||'all');
 options('filter',{all:'All slots',held:names.held,confirmed:'Confirmed',blocked:'Blocked',available:'Available'},filter);
 options('visibility',{pending:'Pending',published:'Published',all:'All reviews'},visibility);
 render()
}
$('theme').onclick=()=>{dark=!dark;try{localStorage.setItem('dws-theme',dark?'dark':'light')}catch{}language()};
$('lang').onclick=()=>{ur=!ur;try{localStorage.setItem('dws-language',ur?'ur':'en')}catch{}language()};
async function api(path,body){
 let r=await fetch('/admin/'+path,{cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(15000),...(body?{method:'POST',headers:{'Content-Type':'application/json','X-CSRF':data?.csrf||''},body:JSON.stringify(body)}:{})});
 if(!r.ok)throw r.status;return r.json()
}
function lock(msg=''){
 requestId++;clearTimeout(logoutTimer);data=null;day='';filter='all';visibility='pending';tab='visits';$('search').value='';$('password').value='';
 orders=null;orderSeq++;$('extraValue').value='';$('orderQuery').value='';$('orderType').value='all';$('bookStats').textContent='';$('orderRows').replaceChildren();
 $('paySearch').value='';$('payPeriod').value='30';$('lookup').value='';$('period').value='30';$('kind').value='all';$('ask').close();for(let k of ['cash','payList','events','pastRows','totals','rows','comments','summary','dates','metrics','status'])$(k).replaceChildren();
 $('login').hidden=false;$('logout').hidden=$('desk').hidden=true;$('error').textContent=t(msg);
}
async function refresh(){
 let id=++requestId;
 try{
 const fresh=await api('data');if(id!==requestId)return;
 data=fresh;if(tab==='orders')loadOrders();
 clearTimeout(logoutTimer);logoutTimer=setTimeout(()=>lock('Session expired. Sign in again.'),Math.max(0,data.ttl)*1000);
 if(!day||day!=='all'&&!data.slots.some(s=>dateId(s)===day))day=dateId(data.slots[0]);
 $('login').hidden=true;$('logout').hidden=$('desk').hidden=false;render();
 }catch(code){if(id!==requestId)return;if(code===401||code===403)lock(data?'Session expired. Sign in again.':'');else if(!data)lock('Dashboard data could not load. Check the server window.');else $('status').textContent=t('Refresh and check the current status.')}
}
$('sign').onsubmit=async e=>{
 e.preventDefault();let button=e.currentTarget.querySelector('button');button.disabled=true;
 try{await api('login',{password:$('password').value});$('password').value='';await refresh()}
 catch(code){lock(({401:'Incorrect password.',429:'Try again in five minutes.',503:'Run Setup-Admin.cmd on the server first.'})[code]||'Refresh and check the current status.')}
 finally{button.disabled=false}
};
$('logout').onclick=async()=>{try{await api('logout',{});lock()}catch(code){if(code===401)lock();else $('status').textContent=t('Refresh and check the current status.')}};
$('refresh').onclick=()=>{$('status').textContent='';refresh()};
function choose(section,state){
 tab=section;$('status').textContent='';if(state){day='all';$('search').value='';if(tab==='reviews')visibility=state;else filter=state}render()
}
$('visits').onclick=()=>choose('visits');$('reviews').onclick=()=>choose('reviews');
$('filter').onchange=e=>{filter=e.target.value;render()};
$('visibility').onchange=e=>{visibility=e.target.value;render()};
$('search').oninput=()=>{day='all';filter='all';render()};
const messages={confirm:'Match the reference and verify payment before confirming. Reply to the patient on WhatsApp.',cancel:'This releases the slot. Notify the patient separately.',approve:'This makes the review public.',hide:'This keeps the review private.',remove:'This permanently removes the review.',block:'This time will be unavailable to patients.',reopen:'This time will be available again.'};
Object.assign(urdu,{
'Payments':'ادائیگیاں','Payment records':'ادائیگیوں کا ریکارڈ','Activity by entry date':'اندراج کی تاریخ کے مطابق تفصیل',
'Verify each full payment first. No money moves here. The date filter applies to totals and activity.':'مکمل رقم کی تصدیق کے بعد اندراج کریں۔ یہاں سے رقم منتقل نہیں ہوتی۔ تاریخ کا فلٹر مجموعی رقم اور اندراجات پر لاگو ہوتا ہے۔',
'Record payment':'وصولی درج کریں','Void entry':'اندراج منسوخ کریں',
'Paid':'وصول شدہ','Refunded':'رقم واپس ہوئی','Voided':'اندراج منسوخ','Unrecorded':'اندراج باقی ہے',
'Received':'وصولی','Net recorded':'خالص وصولی',
'Only record a full payment you have verified.':'صرف تصدیق شدہ مکمل وصولی درج کریں۔',
'Only record a full refund already sent to the patient.':'صرف اس صورت میں درج کریں جب مکمل رقم واپس کی جا چکی ہو۔',
'Correct a mistaken entry. No refund will be sent.':'غلط اندراج درست کریں۔ کوئی رقم واپس نہیں بھیجی جائے گی۔',
'No entries in this period.':'اس مدت میں کوئی اندراج نہیں۔',
'This booking has a payment on file. Cancelling it will not refund the patient.':'اس بکنگ کی ادائیگی درج ہے۔ منسوخی سے رقم واپس نہیں ہوگی۔'
});
Object.assign(names,{paid:'Record payment',void:'Undo payment entry',bookPaid:'Confirm payment'});
Object.assign(messages,{paid:'Only record a full payment you have verified.',void:'Undo a mistaken record only. No money moves.',bookPaid:'Verify PKR 500 in the clinic account. Match the sender, order and transaction before unlocking. A screenshot alone is insufficient.'});
$('payments').onclick=()=>choose('payments');
$('paySearch').oninput=$('payPeriod').onchange=showPayments;
const lastPayment=ref=>data.payments.find(x=>x.ref===ref);
function showPayments(){
 if(!data)return;
 const key=$('paySearch').value.trim().toUpperCase(),from=data.now-Number($('payPeriod').value)*86400;
 const money=n=>'PKR '+n.toLocaleString('en-US');
 const stamp=s=>fmt(s,{day:'numeric',month:'short',year:'numeric'})+' · '+clock(s);
 const payerFor=a=>(a.payer||data.payments.find(p=>p.ref===a.ref&&p.payer)?.payer||'');
 const match=a=>(a.ref+' '+payerFor(a)).toUpperCase().includes(key);
 const events=data.payments.filter(e=>e.recorded>=from&&match(e));
 const labels={paid:'Paid',refund:'Refunded',void:'Voided'};
 const sums={paid:0,refund:0,void:0};
 for(const e of events)sums[e.event]+=e.fee;
 $('cash').replaceChildren(...[['Net recorded',sums.paid-sums.refund-sums.void],].map(([label,n])=>{
  const box=el('div');box.append(el('small',t(label)),el('b',money(n)));return box;
 }));
 function line(a,activity){
  const latest=lastPayment(a.ref),status=activity?a.event:latest?.event;
  const row=el('article',null,'payRow'),left=el('div'),right=el('div',null,'tools');
  if(payerFor(a))left.append(el('b',payerFor(a)));
  left.append(el('b',stamp(activity?a.recorded:a.slot)),el('small',a.ref));
  const middle=el('div');
  middle.append(el('b',money(a.fee)),el('small',t(labels[status]||'Unrecorded'),status==='paid'?'paidText':''));
  const detail=a.ref+' · '+money(a.fee)+'\n'+stamp(a.slot);
  const action=k=>command(k,{ref:a.ref,revision:latest?.revision||0},detail);
  if(!activity&&status!=='paid')right.append(action('paid'));
  if(status==='paid'&&(!activity||latest.revision===a.revision))right.append(action('void'));
  row.append(left,middle,right);return row;
 }
 const bookings=[...data.visits.filter(x=>x.state==='confirmed'),...data.history].filter(match);
 $('payList').replaceChildren(...(bookings.length?bookings.map(a=>line(a,false)):[el('p',t('No confirmed bookings match these filters.'),'empty')]));
 $('events').replaceChildren(...(events.length?events.map(a=>line(a,true)):[el('p',t('No entries in this period.'),'empty')]));
}

function command(action,value,detail){
 return btn(t(names[action]),()=>{
 if(locked||!data)return;
 const dialog=$('ask');const warning=action==='cancel'&&data.paymentStatus!=='ready'?'\n'+t('Payment status unavailable. Check separately before cancelling.'):action==='cancel'&&lastPayment(value)?.event==='paid'?'\n'+t('This booking has a recorded payment. Cancelling leaves the receipt on file.'):'';$('question').textContent=t(names[action])+'?';$('summary').textContent=detail+'\n\n'+t(messages[action])+warning;$('yes').textContent=t(names[action]);
 const field=$('extraValue'),isBook=action==='bookPaid';
 $('extra').hidden=!isBook&&action!=='paid';
 $('extraLabel').textContent=t(isBook?'NayaPay transaction ID':'Payer name');
 field.value='';field.required=!$('extra').hidden;field.minLength=isBook?6:2;field.maxLength=isBook?80:70;
 dialog.returnValue='';dialog.onclose=async()=>{
  if(dialog.returnValue!=='yes'||!data||locked)return;
  if(isBook)value.transaction=field.value.trim();
  if(action==='paid')value.payer=field.value.trim();
  field.value='';locked=true;requestId++;
  try{await api('action',{action,value});$('status').textContent=t('Saved')}
  catch(code){if(code===401||code===403){lock('Session expired. Sign in again.');return}$('status').textContent=t(code===409?'This entry has changed. Please check again.':'Refresh and check the current status.')}
  finally{locked=false;if(data)await refresh()}
 };dialog.showModal()
 },['approve','confirm','bookPaid','paid'].includes(action)?'primary':['remove','cancel'].includes(action)?'danger':'')
}
$('reports').onclick=()=>choose('reports');
$('lookup').oninput=$('period').onchange=$('kind').onchange=renderReport;
function renderReport(){
 if(!data)return;
 const period=$('period').value,kind=$('kind').value,key=$('lookup').value.trim().toUpperCase();
 const items=period==='future'?data.visits.filter(a=>a.state==='confirmed'):data.history.filter(a=>a.slot>=data.now-Number(period)*86400);
 const matches=items.filter(a=>(kind==='all'||kind===a.mode)&&a.ref.includes(key));
 const money=n=>'PKR '+n.toLocaleString('en-US');
 const sum=rows=>money(rows.reduce((total,r)=>total+r.fee,0));
 const total=el('div',null,'feeTotal');
 total.append(el('small',t('Total fees')),el('strong',sum(matches)),el('span',t('Confirmed bookings')+' · '+matches.length));
 const split=el('div',null,'split');
 for(const mode of ['clinic','online']){
  const subset=matches.filter(a=>a.mode===mode),line=el('div'),meter=el('meter');
  const title=t(mode==='clinic'?'Clinic':'Online');
  meter.max=Math.max(1,matches.length);meter.value=subset.length;meter.setAttribute('aria-label',title);
  line.append(el('b',title+' · '+subset.length),el('span',sum(subset)),meter);split.append(line);
 }
 $('totals').replaceChildren(total,split);
 const list=matches.map(a=>{
  const row=el('article',null,'pastBooking'),when=el('div'),what=el('div');
  when.append(el('b',fmt(a.slot,{day:'numeric',month:'short',year:'numeric'})),el('small',clock(a.slot)));
  what.append(el('b',t(a.mode==='clinic'?'Clinic':'Online')),el('small',a.ref));
  row.append(when,what,el('b',money(a.fee)));return row;
 });
 $('pastRows').replaceChildren(...(list.length?list:[el('p',t('No confirmed bookings match these filters.'),'empty')]));
}
function render(){
 if(!data)return;
 const {visits,reviews,slots,now}=data;
 const ready=data.paymentStatus==='ready';
 $('payments').disabled=!ready;
 $('paymentWarning').hidden=ready;
 $('paymentWarning').textContent=ready?'':t(({missing:'Payments paused. Run Payments.sql in the Supabase SQL Editor, then refresh.',permissions:'Payment access is incomplete. Check the grants and policies in Payments.sql.'})[data.paymentStatus]||'Payment records unavailable. Check the database setup.');
 if(!ready){if(tab==='payments')tab='visits';for(const id of ['cash','events','payList'])$(id).replaceChildren()}
 $('today').textContent=fmt(now,{weekday:'long',day:'numeric',month:'long',year:'numeric'});
 $('sync').textContent=t('Updated')+' '+clock(now)+' PKT';$('expires').textContent=t('Session ends in')+' '+Math.ceil(data.ttl/60)+' '+t('min');
 $('metrics').replaceChildren(...['confirmed','held','blocked','pending'].map(k=>{
 const b=btn(t(k==='pending'?'Pending reviews':names[k]),()=>choose(k==='pending'?'reviews':'visits',k),'metric');
 b.append(el('b',k==='pending'?reviews.filter(x=>!x.visible).length:visits.filter(x=>x.state===k).length));return b
 }));
 $('schedule').hidden=tab!=='visits';$('moderate').hidden=tab!=='reviews';
 $('report').hidden=tab!=='reports';
 if(tab==='reports')renderReport();
 $('ledger').hidden=tab!=='payments';if(tab==='payments')showPayments();
 $('bookOrders').hidden=tab!=='orders';if(tab==='orders')renderOrders();
 for(const v of ['visits','reviews','reports','payments','orders'])$(v).setAttribute('aria-pressed',tab===v);
 $('visibility').value=visibility;$('filter').value=filter;
 const dates=new Map(slots.map(s=>[dateId(s),s]));
 const scroll=$('dates').scrollLeft;
 $('dates').replaceChildren(...[['all',0],...dates].map(([k,s])=>{
 const b=btn(s?dateLabel(s):t('All dates'),()=>{day=k;$('search').value='';render()});
 if(s)b.prepend(el('span',fmt(s,{weekday:'short'})));b.setAttribute('aria-pressed',day===k);return b
 }));
 $('dates').scrollLeft=scroll;
 $('hint').textContent=day==='all'?t('Next 14 clinic days'):fmt(dates.get(day),{weekday:'long',day:'numeric',month:'long'});
 const keyword=$('search').value.trim().toUpperCase(),entries=new Map(visits.map(x=>[x.slot,x]));
 const rows=[];
 for(const slot of slots){
 const a=entries.get(slot),state=a?.state||'available',patient=a&&state!=='blocked';
 if(day!=='all'&&dateId(slot)!==day||filter!=='all'&&filter!==state||keyword&&(!patient||!a.ref.includes(keyword)))continue;
 const row=el('div',null,'row'),time=el('div'),info=el('div'),stateView=el('div'),actions=el('div',null,'tools');
 time.append(el('b',clock(slot)),el('small',dateLabel(slot)));
 stateView.append(el('span',t(names[state]),'tag '+state));
 if(state==='held')stateView.append(el('small',t('Hold until')+' '+clock(a.expires)));
 if(patient)info.append(el('b',t(a.mode==='online'?'Online':'Clinic')+' · PKR '+a.fee.toLocaleString('en-US')),el('small',a.ref));
 const detail=dateLabel(slot)+' · '+clock(slot)+' PKT'+(patient?'\n'+a.ref+' · PKR '+a.fee:'');
 if(state==='held')actions.append(command('confirm',a.ref,detail));
 actions.append(command(patient?'cancel':a?'reopen':'block',a?a.ref:slot,detail));
 row.append(time,stateView,info,actions);rows.push(row)
 }
 $('rows').replaceChildren(...(rows.length?rows:[el('p',t('No matching appointments.'),'empty')]));
 const comments=reviews.filter(r=>visibility==='all'||r.visible===(visibility==='published')).map(r=>{
 const article=el('article',null,'review'),head=el('div',null,'reviewHead'),actions=el('div',null,'tools');
 head.append(el('b','★'.repeat(r.stars)+'☆'.repeat(5-r.stars),'rating'),el('small',dateLabel(r.submitted)+' · '+t(r.visible?'Published':'Pending')));
 const p=el('p',r.body);p.dir='auto';
 actions.append(command(r.visible?'hide':'approve',r.id,r.body),command('remove',r.id,r.body));article.append(head,p,actions);return article
 });
 $('comments').replaceChildren(...(comments.length?comments:[el('p',t('No reviews here yet.'),'empty')]))
}
window.addEventListener('pagehide',()=>lock());window.addEventListener('pageshow',e=>{if(e.persisted)refresh()});
document.addEventListener('visibilitychange',()=>{if(data&&!document.hidden&&!locked)refresh()});
setInterval(()=>{if(data&&!document.hidden&&!locked&&!$('ask').open&&!document.activeElement.closest('#ledger button,#rows,#dates,#comments,#metrics'))refresh()},30000);
let orders=null,orderSeq=0;
Object.assign(urdu,{
'Check slot':'وقت چیک کریں','Book orders':'کتابوں کے آرڈر','Confirm payment':'ادائیگی کی تصدیق','Payer name':'ادائیگی کرنے والے کا نام',
'NayaPay transaction ID':'نیا پے ٹرانزیکشن آئی ڈی','Undo payment entry':'غلط اندراج واپس لیں',
'Undo a mistaken record only. No money moves.':'صرف غلط اندراج واپس لیں۔ رقم منتقل نہیں ہوگی۔',
'Verify PKR 500 in the clinic account. Match the sender, order and transaction before unlocking. A screenshot alone is insufficient.':'کلینک کے اکاؤنٹ میں ۵۰۰ روپے کی تصدیق کریں۔ بھیجنے والے، آرڈر اور ٹرانزیکشن کی تفصیل ملائیں۔ صرف اسکرین شاٹ کافی نہیں۔',
'Name or reference':'نام یا حوالہ','All orders':'تمام آرڈر','No matching orders.':'کوئی آرڈر نہیں ملا۔',
'Orders unavailable. Check Books.sql.':'آرڈر دستیاب نہیں ہیں۔ Books.sql چیک کریں۔',
'Paid in the last 30 days':'گزشتہ ۳۰ دن کی وصولی','Pending for up to 24 hours':'۲۴ گھنٹے تک زیر التوا',
'This booking has a recorded payment. Cancelling leaves the receipt on file.':'اس بکنگ کی ادائیگی محفوظ ہے۔ منسوخی کے بعد بھی ریکارڈ برقرار رہے گا۔'
});
function renderOrders(){
 $('orderQuery').placeholder=t('Name or reference');
 options('orderType',{all:'All orders',pending:'Pending',paid:'Paid'},$('orderType').value||'all');
 if(!orders)return;
 const key=$('orderQuery').value.trim().toUpperCase(),mode=$('orderType').value;
 const matches=orders.filter(x=>(x.buyer+' '+x.ref+' '+x.title).toUpperCase().includes(key)&&(mode==='all'||Boolean(x.paid)===(mode==='paid')));
 const stamp=s=>fmt(s,{day:'numeric',month:'short',year:'numeric'})+' · '+clock(s);
 const rows=matches.map(x=>{
  const row=el('article',null,'payRow'),who=el('div'),state=el('div'),buttons=el('div',null,'tools');
  who.append(el('b',x.buyer),el('small',x.title),el('small',x.ref));
  state.append(el('b',t(x.paid?'Paid':'Pending')+' · PKR '+x.fee,x.paid?'paidText':''),el('small',stamp(x.paid||x.created)),el('small',x.provider==='nayapay'?'NayaPay':'Online'));
  if(!x.paid&&x.provider==='nayapay')buttons.append(command('bookPaid',{ref:x.ref},[x.buyer,x.title,x.ref].join('\n')));
  row.append(who,state,buttons);return row;
 });
 $('bookStats').textContent=t('Paid in the last 30 days')+' · PKR '+orders.reduce((n,o)=>n+(o.paid?o.fee:0),0).toLocaleString('en-US')+' · '+t('Pending for up to 24 hours')+' · '+orders.filter(x=>!x.paid).length;
 $('orderRows').replaceChildren(...(rows.length?rows:[el('p',t('No matching orders.'),'empty')]));
}
async function loadOrders(){
 const id=++orderSeq;
 try{const items=await api('orders');if(id===orderSeq&&data){orders=items;renderOrders()}}
 catch(code){if(id!==orderSeq||!data)return;if(code===401||code===403){lock();return}orders=null;$('bookStats').textContent='';$('orderRows').replaceChildren(el('p',t('Orders unavailable. Check Books.sql.'),'empty'))}
}
$('orderQuery').oninput=$('orderType').onchange=renderOrders;
$('orders').onclick=()=>{choose('orders');loadOrders()};

language();refresh();
