/* One figure for both budgets. This function only formats the pinned replay. */
(function () {
  'use strict';
  function comparison(lab, review) {
    const a=lab.fusion, t=lab.time_budget.by_overhead['30'];
    const g=review.groups.stress, r=g.budgets['20'];
    const sets=[
      [{...r.longest,reviewed:r.k},a.before,a.after],
      [t.order.before,t.fusion.before,t.fusion.after]
    ];
    const changes=[a,t.fusion].map(v=>[v.added.length,v.lost.length]);
    const observed=[a.channels,a.events,g.events,r.rounds.events,t.order.after.events,t.order.after.reviewed,
      t.simulated_seconds,lab.time_budget.seconds_per_active,...sets.flat().flatMap(v=>[v.reviewed,v.events]),
      ...changes.flat(),a.added.filter(x=>x.startsWith('F-7#')).length];
    // Reject stale inputs before using the study-specific captions below.
    const expected=[50,67,67,22,22,103,22025,1,99,17,99,22,99,26,99,17,103,22,32,15,6,2,3,10,3];
    if(observed.some((v,i)=>v!==expected[i])) throw Error('Report input mismatch');
    return {sets,changes,total:a.events};
  }
  function figure(lab,review,lang){
    if(!['ko','en'].includes(lang))throw Error('Unknown language');
    const {sets,changes,total}=comparison(lab,review);
    const loc=(ko,en)=>lang==='ko'?ko:en;
    const colors=['#b6c7de','#7ae4ed','#ffbf74'];
    const methods=[loc('오래 울린 순서','Longest first'),loc('센서별로 번갈아','Round-robin'),loc('번갈아 + 이동평균','Rotation + EWMA')];
    const text=(x,y,v,size=22,fill='#eaf2ff',weight=400,align='start')=>
      '<text x="'+x+'" y="'+y+'" fill="'+fill+'" font-size="'+size+'" font-weight="'+weight+'" text-anchor="'+align+'">'+v+'</text>';
    const rect=(x,y,w,h,c,r=6)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>';
    const title=loc('이동평균 경보를 더하면 더 많이 찾을까?','Do moving-average alarms help?');
    let out='<svg xmlns="http://www.w3.org/2000/svg" width="1360" height="830" viewBox="0 0 1360 830" role="img" font-family="Arial, Noto Sans CJK KR, Malgun Gothic, sans-serif"><title>'+title+'</title>';
    out+=rect(0,0,1360,830,'#091220',0)+text(50,57,'MelSpace   /   NASA  SMAP + MSL',24,colors[1],700)+
      text(50,128,title,46,'#fff',700)+text(50,176,loc('센서 50개  ·  이상 사건 67개  ·  알림 시작점이 사건 안에 있으면 한 번만 세요.','50 channels  ·  67 labeled events  ·  Each event counts once if an alert starts inside it.'),25,colors[0]);
    sets.forEach((rows,i)=>{
      const x=50+i*640, c=colors[i+1];
      out+=rect(x,215,620,365,'#122238',18);
      out+=text(x+26,265,i?loc('가상 시간 22,025초','Simulated limit of 22,025 s'):loc('알림 99건씩','99 alerts each'),29,c,700);
      rows.forEach((v,j)=>{
        const y=325+j*66;
        out+=text(x+26,y,methods[j],22,colors[j],600)+text(x+425,y,v.reviewed+loc('건 점검',' checked'),21,colors[0],400,'end')+
          text(x+592,y,v.events+' / '+total,25,colors[j],700,'end')+rect(x+26,y+13,564,8,'#263c52')+rect(x+26,y+13,564*v.events/total,8,colors[j]);
      });
      const [gain,lost]=changes[i];
      out+=text(x+26,545,loc('순환 방식에 추가 시   +'+gain+'개 발견   −'+lost+'개 누락','Adding EWMA   +'+gain+' gained   −'+lost+' lost'),23,c,600);
    });
    const notes=[
      loc('99건 비교에서 새로 찾은 6개 중 3개는 F-7에서 나왔어요.','Channel F-7 accounts for 3 of 6 gains in the fixed-count comparison.'),
      loc('가상 비용은 건당 30초와 경보가 켜진 시점당 1초예요. 다음 건이 한도를 넘으면 멈춰요.','Model only. Allow 30 s per alert plus 1 s per active sample. Stop before the first overrun.'),
      loc('시험 구간의 최솟값과 최댓값으로 변환된 과거 자료를 분석했어요. 작업 시간을 실측한 결과는 아니에요.','Retrospective study. Source scaling uses test-set extremes. Review times were simulated.')
    ];
    notes.forEach((s,i)=>out+=text(50,636+40*i,s,22,colors[0]));
    return out+text(50,785,'github.com/heechan9/Melspace   ·   d1bce50   /   review_allocation  +  fusion  +  time_budget',19,colors[1])+'</svg>';
  }
  if(typeof module!=='undefined')module.exports={comparison,figure};
  else window.melReport={comparison,figure};
})();
