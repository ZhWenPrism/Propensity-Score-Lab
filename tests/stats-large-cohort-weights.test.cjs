const assert=require("node:assert/strict"),test=require("node:test");
const {outcomeAnalysis}=require("./load-statistics.cjs")();

test("large weighted cohorts do not exceed the JavaScript argument limit",()=>{
  const treated={treated:1,time:1,death:0},control={treated:0,time:1,death:0};
  const cohort=Array.from({length:150000},(_,i)=>i%2?treated:control);
  const result=outcomeAnalysis(cohort,Array(cohort.length).fill(1));
  assert.equal(result.maxWeight,1);
  assert.equal(result.nUsed,150000);
  assert.equal(result.essT,75000);
  assert.equal(result.essC,75000);
});

test("maximum weights retain the existing result for ordinary cohorts",()=>{
  const cohort=Array.from({length:6},(_,i)=>({treated:i%2,time:i+1,death:0}));
  const result=outcomeAnalysis(cohort,[1,3,2,5,4,0]);
  assert.equal(result.maxWeight,5);
  assert.equal(result.nUsed,5);
});
