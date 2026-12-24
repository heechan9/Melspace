'use strict';
const $=id=>document.getElementById(id);
const url=new URL(location.href);
let en=url.searchParams.get('lang')==='en';
let dataset=url.searchParams.get('data')==='cloud'?'cloud':'nasa';
let mode=url.searchParams.get('mode')||'count';
const cost=$('cost');
if(['10','30','60'].includes(url.searchParams.get('cost')))cost.value=url.searchParams.get('cost');
const tr=(ko,eng)=>en?eng:ko;
const number=n=>n.toLocaleString('en-US');
const labels=()=>tr(['오래 울린 알림부터','센서별로 번갈아','번갈아 + 이동평균'],['Longest first','Round-robin','Rotation + EWMA']);
const copy={
 tip:['현재 조건으로 만든 결과 이미지예요. 휴대폰에서는 이미지를 길게 눌러 저장할 수도 있어요.','This image uses your selected settings. On mobile, you can also press and hold the image to save it.'],
 close:['닫기','Close'],download:['PNG 저장 ↓','Download PNG ↓'],
 compare:['결과 비교','Compare'],practice:['알림 묶기','Group alerts'],method:['평가 방법','Methods'],
 intro:['위성과 화성 탐사차가 보내온 센서 기록에서 어떤 이상부터 살펴볼까요? 멜스페이스는 NASA 공개 기록에서 이상 신호를 찾고, 알림 점검 순서에 따라 놓치는 사건이 어떻게 달라지는지 연구합니다.',
 'Which alerts would you check first? MelSpace studies unusual signals in NASA satellite and Mars rover records. See how the order of review changes which events you might miss.'],
 go:['점검 순서 비교하기 ↓','Compare strategies ↓'],try:['반복 알림 묶어보기','Group alerts'],
 question:['어떤 순서로 보면 이상을 덜 놓칠까요?','Which review order catches more events?'],
 save:['결과 이미지 저장','Save chart'],found:['확인한 이상 사건','Events found'],
 effect:['두 번째 방식에 이동평균 경보를 더하면','Adding moving-average alarms to rotation'],
 fixed:['건당 기본 시간','Base time per alert'],
 groupTitle:['반복 알림은 어디까지 묶을까요?','When should alerts be grouped?'],
 groupIntro:['가상 센서의 예시예요. 경보가 잠시 꺼졌다가 다시 켜지면 앞선 알림에 묶을 수 있어요. 공백 기준을 바꿔서 어떤 알림이 남는지 확인해 보세요.',
 'Try a simulated sensor. Alarms that restart after a short gap can share a single notification. Move the slider to see which starts remain.'],
 signal:['가상 센서 신호','Simulated sensor'],steps:['24개 시점','24 samples'],
 on:['경보 발생','Alarm on'],open:['알림 시작','Alert starts'],event:['이상 구간','Event'],
 gap:['묶을 수 있는 최대 공백','Maximum gap'],
 s1:['경보, 알림, 이상 사건은 어떻게 다른가요?','How do alarms, alerts and events differ?'],
 d1:['경보는 센서 값이 기준을 벗어났다는 표시예요. 같은 센서의 경보 사이에 빈 시점이 3개 이하면 한 알림으로 묶어요. 알림이 자료에 표시된 이상 구간 안에서 시작해야 사건을 찾았다고 봐요. 같은 사건에 알림이 여러 번 시작해도 사건은 한 번만 세요.',
 'An alarm marks a signal crossing a threshold. On each channel, we group alarms separated by at most three quiet samples into one alert. An event counts once if any alert starts within its labeled interval, even if other alerts start there too.'],
 s2:['세 가지 점검 순서는 어떻게 정하나요?','How are the three queues built?'],
 d2:['첫 번째는 경보가 켜졌던 시점이 많은 알림부터 봐요. 두 번째는 센서마다 긴 알림을 하나씩 골라 돌아가며 봐요. 세 번째는 최근 값에 더 큰 비중을 주는 이동평균 경보까지 합친 뒤 두 번째 순서를 써요. NASA 50개 중 24개, AWS 9개 중 8개에서만 이동평균을 추가할 수 있었어요. 나머지는 기존 경보를 유지했어요.',
 'Longest first ranks alerts by the number of active samples. Round-robin takes one alert per channel in each round, starting with its longest. The third queue adds exponentially weighted moving-average alarms (EWMA) before rotation. We could add EWMA on 24 of 50 NASA channels and 8 of 9 AWS records. The rest retained their original alarms.'],
 s3:['실제 위성이나 현장에서도 같은 효과가 나나요?','Will the results carry over to operations?'],
 d3:['과거 자료로 점검 순서를 비교했어요. NASA 자료는 시험 구간 전체의 최솟값과 최댓값으로 변환됐고, 알림 길이는 경보가 끝나야 알아요. AWS는 앞 40%만 학습과 보정에 썼어요. 30개 구간 중 보류 파일의 12개, 시험 전 7개를 제외했어요. 시간은 가정에 따라 계산했어요. 실제 작업 속도나 실시간 고장 예측 성능은 확인하지 않았어요.',
 'These are retrospective comparisons. NASA data uses test-set extremes for scaling, and alert length is known only after an alarm ends. For AWS we fitted and calibrated on the first 40% of each series. Of 30 labeled windows, 12 came from held records and 7 preceded testing. Time costs are simulated. Operator speed and live fault prediction remain unverified.'],
 nasaLink:['NASA 실험 기록 ↗','NASA study ↗'],awsLink:['AWS 검증 기록 ↗','AWS study ↗'],
 note:['공개 집계와 가상 예시를 활용한 연구 데모 · 배경은 AI로 만든 콘셉트 이미지입니다.','Research demo using published summaries and a simulation · AI-generated background illustration.'],
 top:['맨 위로 ↑','Back to top ↑']
};
const current=()=>window.results[dataset][dataset==='nasa'&&mode==='time'?'time'+cost.value:mode];
const heading=()=>dataset==='nasa'?'NASA SMAP / MSL':'NAB · AWS CloudWatch';
function sync(){
 url.hash=location.hash;url.searchParams.set('lang',en?'en':'ko');
 url.searchParams.set('data',dataset);url.searchParams.set('mode',mode);
 if(mode==='time'&&dataset==='nasa')url.searchParams.set('cost',cost.value);
 else url.searchParams.delete('cost');
 history.replaceState(null,'',url);
}
function setup(){
 const nasa=dataset==='nasa';
 const choices=nasa?['count','time']:['count','time','fraction'];
 if(!choices.includes(mode))mode='count';
 const names={count:tr('99건씩 점검','99 alerts each'),time:tr('같은 가상 시간','Equal time'),fraction:tr('45건씩 · 보조','45 each · extra')};
 $('modes').replaceChildren(...choices.map(k=>{
  const b=document.createElement('button');
  b.textContent=names[k];b.dataset.mode=k;
  b.onclick=()=>{mode=k;render();};
  return b;
 }));
 for(const b of $('dataset').children)b.setAttribute('aria-pressed',b.dataset.d===dataset);
 $('source').textContent=nasa?tr('NASA 위성·화성 탐사차의 센서 기록 50개에서 표시된 이상 사건 67개를 비교했어요.','We compared 67 labeled events across 50 NASA satellite and Mars rover channels.'):
 tr('NAB의 AWS 기록 17개 중 9개에서 11개 사건을 평가했어요. 기록 간격 문제 5개, 시각 순서 문제 2개, 기준 설정 실패 1개는 보류했어요.','We evaluated 11 events in 9 of 17 NAB AWS records. Five had irregular spacing, two had timing errors, and one failed calibration.');
 render();
}
function render(){
 const nasa=dataset==='nasa',time=mode==='time', v=current(), f=v.found;
 const base=nasa?cost.value:'30';
 for(const b of $('modes').children)b.setAttribute('aria-pressed',b.dataset.mode===mode);
 $('overhead').hidden=!(time&&nasa);
 $('total').textContent=tr('전체 '+v.total+'개 중 · 한 칸이 한 사건','Out of '+v.total+' · one block per event');
 $('rows').replaceChildren(...labels().map((s,i)=>{
  const row=document.createElement('div');row.className='bar-row';
  row.innerHTML='<div class="label"><b></b><small></small></div><div class="track" aria-hidden="true"></div><strong></strong>';
  row.querySelector('b').textContent=s;
  row.querySelector('small').textContent=tr('알림 '+v.checked[i]+'건 점검',v.checked[i]+' alerts reviewed');
  const bar=row.querySelector('.track');
  for(let j=0;j<v.total;j++){const unit=document.createElement('i');if(j<f[i])unit.className='hit';bar.append(unit);}
  row.querySelector('strong').textContent=f[i];
  return row;
 }));
 const diff=f[2]-f[1];
 $('delta').textContent=diff===0?tr('같은 9개를 찾았어요','The same 9 events'):diff>0?tr(diff+'개 더 찾았어요',diff+' more events'):tr(-diff+'개 덜 찾았어요',-diff+(diff===-1?' fewer event':' fewer events'));
 $('gains').textContent=tr('추가 '+v.more+'개 · 기존 사건 중 누락 '+v.lost+'개',v.more+' gained · '+v.lost+' previously found, now missed');
 $('why').textContent=time?
 tr('긴 알림이 앞에 오면서 '+v.checked[1]+'건 대신 '+v.checked[2]+'건만 점검했어요. 다음 한 건이 남은 시간을 넘으면 멈춰요.',
 'Longer alerts appeared early, so only '+v.checked[2]+' alerts fit instead of '+v.checked[1]+'. Review stops at the first alert that exceeds the remaining time.'):
 nasa?tr('새로 찾은 6개 중 3개는 한 센서에서 나왔어요. 점검 시간을 같게 두면 결과가 달라져요.',
 'Three of the six gains came from one channel. Try equal time to see how the result changes.'):
 mode==='count'?tr('7개에서 9개로 늘어난 건 센서별로 번갈아 봤을 때예요. 이동평균을 더해도 차이가 없었어요.','Rotating through channels raised coverage from 7 to 9. Adding moving-average alarms did not change it.'):
 tr('45건은 기존 알림 221건의 20%를 올림한 보조 비교예요. 주 비교인 99건에서는 차이가 없었어요.','This secondary budget rounds up 20% of 221 baseline alerts. In the main 99-alert comparison the two rotations tied.');
 $('rule').textContent=time?tr('가상 한도 '+number(v.seconds)+'초 · 한 건당 '+base+'초에 경보가 켜진 시점마다 1초를 더했어요.',
 'Simulated limit of '+number(v.seconds)+' s · '+base+' s per alert plus 1 s per active sample.'):
 tr('같은 센서에서 알림이 이상 구간 안에 시작하면 해당 사건을 한 번만 세요.','We count an event once if an alert starts within its labeled interval on that channel.');
 $('contrast').textContent=nasa?tr('센서 순환 → 이동평균 추가　·　99건씩 보면 22 → 26개　·　가상 22,025초로 맞추면 22 → 15개',
 'Rotation → rotation with EWMA   ·   99 alerts each: 22 → 26 events   ·   Simulated 22,025 s: 22 → 15 events'):
 tr('센서 순환 → 이동평균 추가　·　99건씩 보면 9 → 9개　·　가상 4,105초로 맞추면 9 → 8개',
 'Rotation → rotation with EWMA   ·   99 alerts each: 9 → 9 events   ·   Simulated 4,105 s: 9 → 8 events');
 sync();
}
function group(){
 const gap=Number($('gap').value),blocks=[],events=[[1,5],[12,16]];
 let last=-10;const starts=[];
 for(let j=0;j<24;j++){
  const cell=document.createElement('i');
  if(events.some(([a,b])=>a<=j&&j<=b))cell.classList.add('event');
  if([1,2,4,5,8,9,13,14,15,21,22].includes(j)){
   cell.classList.add('active');
   if(j-last-1>gap){starts.push(j);cell.classList.add('start');}
   last=j;
  }
  blocks.push(cell);
 }
 const found=events.filter(([a,b])=>starts.some(t=>t>=a&&t<=b)).length;
 $('strip').replaceChildren(...blocks);
 $('value').textContent=tr(gap+'칸',gap+(gap===1?' sample':' samples'));
 $('outcome').textContent=tr('알림 '+starts.length+'건 · 사건 2개 중 '+found+'개 확인',starts.length+' alerts · '+found+' of 2 events found');
 $('explain').textContent=found===2?tr('두 번째 이상 구간 안에서도 새 알림이 시작해요. 공백을 3칸까지 허용하면 어떻게 될까요?','A new alert starts inside the second event. What happens if you allow three quiet samples?'):
 tr('첫 알림은 남지만 두 번째 이상 구간의 경보가 앞선 알림에 묶여요. 기준을 2칸으로 줄여 보세요.','The first alert remains. The alarm in the second event joins an earlier alert. Try a gap of two.');
}
function language(){
 document.documentElement.lang=en?'en':'ko';
 document.querySelector('h1').textContent=tr('멜스페이스','MelSpace');
 $('lang').textContent=tr('English','한국어');$('lang').lang=en?'ko':'en';
 document.querySelectorAll('[data-k]').forEach(el=>el.textContent=copy[el.dataset.k][Number(en)]);
 setup();group();
}
for(const b of $('dataset').children)b.onclick=()=>{dataset=b.dataset.d;setup();};
$('lang').onclick=()=>{en=!en;language();};
cost.onchange=render;
$('gap').oninput=group;
language();
$('save').onclick=()=>{
 const r=current(),nasa=dataset==='nasa',limit=r.seconds,base=nasa?cost.value:'30';
 const canvas=document.createElement('canvas');
 canvas.width=1600;canvas.height=940;
 const ctx=canvas.getContext('2d');
 const fill=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(x,y,w,h);};
 const ink='#f0f6ff',cyan='#86e4f1',amber='#ffbd76',muted='#b7cce5';
 function line(s,x,y,size,c=ink,bold=false,width=1450){
   ctx.fillStyle=c;ctx.font=(bold?'700 ':'400 ')+size+'px system-ui, sans-serif';ctx.fillText(s,x,y,width);
 }
 fill(0,0,1600,940,'#080f1c');
 line('MelSpace   /   '+heading(),75,81,32,cyan,true);
 const budget=limit?tr('가상 시간 '+number(limit)+'초','Simulated limit of '+number(limit)+' seconds'):tr('각각 '+r.checked[0]+'건 점검',r.checked[0]+' alerts per strategy');
 line(budget+(mode==='fraction'?tr(' · 보조 비교',' · secondary') : ''),75,165,53,ink,true);
 line(nasa?tr('센서 50개 · 이상 사건 67개','50 channels · 67 events'):tr('17개 중 9개 기록 평가 · 이상 사건 11개','9 of 17 series evaluated · 11 events'),75,225,30,muted);
 labels().forEach((name,i)=>{
   const color=[muted,cyan,amber][i],y=325+i*102;
   line(name,75,y,33,color,true,500);
   line(tr('알림 '+r.checked[i]+'건',r.checked[i]+' alerts'),560,y,29,ink);
   fill(807,y-26,500,26,'#23374e');
   fill(807,y-26,500*r.found[i]/r.total,26,color);
   line(r.found[i]+' / '+r.total,1370,y,33,color,true);
 });
 line(tr('센서 순환에 이동평균 경보 추가　·　새로 발견 '+r.more+'개　·　기존 사건 중 누락 '+r.lost+'개','Adding EWMA to rotation   ·   '+r.more+' gained   ·   '+r.lost+' previously found events missed'),75,634,32,amber,true);
 line(limit?tr('알림당 '+base+'초 + 활성 시점당 1초를 가정해 다음 건이 한도를 넘으면 멈췄어요.','Model only. '+base+' s per alert + 1 s per active sample. Stop at first overrun.'):tr('같은 센서에서 알림이 이상 구간 안에 시작한 사건을 한 번만 셌어요.','An event counts once if any alert starts within its labeled interval.'),75,708,28,muted);
 line(nasa?tr('시험 구간 극값으로 변환된 과거 자료예요. 99건에서 새로 찾은 6개 중 3개는 한 센서에서 나왔어요.','Test-extrema scaling. One channel accounts for 3 of the 6 gains at 99 alerts.'):tr('과거 자료의 사후 비교예요. 99건 주 비교에서 두 순환 방식은 같은 9개 사건을 찾았어요.','Retrospective study. Both rotations found the same 9 events at 99 alerts.'),75,763,28,muted);
 line($('contrast').textContent,75,819,26,muted);
 line('github.com/heechan9/Melspace   ·   7a14eae   /   '+(nasa?'review_allocation + fusion + time_budget':'aws_review'),75,892,24,cyan);
 const a=$('download');
 a.download='MelSpace_'+(nasa?'NASA':'AWS')+'_'+(limit?limit+'s':r.checked[0]+'alerts')+'_'+document.documentElement.lang+'.png';
 canvas.toBlob(blob=>{
   const source=blob?URL.createObjectURL(blob):canvas.toDataURL('image/png');
   a.href=source;
   $('preview').src=source;
   $('preview').alt=heading()+' · '+budget+' · '+r.found.join(' / ');
   $('export').showModal();
 },'image/png');
};
$('close').onclick=()=>$('export').close();
$('export').onclose=()=>{
 const a=$('download');
 if(a.href.startsWith('blob:'))URL.revokeObjectURL(a.href);
 a.removeAttribute('href');
 $('preview').removeAttribute('src');
};
