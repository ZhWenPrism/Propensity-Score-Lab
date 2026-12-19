const assert=require('node:assert/strict'),test=require('node:test');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../roxadustat/homework.js'),'utf8');
test('saved receipts retain their submitted questions after the question bank changes',()=>{
  const submitted={name:'Example',agency:'fda',client_time:'2026-12-19T00:00:00Z',
    decision:{reason:'Original decision'},answers:[{id:'old-question',layers:['evidence'],reason:'Original answer'}]};
  const state={agency:'fda',decisions:{},hw:{submission:submitted,answers:{},name:'Example'}};
  const element={addEventListener(){}};
  const context={state,document:{getElementById:()=>element},HOMEWORK:[{id:'new-question',title:'New task'}],
    AGENCIES:{fda:{name:'Agency',when:'Example'}},DECISIONS:{},RISK_TOOLS:{},LAYERS:{evidence:'Evidence'}};
  const receipt=vm.runInNewContext(source+'\nhomeworkText();',context);
  assert.match(receipt,/old-question/);
  assert.match(receipt,/Original answer/);
  assert.doesNotMatch(receipt,/New task|new-question/);
});
