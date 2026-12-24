(() => {
  'use strict';
  const unique = list => new Set(list.flatMap(x => x.events));
  const difference = (a,b) => [...a].filter(x=>!b.has(x)).sort();
  const assert = ok => { if(!ok) throw Error('Replay mismatch'); };
  function build(pool, temporal, queues) {
    const combined = {};
    for(const [id,r] of Object.entries(pool)) {
      if(r.group!=='stress') continue;
      const votes = r.votes.slice(), ew = temporal.channels[id].methods.ewma;
      if(ew?.score) for(const [lo,hi] of ew.alarms) {
        assert(Number.isInteger(lo)&&Number.isInteger(hi)&&lo>=0&&hi>=lo&&hi<votes.length);
        votes.fill(1,lo,hi+1);
      }
      combined[id]={...r,votes};
    }
    const base=queues(pool,'stress'), union=queues(combined,'stress');
    return {combined,lists:[base.longest,base.rounds,union.rounds]};
  }
  function select(lists,mode,tick) {
    const unit=mode==='count'?0:Number(mode);
    const max=unit?lists[0].slice(0,99).reduce((s,t)=>s+unit+t.active,0):99;
    const limit=Math.floor(max*tick/99);
    const selected=lists.map(q=>{
      let spent=0, length=0;
      for(const t of q) {
        const cost=unit?unit+t.active:1;
        if(spent+cost>limit) break;
        spent+=cost;length++;
      }
      const events=unique(q.slice(0,length));
      return {length,events,unused:limit-spent};
    });
    const a=selected[1].events,b=selected[2].events;
    return {selected,limit,added:difference(b,a),lost:difference(a,b)};
  }
  function verify(lists,r) {
    const fixed=select(lists,'count',99);
    const same=(a,b)=>assert(JSON.stringify(a)===JSON.stringify(b));
    same(fixed.selected.map(x=>x.events.size),[17,r.fusion.before.events,r.fusion.after.events]);
    same(fixed.added,r.fusion.added);same(fixed.lost,r.fusion.lost);
    same(lists.slice(1).map(q=>q.length),r.fusion.pools);
    for(const mode of ['10','30','60']) {
      const calc=select(lists,mode,99),ref=r.time_budget.by_overhead[mode];
      assert(calc.limit===ref.simulated_seconds);
      [ref.order.before,ref.order.after,ref.fusion.after].forEach((row,i)=>{
        const c=calc.selected[i];
        assert(row.reviewed===c.length && row.events===c.events.size && c.unused===ref.unused[['longest','rounds','union'][i]]);
      });
      same(calc.added,ref.fusion.added);same(calc.lost,ref.fusion.lost);
    }
  }
  function optionalTrial(init,lists,pool,combined){
    if(typeof init!=='function')return false;
    try{
      init([lists[1],lists[2]],[pool,combined]);
      return true;
    }catch{return false;}
  }
  if(typeof module!=='undefined'){module.exports={build,select,verify,optionalTrial};return;}
  const el=id=>document.getElementById('lab-'+id);
  const text=(id,s)=>el(id).textContent=s;
  const labels=['긴 알림부터','채널 순환','결합 후 순환'];
  const fmt=n=>n.toLocaleString('ko-KR');
  const node=(tag,s)=>{const x=document.createElement(tag);x.textContent=s;return x;};
  function charts(lists) {
    const slider=el('position');
    let timer;
    function stop() { clearInterval(timer);timer=null;text('start',Number(slider.value)===99?'처음부터 재생':'재생'); }
    function draw() {
      const mode=el('mode').value, count=mode==='count';
      const {selected,limit,added,lost}=select(lists,mode,Number(slider.value));
      text('progress',fmt(limit)+(count?'건':'초'));
      text('caption',count?'점검 건수를 맞췄을 때':'가상 시간 한도를 맞췄을 때');
      text('rule',count?'막대 전체는 사건 67개예요. 재생 속도는 점검 시간과 무관합니다.':
        '한 건당 기본 '+mode+'초와 경보가 켜진 시점당 1초를 가정했어요. 다음 건이 한도를 넘으면 멈춰요. 휴식과 채널 전환 비용은 제외했어요. 결합 방식에 남은 시간은 '+fmt(selected[2].unused)+'초예요.');
      el('bars').replaceChildren(...selected.map((v,i)=>{
        const row=node('div',''),track=node('span',''),bar=node('i','');
        bar.style.width=(100*v.events.size/67)+'%';
        bar.style.background=['#8fa9c7','#84e5f1','#ffbd6b'][i];
        track.append(bar);row.append(node('div',labels[i]),node('b',v.length+'건 · '+v.events.size+' / 67개'),track);
        return row;
      }));
      text('total',selected[1].events.size+'개 → '+selected[2].events.size+'개');
      text('added','추가 '+added.length+'개　'+added.join(', '));
      text('lost','빠짐 '+lost.length+'개　'+lost.join(', '));
      if(!timer||Number(slider.value)===99)stop();
    }
    el('mode').onchange=el('final').onclick=()=>{stop();slider.value=99;draw();};
    slider.oninput=()=>{stop();draw();};
    el('start').onclick=()=>{
      if(timer){stop();return;}
      if(Number(slider.value)===99)slider.value=0;
      text('start','일시정지');
      timer=setInterval(()=>{slider.value=Number(slider.value)+1;draw();},140);
      draw();
    };
    document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
    draw();
  }
  function practice(pool,combined,lists) {
    let start=null,log=[],ticket;
    function controls(){
      el('next').disabled=start!==null||log.length>=99;
      el('done').disabled=el('hold').disabled=start===null;
      el('list').disabled=start!==null;
      text('next',log.length?'다음 건 시작':'점검 시작');
    }
    function reset(){
      log=[];start=null;controls();text('ticket','선택한 순서의 첫 99건까지 연습할 수 있어요.');
      text('log','');el('strip').replaceChildren();
    }
    el('reset').onclick=el('list').onchange=reset;
    el('next').onclick=()=>{
      const i=Number(el('list').value);ticket=lists[i][log.length];
      text('ticket',(log.length+1)+'번째 · '+ticket.id+' · 시작 '+fmt(ticket.start)+' · 활성 '+fmt(ticket.active)+'시점');
      const votes=(i===2?combined:pool)[ticket.id].votes, lo=Math.max(0,ticket.start-10);
      const strip=Array.from(votes.slice(lo,ticket.start+50),(on,k)=>{
        const x=node('i','');if(on)x.className='on';if(k+lo===ticket.start)x.classList.add('mark');return x;
      });
      el('strip').replaceChildren(...strip);start=performance.now();controls();
    };
    for(const id of ['done','hold']) el(id).onclick=()=>{
      if(start===null)return;
      const ms=performance.now()-start;
      log.push({ms,id});start=null;controls();
      text('ticket',ticket.id+' · '+(id==='done'?'확인':'보류')+' · '+(ms/1000).toFixed(1)+'초 · '+(ticket.events.join(', ')||'시작점이 표시된 이상 구간 밖에 있어요.'));
      text('log',log.length+'건 중 보류 '+log.filter(x=>x.id==='hold').length+'건 · 총 '+(log.reduce((s,x)=>s+x.ms,0)/1000).toFixed(1)+'초');
    };
    document.addEventListener('visibilitychange',()=>{
      if(document.hidden&&start!==null){start=null;controls();text('ticket','측정을 취소했어요. 같은 건을 다시 시작하세요.');}
    });reset();
  }
  function models(title,r){
    const table=node('table','');
    table.append(node('caption',title+' · '+fmt(r.budget)+'시점'));
    const header=table.insertRow();
    for(const key of ['방법','사건','적중 시점'])header.append(node('th',key));
    for(const [key,label] of [['periodic','등간격'],['deviation','편차'],['forest','격리 포리스트']]){
      const row=table.insertRow();row.append(node('th',label),node('td',r.found[key]+' / '+r.events),node('td',fmt(r.hit_points[key])));
    }
    el('models').append(table);
  }
  window.showLab=async (pool,temporal)=>{
    try {
      const response=await fetch('assets/lab.json');
      if(!response.ok)throw Error('Missing results');
      const buf=await response.arrayBuffer();
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buf)),x=>x.toString(16).padStart(2,'0')).join('');
      assert(hash==='e7eee4a55e28ce8f1137f902782a19e73e046eed1c5960d8603ab5986435d8d4');
      const r=JSON.parse(new TextDecoder().decode(buf));
      const {combined,lists}=build(pool,temporal,window.labQueues);
      verify(lists,r);charts(lists);practice(pool,combined,lists);
      const pilot=document.getElementById('blind-box');
      if(pilot)pilot.hidden=!optionalTrial(window.startTrial,lists,pool,combined);
      const u=r.rechecks.union, o=u.observed;
      text('repeat','결합 경보가 20시점 연속 켜질 때마다 다시 보면 전체 알림 '+o.opens+'건에 '+fmt(o.reminders)+'건이 더 붙어요. 전부 살펴볼 때 '+o.before+'개에서 '+o.after+'개로 늘어요. 99건 제한은 적용하지 않았어요. 모의 결측을 넣자 최초 알림은 '+u.simulated.opens+'건이 됐어요.');
      models('NASA 50채널',r.point_models);models('NAB 주 평가',r.external.primary);models('NAB 보조 분석',r.external.supplemental);
      el('loading').hidden=true;el('live').hidden=false;
      if(location.hash==='#lab')document.getElementById('lab').scrollIntoView();
    }catch(e){text('loading','자료가 계산과 일치하는지 확인할 수 없어 표시를 보류했어요. 새로고침해 주세요.');}
  };
})();
