const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const sim=fs.readFileSync(path.join(__dirname,'../roxadustat/sim.js'),'utf8');
const model=vm.runInNewContext(sim+'\n({coxHR})');
const app=fs.readFileSync(path.join(__dirname,'../roxadustat/app.js'),'utf8').split('// ---- Board 1')[0];
const plot=vm.runInNewContext(app+'\n({forest})',{
 document:{getElementById:()=>({}),addEventListener(){}},localStorage:{getItem:()=>null}
});
test('no events or no treatment contrast cannot produce a neutral hazard-ratio estimate',()=>{
 for(const args of [[[1,2],[0,0],[0,1]],[[1,2],[1,1],[0,0]],[[],[],[]]]){
  const result=model.coxHR(...args);
  assert.ok(Object.values(result).every(Number.isNaN));
 }
});
test('unestimable intervals never create NaN or infinite forest coordinates',()=>{
 const html=plot.forest([{label:'No events',hr:NaN,lo:NaN,hi:NaN},
                         {label:'No contrast',hr:1,lo:0,hi:Infinity}],{refs:[{x:1},{x:Infinity}],truth:Infinity});
 assert.doesNotMatch(html,/NaN|Infinity/);
 assert.doesNotMatch(html,/class="ci |class="pt /);
 assert.match(html,/No events/);
});
test('balanced event risks retain the finite Cox estimate and plotted interval',()=>{
 const result=model.coxHR([1,1,2,2],[1,1,1,1],[0,1,0,1]);
 assert.equal(result.hr,1);
 assert.ok(Math.abs(result.lo-Math.exp(-1.96))<1e-12);
 const html=plot.forest([{label:'Balanced',...result}],{clickable:false});
 assert.match(html,/class="ci /);assert.match(html,/class="pt /);assert.doesNotMatch(html,/NaN|Infinity/);
});
