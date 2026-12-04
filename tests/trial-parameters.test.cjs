const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../roxadustat/sim.js'),'utf8');
const view=vm.runInNewContext(source+'\n({simulateTrial,simulateMany})');
test('invalid simulation parameters fail before allocating a cohort',()=>{
 for(const params of [{nPerArm:0},{nPerArm:1.5},{years:0},{trueHR:NaN},{postMult:-1},
                       {pHigh:1.1},{dropPlaHigh:-.1},{rateLow:Infinity},{stopMax:-1},{typo:2}])
  assert.throws(()=>view.simulateTrial(params,7),{name:'RangeError'});
 for(const seed of [-1,1.5,NaN]) assert.throws(()=>view.simulateTrial({},seed),{name:'RangeError'});
});
test('empty or fractional repetition budgets cannot return a false summary',()=>{
 for(const reps of [0,-1,1.5,Infinity]) assert.throws(()=>view.simulateMany({nPerArm:20},7,reps),{name:'RangeError'});
 assert.throws(()=>view.simulateMany({},Number.MAX_SAFE_INTEGER,2),{name:'RangeError'});
});
test('valid seeded trials and boundary probabilities retain reproducibility',()=>{
 const params={nPerArm:200,pHigh:0,dropPlaHigh:1,dropPlaLow:0,dropRoxHigh:0,dropRoxLow:1};
 const first=JSON.stringify(view.simulateTrial(params,7));
 assert.equal(JSON.stringify(view.simulateTrial(params,7)),first);
 const repeated=view.simulateMany({nPerArm:200},7,2);
 assert.equal(repeated.reps,2);
 assert.ok(Number.isFinite(repeated.onStudy.hr));
});
