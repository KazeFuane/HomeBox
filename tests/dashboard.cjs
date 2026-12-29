// Test the actual JS callbacks with a small DOM fixture. Run with Node 20+.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const base = __dirname+'/../gateway/static/';
const html = fs.readFileSync(base+'index.html','utf8');
const code = fs.readFileSync(base+'app.js','utf8');
const flush = () => new Promise(resolve=>setImmediate(resolve));

class Element {
  constructor(){
    this.classList={toggle(){}};
    this.style={};
    this.children=[];
    this.dataset={};
    this.attrs={};
  }
  set innerHTML(v){this.content=v;if(v.includes('</time>'))this.children=[{}, {}, {}]}
  setAttribute(k,v){this.attrs[k]=v}
  removeAttribute(k){delete this.attrs[k];delete this[k]}
  get lastChild(){return this.children.at(-1)}
  querySelector(){return this.child??=new Element()}
  replaceChildren(...children){this.children=children}
  append(c){this.children.push(c)}
  focus(){}
  showModal(){this.visible=true}
  close(){this.visible=false}
}
async function run(preview, funnel=false){
  let state=401;
  const els = Object.fromEntries([...html.matchAll(/ id="(.*?)"/g)].map(m=>[m[1],new Element()]));
  const signout=new Element(),activity=new Element();
  activity.dataset.page='activity';
  const document={
    getElementById:id=>{assert.ok(els[id],id);return els[id]},
    querySelectorAll:q=>q==='.signout'?[signout]:q==='[data-page]'?[activity]:[],
    createElement:()=>new Element(),addEventListener(){}
  };
  const calls=[];
  const fetch=async (url, options)=>{
    calls.push(url);
    assert(!preview);
    if(url==='/api/login'){
      if(funnel)assert.equal(JSON.parse(options.body).code,'012345');
      state=200;
    }
    return {status:state,headers:{get:()=>funnel?'totp':'password'},ok:state===200,
      json:async()=>({online:true,mode:funnel?'funnel':'local',remote:funnel,events:[{time:Date.now(),title:'Browser online'}]})};
  };
  const window={addEventListener(){},scrollTo(){}};
  const ctx={window,document,fetch,performance,AbortSignal,setTimeout,clearTimeout};
  vm.runInNewContext(preview?code.replace('const preview = false;','const preview = true;'):code,ctx);
  await flush();
  if(preview){
    assert.equal(els.dashboard.hidden,false);
    assert.equal(els.value.textContent,18);
    els.open.onclick({preventDefault(){}});
    assert(els.info.visible);
    assert.equal(calls.length,0);
  }else{
    assert.equal(els.login.hidden,false);
    assert.equal(els.code.required,funnel);
    if(funnel)els.code.value='012345';
    els.password.value='fixture';
    await els.unlock.onsubmit({preventDefault(){}});
    assert.equal(els.dashboard.hidden,false);
    assert.equal(els.open.href,'/browser/');
    assert.equal(els.access.textContent,funnel?'Funnel + 2FA':'Local only');
    assert.equal(els.code.value,'');
    assert.equal(els.latest.children.length,1);
    activity.onclick();
    assert.equal(els.activity.hidden,false);
    els.newTab.checked=true;
    els.newTab.onchange();
    assert.equal(els.open.target,'_blank');
    await signout.onclick();
    assert.equal(els.dashboard.hidden,true);
    assert.deepEqual(calls,['/api/status','/api/login','/api/status','/api/logout']);
  }
}
(async()=>{await run(true);await run(false);await run(false,true);console.log('Preview, local and remote dashboard callbacks passed')})();
