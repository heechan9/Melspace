// Local pilot. Label-free task: does the alarm restart in the next 50 samples?
(function(){
  'use strict';
  function shuffle(rows,random){
    for(let i=rows.length-1;i>0;i--){
      const j=Math.floor(random()*(i+1));
      [rows[i],rows[j]]=[rows[j],rows[i]];
    }
    return rows;
  }
  function sample(lists,pools,random=Math.random){
    const used=new Set(), result=[];
    const bags=lists.map(q=>shuffle(q.slice(0,99),random));
    for(let i=0;i<6;i++)for(const arm of shuffle([0,1],random)){
      const t=bags[arm].find(t=>!used.has(t.id+'#'+t.start) && pools[arm][t.id].votes.length>=t.start+50);
      if(!t)throw Error('Too few independent starts');
      used.add(t.id+'#'+t.start);
      const bits=Array.from(pools[arm][t.id].votes.slice(t.start,t.start+50)).map(n=>n>0?1:0).join('');
      if(bits[0]!=='1')throw Error('Missing onset');
      result.push({arm,channel:t.id,start:t.start,active:t.active,bits,restart:bits.includes('01')});
    }
    return shuffle(result,random);
  }
  function stats(log){
    return [0,1].map(arm=>{
      const rows=log.filter(r=>r.arm===arm && r.choice!==null);
      return {arm,n:rows.length,correct:rows.filter(r=>r.choice===r.restart).length,
        mean_ms:rows.length?Math.round(rows.reduce((s,r)=>s+r.ms,0)/rows.length):null};
    });
  }
  if(typeof module!=='undefined'){module.exports={sample,stats};return;}
  window.startTrial=(lists,pools)=>{
    const el=name=>document.getElementById('blind-'+name);
    let items=[],pos=0,begin=null,log=[],url;
    function paint(){
      const busy=begin!==null,complete=pos===12;
      el('progress').textContent=pos+' / 12';
      el('start').disabled=busy||complete;
      el('yes').disabled=el('no').disabled=!busy;
      el('reset').disabled=busy;
      el('save').hidden=!complete;
      if(!busy)el('bits').replaceChildren();
      if(complete){
        const summary=stats(log);
        el('result').textContent=summary.map(s=>(s.mean_ms/1000).toFixed(2)+' s  ('+s.correct+'/6)').join('    ·    ');
        url=URL.createObjectURL(new Blob([JSON.stringify({study:'MelSpace-restart-50-v1',dataset:'NASA SMAP/MSL',
          scope:'single browser session, unverified participant, not production review time',
          arms:['rotation','rotation+EWMA'],summary,log},null,2)],{type:'application/json'}));
        el('save').href=url;
      }
    }
    function reset(){
      if(url)URL.revokeObjectURL(url);
      el('save').removeAttribute('href');
      items=sample(lists,pools);log=[];pos=0;begin=null;
      el('result').textContent='';el('cancelled').hidden=true;paint();
    }
    function record(choice){
      if(begin===null)return;
      log.push({...items[pos],position:pos+1,ms:Math.round(performance.now()-begin),choice});
      if(choice!==null)pos++;
      el('cancelled').hidden=choice!==null;
      begin=null;paint();
    }
    el('start').onclick=()=>{
      if(begin!==null||pos===12)return;
      el('cancelled').hidden=true;
      el('bits').replaceChildren(...Array.from(items[pos].bits,b=>{
        const mark=document.createElement('i');mark.textContent=b==='1'?'●':'·';return mark;
      }));
      begin=performance.now();paint();
    };
    el('yes').onclick=()=>record(true);el('no').onclick=()=>record(false);
    el('reset').onclick=reset;
    function cancel(){record(null);}
    document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel();});
    window.addEventListener('blur',cancel);
    window.addEventListener('hashchange',cancel);
    el('box').addEventListener('toggle',()=>{if(!el('box').open)cancel();});
    reset();
  };
})();
