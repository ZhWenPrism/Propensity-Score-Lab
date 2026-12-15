const assert=require("node:assert/strict"),test=require("node:test");
const {makeMatches}=require("./load-statistics.cjs")();

function reference(cohort){
  const candidates=[];
  cohort.forEach((p,t)=>{if(p.treated)cohort.forEach((q,c)=>{
    if(!q.treated)candidates.push([0,t,c]);});});
  candidates.sort((a,b)=>cohort[a[1]].subject_id-cohort[b[1]].subject_id ||
    cohort[a[2]].subject_id-cohort[b[2]].subject_id || a[1]-b[1] || a[2]-b[2]);
  const used=new Set(),pairs=[];
  for(const [distance,t,c] of candidates){
    if(used.has(t)||used.has(c))continue;
    used.add(t);used.add(c);pairs.push([t,c,distance]);
  }
  return pairs;
}

test("constant propensity matches retain greedy ordering with repeated identifiers",()=>{
  for(let seed=0;seed<20;seed++){
    const cohort=Array.from({length:31},(_,i)=>({treated:(i+seed)%3===0?1:0,subject_id:(i*7+seed)%13}));
    const result=makeMatches(cohort,cohort.map(()=>.3));
    assert.deepEqual(Array.from(result.pairs,p=>Array.from(p)),reference(cohort));
  }
});

test("constant logits avoid enumerating every treatment-control pair",()=>{
  const cohort=Array.from({length:800},(_,i)=>({treated:i%2,subject_id:i}));
  let reads=0;
  const values=new Proxy(cohort.map(()=>.3),{get(target,key,receiver){
    if(typeof key==="string"&&/^\d+$/.test(key))reads++;
    return Reflect.get(target,key,receiver);
  }});
  assert.equal(makeMatches(cohort,values).pairs.length,400);
  assert.ok(reads<100000,"constant propensity matching should not perform a quadratic candidate scan");
});
