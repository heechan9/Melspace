/* Project aggregates only. No channel names, alarm timelines or session data. */
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const read=name=>require('../results/channels/'+name+'.json');
const base=read('review_allocation').groups.stress, combo=read('fusion');
const aws=read('aws_review'), t=read('time_budget').by_overhead;
const out=path.join(__dirname,'site');
function row(total,checked,found,more,lost,seconds=0) {
  for(const n of [total,...checked,...found,more,lost,seconds])assert(Number.isSafeInteger(n)&&n>=0);
  assert.equal(found[1]+more-lost,found[2]);
  assert(found.every(n=>n<=total));
  return {total,checked,found,more,lost,seconds};
}
const n=base.budgets['20'], nasa={};
assert.equal(base.events,combo.events);
assert.equal(n.rounds.events,combo.before.events);
assert.equal(combo.channels,50);
nasa.count=row(combo.events,[n.k,combo.before.reviewed,combo.after.reviewed],
  [n.longest.events,combo.before.events,combo.after.events],combo.added.length,combo.lost.length);
for(const k of ['10','30','60']){
 const p=t[k], v=[p.order.before,p.fusion.before,p.fusion.after];
 nasa['time'+k]=row(combo.events,v.map(x=>x.reviewed),v.map(x=>x.events),p.fusion.added.length,p.fusion.lost.length,p.simulated_seconds);
}
const cloud={};
assert.equal(aws.eligible,9);
for(const k of ['count','fraction','time']){
 const p=aws.comparisons[k];
 cloud[k]=row(aws.events,p.reviewed,p.found,p.gained.length,p.lost.length,k==='time'?aws.seconds:0);
}
assert.deepEqual([nasa.count,nasa.time30,nasa.time10,nasa.time60,cloud.count,cloud.time,cloud.fraction].map(r=>[r.total,r.checked,r.found,r.seconds]),[
 [67,[99,99,99],[17,22,26],0],[67,[99,103,32],[17,22,15],22025],[67,[99,108,32],[17,22,15],20045],
 [67,[99,101,41],[17,22,19],24995],[11,[99,99,99],[7,9,9],0],[11,[99,100,55],[7,9,8],4105],[11,[45,45,45],[5,6,8],0]
]);
const data='window.results = '+JSON.stringify({nasa,cloud})+';\n';
const filename=path.join(out,'data.js');
if(process.argv.includes('--check')){
 assert.equal(fs.readFileSync(filename,'utf8').replaceAll('\r\n','\n'),data);
 const files=['index.html','demo.css','demo.js','data.js','orbit.svg','space-horizon.webp','vercel.json'];
 assert.deepEqual(fs.readdirSync(out).sort(),files.sort());
 for(const file of files.filter(f=>!f.endsWith('webp'))){
  const s=fs.readFileSync(path.join(out,file),'utf8');
  assert(!/chatgpt\.site|hc247|localhost|127\.0\.0\.1|localStorage|sendBeacon|XMLHttpRequest|fetch\s*\(|\.npy|\.zip|\.csv/i.test(s),file);
 }
 console.log('Verified 7 budgets against source reports and 7 public files');
}else fs.writeFileSync(filename,data);
