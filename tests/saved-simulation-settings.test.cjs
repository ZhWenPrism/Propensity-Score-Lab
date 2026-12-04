const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../roxadustat/app.js'),'utf8').split('const save =')[0];
function restore(saved){return JSON.parse(vm.runInNewContext(source+'\nJSON.stringify(state)',{
 document:{getElementById(){}},localStorage:{getItem:()=>JSON.stringify(saved)}
}));}
test('partial saved simulation settings receive missing defaults and keep homework',()=>{
 const saved={sim:{seed:9},hw:{name:'Synthetic Student',answers:{q1:{layers:['evidence'],reason:'A complete reason'}}}};
 const state=restore(saved);
 assert.deepEqual(state.sim,{trueHR:1,dropPlaHigh:.85,postMult:1,seed:9});
 assert.deepEqual(state.hw,saved.hw);
});
test('null arrays and invalid numeric settings cannot break the simulation controls',()=>{
 for(const sim of [null,[],{trueHR:'1.2',dropPlaHigh:2,postMult:-1,seed:1.5}]){
  assert.deepEqual(restore({sim}).sim,{trueHR:1,dropPlaHigh:.85,postMult:1,seed:1});
 }
});
test('complete valid settings and decision records keep their values',()=>{
 const saved={sim:{trueHR:1.3,dropPlaHigh:.4,postMult:1.5,seed:0},agency:'ema',decisions:{ema:{reason:'Saved decision'}}};
 const state=restore(saved);
 assert.deepEqual(state.sim,saved.sim);assert.deepEqual(state.decisions,saved.decisions);
});
