const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../roxadustat/homework.js'),'utf8');
function setup(health){
 const elements=new Map();
 const element=()=>({value:'Synthetic Student',textContent:'',disabled:false,addEventListener(){},scrollIntoView(){},focus(){}});
 const document={getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);}};
 const state={agency:'fda',decisions:{},hw:{answers:{q1:{layers:['evidence'],reason:'A complete reason'}}}};
 let calls=0;
 const view=vm.runInNewContext(source+'\n({submitHomework,checkApi,hw})',{
  document,state,$:id=>document.getElementById(id),save(){},renderHomework(){},confirm:()=>true,
  HOMEWORK:[{id:'q1'}],NDD_ANALYSES:[],DD_ANALYSES:[],Date,AbortController,setTimeout,clearTimeout,
  fetch:url=>url==='api/health'?(calls++,health):Promise.resolve({ok:false})
 });
 return {view,elements,calls:()=>calls};
}
test('a pending successful health check keeps a failed online submission editable',async()=>{
 let resolve;const health=new Promise(r=>resolve=r),ctx=setup(health);
 ctx.view.checkApi();const submitting=ctx.view.submitHomework();
 await new Promise(r=>setImmediate(r));
 try{
  assert.equal(ctx.view.hw().submitted,false);
  assert.equal(ctx.elements.get('hw-submit').disabled,true);
 }finally{resolve({ok:true,json:async()=>({ok:true})});}
 await submitting;
 assert.equal(ctx.view.hw().submitted,false);
 assert.equal(ctx.elements.get('hw-submit').disabled,false);
 assert.match(ctx.elements.get('hw-msg').textContent,/重试/);
});
test('unavailable endpoints retain the existing downloadable submission path',async()=>{
 const ctx=setup(Promise.resolve({ok:false}));await ctx.view.submitHomework();
 assert.equal(ctx.view.hw().submitted,true);assert.equal(ctx.view.hw().online,false);
});
test('concurrent status checks share one request',async()=>{
 let resolve;const ctx=setup(new Promise(r=>resolve=r));
 const first=ctx.view.checkApi(),second=ctx.view.checkApi();
 assert.equal(ctx.calls(),1);assert.equal(first,second);
 resolve({ok:false});await first;
});
