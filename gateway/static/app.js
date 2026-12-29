(()=>{
'use strict';
const preview = false;
const $ = id => document.getElementById(id);
const icons = {
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 activity:'M3 19V9m6 10V4m6 15v-7m6 7V6',
 settings:'M10 2h4l.6 2.4 2.1 1.2 2.4-.6 2 3.5-1.7 1.8v3.4l1.7 1.8-2 3.5-2.4-.6-2.1 1.2L14 22h-4l-.6-2.4-2.1-1.2-2.4.6-2-3.5 1.7-1.8v-3.4L2.9 8.5l2-3.5 2.4.6 2.1-1.2z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4.5 2.6Q12 12.5 12 14 M12 17h.01',
 down:'m6 9 6 6 6-6', right:'M4 12h16m-6-6 6 6-6 6', launch:'M6 18 18 6M7 6h11v11',
 monitor:'M4 3h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V5q0-2 2-2z M12 17v4m-4 0h8',
 home:'M3 10 12 3l9 7v11h-6v-7H9v7H3z',drive:'M3 13 6 4h12l3 9v7H3z M3 13h18M6 16.5h.1m3 0h.1',
 shield:'M12 2 3.5 5v6Q4 18 12 22q8-4 8.5-11V5z M9 12l2 2 4-4',
 pulse:'M2 12h5l3-9 4 18 3-9h5',
 refresh:'M21 10a9 9 0 0 0-15-5L3 8m0-5v5h5M3 14a9 9 0 0 0 15 5l3-3m0 5v-5h-5',
 history:'M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3 2',
 exit:'M10 3H4v18h6m-1-9h12m-5-5 5 5-5 5',x:'M6 6l12 12M18 6 6 18',
 eye:'M2 12Q12-4 22 12 12 28 2 12zM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 signal:'M4 20v-3m5 3v-7m5 7V9m5 11V4',check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
 login:'M14 3h6v18h-6M3 12h12m-5-5 5 5-5 5'
};
function svg(name){
 return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[name]+'"/></svg>';
}
document.querySelectorAll('[data-i]').forEach(el=>el.innerHTML=svg(el.dataset.i));
let needCode=false,mode='local',timer,busy=false,signedIn=false,remote=false,points=[],current=0;
const example=[22,24,20,21,19,23,22,25,24,28,23,24,19,18,21,20,26,23,22,24,21,28,24,36,26,25,29,24,20,21,18,19,22,25,23,22,26,24,30,23,21,23,19,20,18,22,21,24,21,23,21,19,21,20,25,22,24,20,19,18];
const demoEvents=['Browser opened','Signed in','Browser online','Dashboard started'].map((title,i)=>({title,time:Date.now()-[4,6,126,127][i]*60000}));
function dialog(title,...copy){
 $('dialogTitle').textContent=title;$('message').replaceChildren();
 for(const text of copy){const p=document.createElement('p');p.textContent=text;$('message').append(p)}
 $('info').showModal();
}
$('close').onclick=()=>$('info').close();
document.querySelectorAll('.help').forEach(b=>b.onclick=()=>dialog('Using HomeBox',
 'Start Docker Desktop on your home PC and run Start.cmd. The launcher shows your private password. On Mac or Linux, run sh start.sh.',
 'Keep your PC awake and Docker running. Closing the viewer leaves Chromium open. Bookmark important tabs before stopping the container.',
 'The default setup works on your home PC only. To connect from another network, run Remote.cmd on the home PC. Remote-Check.cmd shows your assigned address. Use Remote-Off.cmd to disconnect it.'));
function menu(show){$('menu').hidden=!show;$('profile').setAttribute('aria-expanded',String(show))}
$('profile').onclick=()=>menu($('menu').hidden);
document.addEventListener('click',e=>{if(!e.target.closest('#profile'))menu(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape')menu(false)});
function page(name){
 for(const key of ['overview','activity','settings'])$(key).hidden=key!==name;
 document.querySelectorAll('nav button').forEach(b=>{
   b.classList.toggle('current',b.dataset.page===name);
   if(b.dataset.page===name)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
 });
 window.scrollTo(0,0);
}
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>page(b.dataset.page));
function prefs(save){
 try{
  const key=preview?'hb-demo':'hb-preferences';
  if(save)localStorage.setItem(key,JSON.stringify([$('newTab').checked,$('interval').value]));
  const v=JSON.parse(localStorage.getItem(key));
  if(v && ['5','15','60','0'].includes(v[1])){ $('newTab').checked=v[0];$('interval').value=v[1] }
 }catch{}
 $('open').target=$('newTab').checked?'_blank':'_self';schedule();
}
function schedule(){
 clearTimeout(timer);
 const seconds=Number($('interval').value);
 if(seconds && signedIn && !document.hidden)timer=setTimeout(check,seconds*1000);
}
$('newTab').onchange=$('interval').onchange=()=>prefs(true);
prefs(false);
function events(list){
 for(const [id,max] of [['latest',3],['history',80]]){
  const rows=list.slice(0,max).map(({title,time})=>{
   const el=document.createElement('div');el.className='event';
   const type={'Signed in':'login','Signed out':'exit','Browser opened':'launch','Browser online':'check','Dashboard started':'monitor'}[title]||'pulse';
   el.innerHTML='<i>'+svg(type)+'</i><span></span><time></time>';
   el.children[1].textContent=title;
   const date=new Date(time),mins=Math.floor((Date.now()-time)/60000);
   el.lastChild.textContent=id==='history'?date.toLocaleString():mins<1?'Just now':mins<60?mins+' min ago':date.toLocaleString([],{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
   el.lastChild.title=date.toLocaleString();return el;
  });$(id).replaceChildren(...rows)
 }
}
function chart(){
 const data=points.map(p=>p.ms), v=data.at(-1);
 const bottom=Math.max(0,Math.min(...data)-5),range=Math.max(15,Math.max(...data)-bottom+4);
 const y=n=>+(70-64*(n-bottom)/range).toFixed(2);
 const path=data.map((n,i)=>(i?'L':'M')+(data.length===1?457:3+454*i/(data.length-1))+','+y(n)).join(' ');
 $('area').setAttribute('d',data.length>1?path+'L457 76H3Z':'');
 $('line').setAttribute('d',path);$('tip').setAttribute('cy',y(v));
 const seconds=Math.round((Date.now()-points[0].time)/1000);
 $('span').textContent=seconds<1?'First check':seconds<60?seconds+' sec ago':Math.round(seconds/60)+' min ago';
 $('value').textContent=v;
 $('quality').innerHTML='<i>'+svg('signal')+'</i>'+(v<=60?'Excellent':v<=140?'Good':v<=250?'Fair':'Slow');
}
function status(online,lost=false){
 $('status').classList.toggle('off',!online);
 $('status').querySelector('b').textContent=online?'Browser online':lost?'Connection lost':'Viewer offline';
 $('subtitle').textContent=online?'Pick up where you left off in Chromium.':lost?'Check your connection and try again.':'Wait for Chromium to start, then check again.';
 $('open').setAttribute('aria-disabled',String(!online));
 if(online)$('open').href=preview?'#preview':'/browser/';
 else{
  $('open').removeAttribute('href');$('value').textContent='—';$('quality').textContent='Unavailable';
  $('span').textContent='Waiting for viewer';points=[];$('line').setAttribute('d','');$('area').setAttribute('d','');
 }
 $('tip').style.visibility=online?'visible':'hidden';
}
$('open').onclick=e=>{
 if(preview){e.preventDefault();dialog('Open your home browser','This preview uses sample data. To use your own Chromium session, extract the HomeBox ZIP, start Docker Desktop and run Start.cmd on your home PC.','Sign in at http://127.0.0.1:8787. Open browser will take you to your running Chromium session.')}
};
function showLogin(){
 $('second').hidden=!needCode;
 $('code').required=needCode;
 $('code').value='';
 signedIn=false;current++;clearTimeout(timer);points=[];menu(false);
 $('login').hidden=false;$('dashboard').hidden=true;$('password').value='';$('password').type='password';$('eye').setAttribute('aria-label','Show password');$('password').focus();
 page('overview');
}
async function check(){
 if(busy)return;
 const generation=current;
 busy=true;
 $('refresh').disabled=true;
 const start=performance.now();
 try{
  let info;
  if(preview){
   info={online:true,remote:false,events:demoEvents};
   if(!points.length)points=example.slice(0,-1).map((ms,i)=>({ms,time:Date.now()-5000*(example.length-i-1)}));
  }else{
   const r=await fetch('/api/status',{cache:'no-store',signal:AbortSignal.timeout(6500)});
   if(generation!==current)return;
   if(r.status===401){needCode=r.headers?.get('X-HomeBox-Auth')==='totp';showLogin();return}
   if(!r.ok)throw Error();
   info=await r.json();
  }
  if(generation!==current)return;
  const ms=preview?(points.length===59?18:example[Math.floor(Math.random()*example.length)]):Math.max(1,Math.round(performance.now()-start));
  signedIn=true;remote=info.remote;
  mode=info.mode || 'local';needCode=mode==='funnel';
  const name=info.name||'HomeBox';
  $('owner').textContent=$('accountName').textContent=name;
  $('initial').textContent=name.charAt(0);
  $('login').hidden=true;$('dashboard').hidden=false;
  $('demo').hidden=!preview;
  $('access').textContent=mode==='funnel'?'Funnel + 2FA':remote?'Cloudflare Access':'Local only';
  $('methodLabel').textContent=mode==='funnel'?'Two-factor sign-in':'Private access';
  $('foot').textContent=preview?'Preview with sample data':remote?'Remote connection':'Local connection';
  const h=new Date().getHours();$('greeting').textContent='Good '+(h<12?'morning':h<18?'afternoon':'evening')+', '+name;
  status(info.online);events(info.events);
  if(info.online){points.push({ms,time:Date.now()});points=points.slice(-60);chart()}
 }catch{
  if(generation!==current)return;
  if(signedIn)status(false,true);
  else{showLogin();$('error').textContent='Unable to reach HomeBox. Check Docker and reload.'}
 }finally{
  busy=false;$('refresh').disabled=false;schedule();
 }
}
$('refresh').onclick=()=>{
 $('refresh').animate([{transform:'rotate(0)'},{transform:'rotate(360deg)'}],{duration:500});
 check();
};
document.addEventListener('visibilitychange',()=>{if(!document.hidden && signedIn)check();else schedule()});
window.addEventListener('pageshow',e=>{if(e.persisted)check()});
$('eye').onclick=()=>{
 const show=$('password').type==='password';$('password').type=show?'text':'password';$('eye').setAttribute('aria-label',show?'Hide password':'Show password');
};
$('unlock').onsubmit=async e=>{
 e.preventDefault();$('submit').disabled=true;$('error').textContent='';
 try{
  const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:$('password').value,code:$('code').value})});
  $('password').value='';$('code').value='';
  if(!r.ok){$('error').textContent=r.status===429?'Too many attempts. Wait one minute.':r.status===401?(needCode?'Check your password and try a new six-digit code.':'Incorrect password. Try again.'):'Access denied. Check the address and sign in again.';return}
  await check();
  if(!signedIn && !$('error').textContent)$('error').textContent='Allow cookies and use the address from the launcher.';
 }catch{$('error').textContent='Unable to connect. Check that HomeBox is running.'}
 finally{$('submit').disabled=false}
};
document.querySelectorAll('.signout').forEach(b=>b.onclick=async()=>{
 if(preview){dialog('Preview account','The preview has no active session. In HomeBox, signing out disconnects your viewer and keeps Chromium running.');return}
 try{
  const r=await fetch('/api/logout',{method:'POST'});
  if(!r.ok && r.status!==401)throw Error();
  showLogin();
  if(mode==='cloudflare')location.replace('/cdn-cgi/access/logout');
 }catch{dialog('Sign-out failed','Reconnect and try again. If you cannot reconnect, stop HomeBox on your home PC.')}
});
check();
})();
