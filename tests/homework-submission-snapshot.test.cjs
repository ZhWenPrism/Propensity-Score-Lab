const test=require("node:test"),assert=require("node:assert/strict"),vm=require("node:vm");
const fs=require("node:fs"),path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"../roxadustat/homework.js"),"utf8");

function harness(post){
  const elements=new Map(),received=[];let saves=0,renders=0;
  const document={getElementById(id){
    if(!elements.has(id))elements.set(id,{value:"Original Name",textContent:"",disabled:false,
      addEventListener(){},scrollIntoView(){},focus(){}});
    return elements.get(id);
  }};
  const state={agency:"fda",decisions:{fda:{ndd:"approve",dd:"reject",rm:["label"],reason:"Original decision"}},
    hw:{answers:{q1:{layers:["evidence"],reason:"Original answer explanation"}}}};
  const context={document,state,$:id=>document.getElementById(id),confirm:()=>true,
    save(){saves++;},HOMEWORK:[{id:"q1",title:"Example"}],NDD_ANALYSES:[],DD_ANALYSES:[],
    AGENCIES:{fda:{name:"Agency",short:"A",when:"Example"}},
    DECISIONS:{approve:"Approve",reject:"Reject"},RISK_TOOLS:{label:"Label"},LAYERS:{evidence:"Evidence"},
    AbortController,setTimeout,clearTimeout,Date,
    fetch:async(url,options)=>{
      if(url==="api/health")return {ok:true,json:async()=>({ok:true})};
      received.push(JSON.parse(options.body));return post(options);
    },onRender(){renders++}};
  const view=vm.runInNewContext(source+'\napiOnline=true;renderHomework=()=>onRender();({submitHomework,hw,homeworkText})',context);
  return {view,state,received,document,counts:()=>({saves,renders})};
}
const success=()=>({ok:true,json:async()=>({ok:true})});

test("duplicate and completed submissions do not create additional requests",async()=>{
  const pending=[];
  const h=harness(()=>new Promise(resolve=>pending.push(resolve)));
  const first=h.view.submitHomework(),second=h.view.submitHomework();
  pending.forEach(resolve=>resolve(success()));
  await Promise.all([first,second]);
  const extra=h.view.submitHomework();
  pending.forEach(resolve=>resolve(success()));
  await extra;
  assert.equal(h.received.length,1);
  assert.equal(h.view.hw().submitted,true);
});

test("accepted homework and downloaded receipts use the submitted snapshot",async()=>{
  let finish;
  const h=harness(()=>new Promise(resolve=>{finish=resolve;}));
  const pending=h.view.submitHomework();
  h.view.hw().name="Edited Name";
  h.view.hw().answers.q1.reason="Edited answer explanation";
  h.state.decisions.fda.reason="Edited decision";
  finish(success());await pending;
  assert.equal(h.view.hw().name,"Original Name");
  assert.equal(h.view.hw().answers.q1.reason,"Original answer explanation");
  h.state.decisions.fda.reason="Changed after submission";
  const text=h.view.homeworkText();
  assert.match(text,/Original Name/);
  assert.match(text,/Original answer explanation/);
  assert.match(text,/Original decision/);
  assert.doesNotMatch(text,/Edited|Changed after/);
});

test("a response from a replaced exercise cannot save or rerender the new one",async()=>{
  let finish;
  const h=harness(()=>new Promise(resolve=>{finish=resolve;}));
  const pending=h.view.submitHomework();
  h.state.hw={started:true,answers:{}};
  finish(success());await pending;
  assert.equal(h.view.hw().submitted,false);
  assert.deepEqual(h.counts(),{saves:0,renders:0});
});

test("older saved homework without a snapshot can still be downloaded",()=>{
  const h=harness(success);
  Object.assign(h.view.hw(),{name:"Legacy Name",submitted:true,submittedAt:"2026-12-01T00:00:00Z"});
  assert.match(h.view.homeworkText(),/Legacy Name/);
});
