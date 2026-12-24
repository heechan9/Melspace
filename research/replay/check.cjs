// Run without a browser. Use only the pinned summary data and a synthetic ticket list.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {join} = require('node:path');
const {select,build,optionalTrial} = require('./lab.js');
const names=['fusion','time_budget','rechecks','point_models','external'];
const reports=Object.fromEntries(names.map(k=>[k,require('../../results/channels/'+k+'.json')]));
const bytes=JSON.stringify(reports);
const digest=createHash('sha256').update(bytes).digest('hex');
const runtime=fs.readFileSync(join(__dirname,'lab.js'),'utf8');
assert(runtime.includes("assert(hash==='"+digest+"')"));
const dist=process.argv[2];
assert(dist && process.argv.length===3, 'Pass a deployment directory or --source-only');
if(dist!=='--source-only'){
  const published=fs.readFileSync(join(dist,'assets','lab.json'));
  assert.equal(createHash('sha256').update(published).digest('hex'),digest);
  assert.equal(fs.readFileSync(join(dist,'lab.js'),'utf8'),runtime);
  console.log('Verified host asset and runtime');
}else console.log('Source only, host files not checked');
const queue=Array.from({length:100},(_,i)=>({active:2,events:['A#'+i]}));
const expensive=[{active:3200,events:[]},...queue];
assert.equal(select([queue,queue,expensive],'30',99).selected[2].length,0);
assert.equal(select([queue,queue,expensive],'count',99).selected[2].length,99);
assert.equal(select([queue,queue,queue],'30',99).selected[2].length,99);
const pool={A:{group:'stress',votes:new Uint8Array(4)}};
const data={channels:{A:{methods:{ewma:{score:{},alarms:[[1,3]]}}}}};
const union=build(pool,data,()=>({rounds:[]})).combined;
assert.deepEqual([...union.A.votes],[0,1,1,1]);
assert.deepEqual([...pool.A.votes],[0,0,0,0]);
data.channels.A.methods.ewma.alarms=[[1,4]];
assert.throws(()=>build(pool,data,()=>({})));
console.log('Verified report bundle and synthetic selection boundaries',digest);

const {comparison,figure}=require('./report.js');
const reviews=require('../../results/channels/review_allocation.json');
assert.equal(createHash('sha256').update(fs.readFileSync(join(__dirname,'../../results/channels/review_allocation.json'))).digest('hex'),
  'ce32060d1c6d4fd0c090fa06713ac151301a08fff32cdb2fc1076efaf25b2125');
if(dist!=='--source-only'){
  for(const file of ['report.js','trial.js'])assert.deepEqual(fs.readFileSync(join(dist,file)),fs.readFileSync(join(__dirname,file)));
}
const broken=structuredClone(reports);
broken.time_budget.by_overhead['30'].fusion.after.reviewed++;
assert.throws(()=>comparison(broken,reviews));
assert.throws(()=>figure(reports,reviews,'invalid'));
assert.equal(optionalTrial(undefined,[],{},{}),false);
assert.equal(optionalTrial(()=>{throw Error('No samples');},[],{},{}),false);
assert.equal(optionalTrial(()=>{},[],{},{}),true);
const trial=require('./trial.js');
const mock=Array.from({length:18},(_,start)=>({id:'x',start,active:1}));
const votes={x:{votes:new Uint8Array(100).fill(1)}};
const tasks=trial.sample([mock,mock],[votes,votes],()=>0.5);
assert.equal(new Set(tasks.map(t=>t.start)).size,12);
assert.equal(tasks.filter(t=>t.arm===0).length,6);
assert(tasks.every(t=>!t.restart && t.bits.length===50));
assert.throws(()=>trial.sample([[],[]],[{},{}]));
assert.deepEqual(trial.stats([{arm:0,choice:null,ms:1},{arm:0,choice:true,restart:true,ms:200}]),
  [{arm:0,n:1,correct:1,mean_ms:200},{arm:1,n:0,correct:0,mean_ms:null}]);

// Match the public and hosted explanations against the independent study.
const aws=require('../../results/channels/aws_review.json');
const files=Object.values(aws.files);
assert.equal(files.length,17);
assert.equal(files.filter(f=>!f.hold).length,9);
assert.equal(files.filter(f=>f.ewma).length,8);
assert.equal(files.reduce((n,f)=>n+f.all_windows,0),30);
assert.equal(files.reduce((n,f)=>n+(f.test_windows?.length||0),0),aws.events);
assert.equal(aws.events,11);
assert.deepEqual(aws.sizes,[221,221,301]);
const pages=[join(__dirname,'section.html')];
if(dist!=='--source-only')pages.push(join(dist,'index.html'));
for(const page of pages){
  const html=fs.readFileSync(page,'utf8').replace(/\s+/g,' ');
  for(const [mode,key,counts] of [
    ['count',aws.k+'건씩',[99,99,99]],
    ['fraction',aws.k20+'건씩',[45,45,45]],
    ['time','가상 '+aws.seconds.toLocaleString('en-US')+'초',[99,100,55]]
  ]){
    const c=aws.comparisons[mode];
    assert.deepEqual(c.reviewed,counts);
    assert.deepEqual(c.found,c.events.map(ids=>new Set(ids).size));
    assert(html.includes(key+' · '+c.found.map(n=>n+' / '+aws.events).join(' → ')));
  }
}
assert.deepEqual(aws.comparisons.count.events[1],aws.comparisons.count.events[2]);
const langs=process.env.MELSPACE_LANG||'both';
assert(['ko','en','both'].includes(langs),'MELSPACE_LANG must be ko, en or both');
const generated={};
for(const lang of ['ko','en']){
  const svg=figure(reports,reviews,lang);
  assert.equal(/[가-힣]/.test(svg),lang==='ko');
  const pairs=Array.from(svg.matchAll(/>([0-9]+) \/ ([0-9]+)<\/text>/g),m=>[Number(m[1]),Number(m[2])]);
  assert.deepEqual(pairs,[[17,67],[22,67],[26,67],[17,67],[22,67],[15,67]]);
  const posted=join(__dirname,'../../docs/figures/MelSpace_NASA_'+lang+'.svg');
  generated[lang]=svg+'\n';
  assert.equal(fs.readFileSync(posted,'utf8').replaceAll('\r\n','\n'),generated[lang],'Stale published figure: '+lang);
}
for(const lang of langs==='both'?['ko','en']:[langs]){
  const dir=process.env.MELSPACE_OUTPUT||join(__dirname,'../../results/local-reports');
  fs.mkdirSync(dir,{recursive:true});
  const path=join(dir,'MelSpace_NASA_'+lang+'.svg');
  fs.writeFileSync(path,generated[lang]);
  console.log('Verified and wrote',path);
}
