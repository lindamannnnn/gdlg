/* 英语记单词 · P1 单人本地版逻辑
 *
 * 两题型（译义=看英文写中文 · 拼写=看释义写单词；2026-11-28 砍掉选义/听音，聚焦「写出来」的主动回忆）+ FSRS 排期 + 错词本
 * + 熟词僻义卡 + 分层配图展示。零服务端、零联网、双击 file:// 可用。
 *
 * 依赖：window.KY_VOCAB_DATA（数据）、window.FSRS（本地 ts-fsrs UMD，MIT）
 * 代码为项目自有，未复制 qwerty-learner / TypeWords 等 GPL-3.0 项目的任何源码。
 *
 * 口径：仅首次作答计分；答错换题型重练且重试不计入正确率；按 freq 降序排队。
 */
(function(){
  'use strict';
  var V = window.KY_VOCAB = {};
  var D = window.KY_VOCAB_DATA;
  var F = window.FSRS;
  /* 演示词表与开源正式词库分开存进度，避免 w01 / kv00001 两套 ID 串数据 */
  var KEY = (D && D.meta && D.meta.isDemo) ? 'ky_vocab_v1' : 'ky_vocab_open_v4';
  var TYPES = [
    {id:'zh',    name:'译义'},
    {id:'spell', name:'拼写'}
  ];
  var ERRS = ['不认识','熟词僻义','拼写','混淆词'];
  var RATINGS = [
    {id:1, name:'忘了 Again', cls:'ghost'},
    {id:2, name:'有点难 Hard', cls:'ghost'},
    {id:3, name:'记住了 Good', cls:'pri'},
    {id:4, name:'太简单 Easy', cls:'ghost'}
  ];

  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function $(s){ return document.querySelector(s); }
  function now(){ return new Date(); }
  function shuffled(a){
    var x=a.slice(),i,j,t;
    for(i=x.length-1;i>0;i--){ j=Math.floor(Math.random()*(i+1)); t=x[i];x[i]=x[j];x[j]=t; }
    return x;
  }

  /* ---------- 状态 ---------- */
  function blank(){
    return { view:'home', cards:{}, log:[], wrong:{}, score:{first:0,correct:0},
             queue:[], qi:0, cur:null, rating:null, errPick:null, lastInterval:'',
             goal:30, revCap:60, days:{}, lib:null, libGoal:30, combo:0, bestCombo:0, sessionEnd:false };   /* goal=每日新学上限, revCap=每日复习上限, days=打卡日历 */
  }
  function load(){
    try{
      var o=JSON.parse(localStorage.getItem(KEY)||'null');
      if(!o||typeof o!=='object') return blank();
      var b=blank();
      for(var k in b) if(!(k in o)) o[k]=b[k];
      o.cur=null; o.rating=null; o.errPick=null;   /* 刷新后从队列头重新出题 */
      return o;
    }catch(e){ return blank(); }
  }
  var S=load();
  function save(){ try{ localStorage.setItem(KEY,JSON.stringify(S)); }catch(e){} }
  V.reset=function(){ S=blank(); save(); render(); };
  V.state=function(){ return S; };

  /* ---------- FSRS（本地 MIT 实现） ---------- */
  function engine(){
    if(!F||!F.fsrs) return null;
    return F.fsrs(F.generatorParameters({request_retention:0.9}));
  }
  function newCard(){ return F.createEmptyCard(now()); }
  function revive(c){
    if(!c) return newCard();
    var o={}; for(var k in c) o[k]=c[k];
    if(o.due) o.due=new Date(o.due);
    if(o.last_review) o.last_review=new Date(o.last_review);
    return o;
  }
  function stash(c){
    var o={}; for(var k in c) o[k]=(c[k] instanceof Date)?c[k].toISOString():c[k];
    return o;
  }
  function cardOf(id){ return revive(S.cards[id]||null); }
  /* 未排期词按「已到期」处理。原写法返回 now()，与 countDue 的 t 比较会产生毫秒竞态，
     大词表下计数会随机跳（实测 5,047 词时只数出 877）。 */
  function dueOf(id){ var d=S.cards[id]&&S.cards[id].due; return d?new Date(d):new Date(0); }
  function schedule(id,rating){
    var f=engine(); if(!f) return null;
    var t=now(), sched=f.repeat(cardOf(id),t), pick=sched[rating]||sched[3];
    if(!pick) return null;
    S.cards[id]=stash(pick.card);
    var days=(new Date(pick.card.due)-t)/86400000;
    S.lastInterval=days<1?Math.max(1,Math.round(days*1440))+' 分钟':days.toFixed(1)+' 天';
    return {days:days,card:pick.card};
  }
  function countDue(){
    var t=now(),n=0;
    D.words.forEach(function(w){ if(dueOf(w.id)<=t) n++; });
    return n;
  }

  /* ---------- 每日任务制：新学 goal + 到期复习 revCap，总量封顶 ---------- */
  function todayStr(){ var t=now(); return t.getFullYear()+'-'+String(t.getMonth()+1).padStart(2,'0')+'-'+String(t.getDate()).padStart(2,'0'); }
  function dayRec(){ var k=todayStr(); if(!S.days[k]) S.days[k]={new:0,rev:0,correct:0,total:0,maxCombo:0}; return S.days[k]; }
  function isNew(id){ return !S.cards[id]; }
  /* 词库会话排队：只抽该层「未学过的新词」（今日新学）。到期/错词复习走首页「开始今日复习」，不进词库 */
  function shuffle(a){ return shuffled(a); }
  function buildLibQueue(layer, count){
    var doneIds={};
    S.log.forEach(function(l){ if((l.ts||'').slice(0,10)===todayStr()) doneIds[l.id]=1; });
    var fresh=[];
    D.words.forEach(function(w){
      if(layer&&w.layer!==layer) return;
      if(doneIds[w.id]) return;                       /* 今天答过的不再出现 */
      if(isNew(w.id)) fresh.push(w);                  /* 只要新词 */
    });
    S.queue=shuffle(fresh).slice(0,count).map(function(w){ return w.id; });
    S.qi=0;
  }
  /* 词库统计：每层 已掌握/学习中/未开始/错词/今日到期 */
  function libStats(layer){
    var ws=D.words.filter(function(w){return w.layer===layer;});
    var m=0, ing=0, wr=0, due=0, t=now();
    ws.forEach(function(w){
      var c=S.cards[w.id];
      if(c&&(c.stability||0)>=21) m++; else if(c) ing++;
      var r=S.wrong[w.id]; if(r&&!r.mastered) wr++;
      if(c&&dueOf(w.id)<=t) due++;
    });
    return {total:ws.length, mastered:m, learning:ing, fresh:ws.length-m-ing, wrong:wr, due:due};
  }
  /* 今日队列：到期复习优先（封顶 revCap），再补新词（封顶 goal），按词频降序 */
  function buildQueue(){
    var t=now(), dr=dayRec();
    var due=[], fresh=[];
    D.words.forEach(function(w){
      if(isNew(w.id)) fresh.push(w);
      else if(dueOf(w.id)<=t) due.push(w);
    });
    due.sort(function(a,b){ return dueOf(a.id)-dueOf(b.id); });
    fresh.sort(function(a,b){ return (a.freq||999999)-(b.freq||999999); });
    var revLeft=Math.max(0,(S.revCap||60)-dr.rev), newLeft=Math.max(0,(S.goal||30)-dr.new);
    S.queue=due.slice(0,revLeft).concat(fresh.slice(0,newLeft)).map(function(w){ return w.id; });
    S.qi=0;
  }
  /* 今天 23:59 前到点的词数：完成页提示「傍晚二轮复习」用 */
  function dueEndOfToday(){
    var t=new Date(); t.setHours(23,59,59,999);
    var n=0;
    Object.keys(S.cards).forEach(function(id){ if(dueOf(id)<=t) n++; });
    return n;
  }
  function laterTodayHTML(){
    var n=dueEndOfToday();
    if(!n) return '';
    return '<p class="tiny" style="margin-top:6px">💡 今天晚些还有 '+n+' 个词到复习点——睡前花 1-2 分钟再过一遍，记忆效果翻倍（不是重学，只是快速确认）。</p>';
  }
  /* 今日剩余/总量（页面显示用） */
  function todayInfo(){
    var dr=dayRec(), t=now();
    var dueTotal=0; D.words.forEach(function(w){ if(!isNew(w.id)&&dueOf(w.id)<=t) dueTotal++; });
    var revPlan=Math.min(dueTotal, Math.max(0,(S.revCap||60)-dr.rev));
    var newPlan=Math.min(D.words.length-Object.keys(S.cards).length, Math.max(0,(S.goal||30)-dr.new));
    return {newDone:dr.new, revDone:dr.rev, newPlan:newPlan, revPlan:revPlan,
            done:dr.new+dr.rev, total:newPlan+revPlan+dr.new+dr.rev,
            correct:dr.correct, answered:dr.total};
  }
  /* 连续打卡天数（断档不清空历史，只算截至今天的连续段；今天还没学则从昨天往前数） */
  function streak(){
    var d=new Date(), n=0;
    var has=function(k){ return S.days[k]&&S.days[k].total>0; };
    if(!has(todayStr())) d.setDate(d.getDate()-1);
    for(;;){
      var k=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
      if(has(k)){ n++; d.setDate(d.getDate()-1); } else break;
      if(n>3650) break;
    }
    return n;
  }
  function byId(id){ for(var i=0;i<D.words.length;i++) if(D.words[i].id===id) return D.words[i]; return null; }
  function wordOf(q){ return byId(q.id); }

  /* ---------- 出题 ---------- */
  function defaultErr(type,w){
    if(type==='spell') return '拼写';
    return '不认识';
  }
  /* 题型只留两种：译义（看英文写中文）、拼写（看释义写单词）。
     新词一律先出译义（先认得出，再谈拼写）；学过的词按 id 稳定分配两种题型，避免随机跳动。 */
  function zhChunks(s){   /* 从释义里抽出中文词块，供模糊判分 */
    return String(s||'').split(/[^一-龥]+/).filter(function(x){ return x; });
  }
  function zhHit(val,sense){
    var inp=String(val||'').replace(/[^一-龥]/g,'');
    if(!inp) return false;
    var chunks=zhChunks(sense);
    for(var i=0;i<chunks.length;i++){
      if(inp.indexOf(chunks[i])>=0) return true;    /* 作答包含任一中文义项词块即算对 */
    }
    return false;
  }
  function makeQ(id){
    var w=byId(id);
    var seen=S.log.some(function(l){return l.id===id;});
    /* 所有词都按 id 稳定对半分两种题型（译义=看英文写中文 / 拼写=看释义写英文），新词也会轮到拼写 */
    var h=0; for(var ci=0;ci<id.length;ci++) h=(h+id.charCodeAt(ci))%97;
    var type=(h%2===0)?'spell':'zh';
    var q={id:id,type:type,answered:false,correct:false,first:!seen};
    if(type==='zh'){
      q.prompt='写出这个单词的中文释义（考义即可）。';
      q.answer=w.senseExam||w.sense;
    }else{
      q.prompt='根据释义拼出这个单词（首字母已给出，回车提交）。';
      q.answer=w.word;
    }
    return q;
  }
  function nextQ(){
    S.sessionEnd=false;
    if(!S.queue.length) buildQueue();
    if(!S.queue.length){ S.cur=null; save(); return; }
    S.qi=Math.min(S.qi,S.queue.length-1);
    S.cur=makeQ(S.queue[S.qi]);
    S.rating=null; S.errPick=null;
    save();
  }
  function advance(){
    S.qi++;
    if(S.qi>=S.queue.length){          /* 队列走完=本次会话结束，显示完成页 */
      S.queue=[]; S.qi=0; S.cur=null; S.sessionEnd=true;
      S.rating=null; S.errPick=null; save(); return;
    }
    S.cur=makeQ(S.queue[S.qi]); S.rating=null; S.errPick=null;
    save();
  }

  /* ---------- 自绘 SVG（L1 配图，自有版权，不引入外部图片） ---------- */
  var ART={
    anchor:'<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg"><rect x="52" y="8" width="16" height="14" rx="7" fill="none" stroke="#2f5d50" stroke-width="3"/><path d="M60 22V70M42 34h36M38 58c4 12 12 18 22 18s18-6 22-18" fill="none" stroke="#2f5d50" stroke-width="4" stroke-linecap="round"/><path d="M38 58l-8 6 12 2M82 58l8 6-12 2" fill="#2f5d50"/></svg>',
    tunnel:'<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg"><path d="M8 78V40c0-24 22-32 52-32s52 8 52 32v38" fill="#e8f2ee" stroke="#2f5d50" stroke-width="3"/><path d="M28 78V44c0-14 12-18 32-18s32 4 32 18v34" fill="#f4f7f6" stroke="#2f5d50" stroke-width="3"/><path d="M0 78h120" stroke="#2f5d50" stroke-width="3"/></svg>',
    ladder:'<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg"><path d="M40 82L48 8M80 82L72 8" stroke="#2f5d50" stroke-width="4" stroke-linecap="round"/><path d="M46 24h27M44 40h31M42 56h35" stroke="#2f5d50" stroke-width="3"/></svg>',
    harvest:'<svg viewBox="0 0 120 90" xmlns="http://www.w3.org/2000/svg"><path d="M60 82V28" stroke="#2f5d50" stroke-width="3"/><path d="M60 48c-16 0-24-8-26-20 14 0 24 6 26 20zM60 58c16 0 24-8 26-20-14 0-24 6-26 20z" fill="#c0dd97" stroke="#2f5d50" stroke-width="2"/><path d="M60 28c-8-8-6-16 0-20 6 4 8 12 0 20z" fill="#e8d5ac" stroke="#2f5d50" stroke-width="2"/><path d="M20 82h80" stroke="#2f5d50" stroke-width="3"/></svg>'
  };

  /* ---------- 渲染：首页（功能卡片） ---------- */
  var VIEW_NAMES = {learn:'记单词', lib:'词库学习', report:'学习报告', wrong:'错词本', rare:'熟词僻义', layers:'分层展示'};
  /* 当月徽章日历（GitHub 风格小方格）：只显示当日最难获得的徽章
     难度排序 🔥连击王(连击≥10) > ⭐神准(正确率≥90%) > 📚勤劳(≥30词) > 🌱有学习 */
  function dayBadges(rec){
    if(!rec||!rec.total) return null;
    if(rec.maxCombo>=10) return '🔥';
    if(rec.total>=20 && rec.correct/rec.total>=0.9) return '⭐';
    if(rec.total>=30) return '📚';
    return '🌱';
  }
  function calHTML(){
    var today=new Date(), y=today.getFullYear(), mo=today.getMonth();
    var daysInMonth=new Date(y,mo+1,0).getDate();
    var startOffset=(new Date(y,mo,1).getDay()+6)%7;   /* 周一开头 */
    var hd=['一','二','三','四','五','六','日'].map(function(w){return '<span class="mc-hd">'+w+'</span>';}).join('');
    var cells='';
    for(var i=0;i<startOffset;i++) cells+='<span class="mc-pad"></span>';
    for(var d=1;d<=daysInMonth;d++){
      var dt=new Date(y,mo,d);
      var k=y+'-'+String(mo+1).padStart(2,'0')+'-'+String(d).padStart(2,'0');
      var rec=S.days[k];
      var future=dt>today, isToday=(d===today.getDate());
      var badge=dayBadges(rec);
      var tip=(mo+1)+'月'+d+'日'+(rec&&rec.total?'：'+rec.total+' 词 · 正确率 '+Math.round(rec.correct/rec.total*100)+'% · 最高连击 '+(rec.maxCombo||0):'：未学习');
      cells+='<span class="mc'+(rec&&rec.total?' on':'')+(isToday?' today':'')+(future?' future':'')+'" title="'+tip+'">'
        +(badge||'')+'</span>';
    }
    return '<div class="mcwrap">'+hd+cells+'</div>';
  }
  /* 掌握度统计：FSRS stability ≥21 天算已掌握 */
  function mastery(){
    var mastered=0, learning=0;
    Object.keys(S.cards).forEach(function(id){
      var c=S.cards[id];
      if(c&&(c.stability||0)>=21) mastered++; else learning++;
    });
    var total=D.words.length;
    return {mastered:mastered, learning:learning, fresh:total-mastered-learning, total:total};
  }
  function homeHTML(){
    var st=streak(), m=mastery();
    var learned=Object.keys(S.cards).length, total=D.words.length;
    var wrongCnt=Object.keys(S.wrong).filter(function(k){return !S.wrong[k].mastered;}).length;
    var rareCnt=D.words.filter(function(w){return w.rare;}).length;
    var left=total-learned, goal=S.goal||30, eta=left>0?Math.ceil(left/goal):0;
    var mp=m.mastered/m.total*100, lp=m.learning/m.total*100;
    /* 词库三卡：按词频分层，学生自己定每日量 */
    var libs=['L1','L2','L3'].map(function(l){
      var st2=libStats(l), names={L1:'基础词',L2:'核心词',L3:'拔高词'};
      var p=st2.total?Math.round((st2.mastered+st2.learning)/st2.total*100):0;
      return '<a class="vnav" data-act="lib" data-id="'+l+'"><div class="vic">'+({L1:'🌱',L2:'🌿',L3:'🌳'}[l])+'</div>'
        + '<b>'+l+' '+names[l]+'</b>'
        + '<div class="vd">已掌握 '+st2.mastered+' · 学习中 '+st2.learning+' · 未开始 '+st2.fresh+'</div>'
        + '<div class="lvbar" style="margin-top:8px"><i style="width:'+p+'%"></i></div>'
        + '<div class="vs">'+st2.total+' 词 · 已学 '+p+'%'+(st2.due?' · 今日到期 '+st2.due:'')+(st2.wrong?' · 错词 '+st2.wrong:'')+'</div></a>';
    }).join('');
    var ti0=todayInfo();
    var quick='';
    if(ti0.total>ti0.done){
      quick='<a class="vquick" data-act="quick">▶ 开始今日复习'
        + '<span>到期 '+ti0.revPlan+' 词待复习 · 已完成 '+ti0.done+'（新词请从下方词库进入）</span></a>';
    }
    return quick+'<div class="vptitle" style="font-size:15px;font-weight:700">词库 <span class="vpsub">按词频分层 · 点进去自己定今天背几个</span></div>'
      + '<div class="vgrid" style="margin-top:10px">'+libs+'</div>'
      + '<div class="vptitle" style="font-size:15px;font-weight:700;margin-top:20px">工具</div>'
      + '<div class="vgrid" style="margin-top:10px">'
      + '<a class="vnav" data-act="view" data-id="report"><div class="vic">📊</div><b>学习报告</b><div class="vd">按周结算 · 优秀点 / 薄弱点 / 建议</div><div class="vs">每周复盘一次</div></a>'
      + '<a class="vnav" data-act="view" data-id="wrong"><div class="vic">📕</div><b>错词本</b><div class="vd">四类错因 · 混淆词聚合</div><div class="vs">'+(wrongCnt?wrongCnt+' 词待攻克':'暂无错词')+'</div></a>'
      + '<a class="vnav" data-act="view" data-id="rare"><div class="vic">🎯</div><b>熟词僻义</b><div class="vd">考研失分重灾区专项</div><div class="vs">'+rareCnt+' 词</div></a>'
      + '</div>'
      + '<div class="vpanel vtwo">'
      + '<div class="vhalf"><div class="vptitle">打卡 <span class="vpsub">本月 · 连续 '+st+' 天</span></div>'
      + '<div class="calcenter">'+calHTML()+'</div>'
      + '<div class="badge-legend" style="text-align:center">⭐ 神准　🔥 连击王　📚 勤劳　🌱 有学习</div></div>'
      + '<div class="vhalf right"><div class="vptitle">掌握进度 <span class="vpsub">已学 '+learned+' / '+total+'</span></div>'
      + '<div class="mbignum">'+Math.round(learned/total*1000)/10+'<small>%</small></div>'
      + '<div class="mbar"><i class="m1" style="width:'+mp+'%"></i><i class="m2" style="width:'+lp+'%"></i></div>'
      + '<div class="mcounts">'
      + '<span><i class="dot d1"></i>已掌握 <b>'+m.mastered+'</b></span>'
      + '<span><i class="dot d2"></i>学习中 <b>'+m.learning+'</b></span>'
      + '<span><i class="dot d3"></i>未开始 <b>'+m.fresh+'</b></span></div>'
      + ['L1','L2','L3'].map(function(l){
          var st2=libStats(l); var p2=st2.total?Math.round((st2.mastered+st2.learning)/st2.total*100):0;
          return '<div class="lvrow"><span class="lvname">'+l+'</span><span class="lvbar"><i style="width:'+p2+'%"></i></span><span class="lvnum">'+p2+'%</span></div>';
        }).join('')
      + '</div></div>'
      + '<div class="tiny" style="margin-top:14px;text-align:center">词表 '+total+' 词 · 真题例句标注来源年份 · 词库 KyleBing/ECDICT 开源</div>';
  }
  /* 子页极简顶栏：返回 + 名称 + 今日进度 */
  function slimTop(){
    var dr=dayRec();
    return '<div class="slimtop"><button class="btn ghost" data-act="view" data-id="home">← 首页</button>'
      + '<b>'+esc(VIEW_NAMES[S.view]||'')+'</b><span class="spacer"></span>'
      + '<span class="tag green">今日新学 '+dr.new+' · 复习 '+dr.rev+'</span></div>';
  }

  /* ---------- 渲染：学习卡 ---------- */
  /* 把目标词（含常见变形）替换为 ____：语境填空题用 */
  function blankWord(sent, word){
    var wl=String(word).toLowerCase();
    var forms=[wl, wl+'s', wl+'es', wl+'ed', wl+'ing', wl+'er', wl+'est'];
    if(wl.length>3&&/[aeiou]$/.test(wl.slice(0,-1))) forms.push(wl.slice(0,-1)+'ies'); /* study→studies */
    forms.sort(function(a,b){return b.length-a.length;});
    for(var i=0;i<forms.length;i++){
      var re=new RegExp('\\b'+forms[i].replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'\\b','i');
      if(re.test(sent)) return sent.replace(re,'____');
    }
    return sent;
  }
  function sentenceHTML(w, blank){
    /* 例句来自第三方开源词典，必须先转义再插入 DOM */
    var raw=String(w.sentence||'');
    if(blank) raw=blankWord(raw, w.word);
    var s=esc(raw).replace(/____/g,'<em>____</em>');
    var label=w.sentenceLabel||(w.sentenceReal?'真题原句':'词典例句 · 非真题');
    return '<div class="vsentence">'+s+'<div class="tiny" style="margin-top:5px">'
      + esc(label)
      + (w.sentenceZh?'　参考译文：'+esc(w.sentenceZh):'')+'</div></div>';
  }
  function learnHTML(){
    if(!S.cur && !S.sessionEnd) nextQ();
    if(!S.cur){
      var ti=todayInfo();
      return '<div class="vcard" style="text-align:center;padding:40px 20px">'
        + '<div style="font-size:34px">🎉</div>'
        + '<h3 style="margin:10px 0 6px">今日任务完成</h3>'
        + '<p class="muted">新学 '+ti.newDone+' 词 · 复习 '+ti.revDone+' 词'
        + (ti.answered?' · 正确率 '+Math.round(ti.correct/ti.answered*100)+'%':'')+'</p>'
        + laterTodayHTML()
        + '<div style="margin-top:14px"><button class="btn pri" data-act="extra">继续加练（超量）</button>'
        + ' <button class="btn ghost" data-act="view" data-id="report">看学习报告</button></div>'
        + '<p class="tiny" style="margin-top:12px">FSRS 会在最佳时间把学过的词召回复习，明天见。</p></div>';
    }
    var q=S.cur, w=wordOf(q);
    if(!w){ advance(); return learnHTML(); }
    var typeName=(TYPES.filter(function(t){return t.id===q.type;})[0]||{}).name||'';
    /* 拼写题隐藏词形，否则答案直接写在头部；译义题（看英文写中文）正常显示词形 */
    var wordShow = q.type==='zh';
    var head='<div class="vhead"><span class="vword">'
      + (wordShow ? esc(w.word) : '（看释义，拼单词）')
      + '</span>'
      + '<button class="btn ghost" data-act="speak" title="发音" style="padding:2px 8px;font-size:13px">🔊</button>'
      + (wordShow ? '<span class="vipa">'+esc(w.ipa)+'</span>' : '')
      + (S.libCtx?'<span class="tag green">'+S.libCtx+' 词库会话 · 目标 '+(S.libGoal||30)+' 词</span>':'')
      + '<span class="vtype"><span class="tag '+({L1:'green',L2:'amber',L3:'blue'}[w.layer]||'gray')+'">'+w.layer+'</span>'
      + '<span class="tag gray">'+esc(typeName)+'</span>'
      + '<span class="tag blue">'+(D.meta&&D.meta.isDemo?'示例词频':'通用语料词频')+' '+w.freq+'</span>'
      + '<span class="tag gray">'+esc(w.sentenceLabel||'演示句 · 非真题')+'</span></span></div>';
    var body='';
    if(q.type==='zh'){
      body='<div class="vprompt">'+esc(q.prompt)+'</div>'
        + '<input class="spellin" id="spellIn" placeholder="输入中文释义后回车" autocomplete="off" '
        + (q.answered?'disabled value="'+esc(q.picked||'')+'"':'')+'>'
        + (q.answered?'':'<div style="margin-top:9px"><button class="btn pri" data-act="spellgo">提交</button></div>');
    }else{
      var hint=w.word[0]+' '+Array(Math.max(0,w.word.length-1)).join('_');
      body='<div class="vprompt">'+esc(q.prompt)+'</div>'
        + '<div class="vsentence">'+esc(w.senseExam||w.sense)+'<div class="tiny">'+esc(hint)+'（'+w.word.length+' 个字母）</div></div>'
        + '<input class="spellin" id="spellIn" placeholder="输入英文后回车" autocomplete="off" '
        + (q.answered?'disabled value="'+esc(q.picked||'')+'"':'')+'>'
        + (q.answered?'':'<div style="margin-top:9px"><button class="btn pri" data-act="spellgo">提交</button></div>');
    }
    var fb='';
    var examSense=w.senseExam||w.sense, fullSense=w.senseFull||w.sense;
    if(q.answered){
      if(q.correct){
        var combo=S.combo||0, comboHTML='';
        if(combo>=2){
          var tier=combo>=20?4:combo>=10?3:combo>=5?2:1;
          var cheers={1:'找到感觉了',2:'状态火热',3:'势不可挡',4:'人词合一'};
          comboHTML='<div class="combo tier'+tier+'">🔥 '+combo+' 连击'+(tier>=2?' · '+cheers[tier]:'')+'</div>';
        }
        fb=comboHTML+'<div class="feedback ok"><b>回答正确</b>'+(combo>=5?'，手感来了，保持住！':'')+'　'+(q.first?'本次为首次作答，计入正确率。':'本题为重练，不计入正确率。')
          +'<br>考义：<b>'+esc(examSense)+'</b>'
          +(fullSense!==examSense?'<br><span class="tiny">完整释义：'+esc(fullSense)+'</span>':'')
          +(w.rare?'<br>⚠️ 熟词僻义：<span style="color:var(--red,#c0392b)">'+esc(typeof w.rare==='string'?w.rare:w.rare.sense)+'</span>':'')+'</div>';
        if(!S.rating){
          fb+='<div class="rate"><span class="muted">FSRS 评分（决定下次复习时间，目标留存率 0.90）：</span>'
            + RATINGS.map(function(r){ return '<button class="btn '+r.cls+'" data-act="rate" data-id="'+r.id+'">'+r.name+'</button>'; }).join('')
            + '</div>';
        }else{
          fb+='<div class="rate"><span class="tag green">已排期 · 下次 '+esc(S.lastInterval)+' 后</span>'
            + '<button class="btn pri" data-act="next">下一个词</button></div>';
        }
      }else{
        fb='<div class="feedback no"><b>答错了</b>　'
          +(q.type==='spell'?'正确拼写：<b style="font-size:17px;letter-spacing:1px">'+esc(w.word)+'</b>　<span class="tiny">考义：'+esc(examSense)+'</span>':'正确考义：<b>'+esc(examSense)+'</b>')
          +((S.combo===0&&S.log.length&&S.log[S.log.length-2]&&S.log[S.log.length-2].correct)?'<br><span class="tiny">连击中断，下一个词重新开始 🔁</span>':'')
          +(w.sentence?'<br><span class="tiny">'+esc(String(w.sentence)).slice(0,180)+(w.sentenceLabel?'　—— '+esc(w.sentenceLabel):'')+'</span>':'')
          + '<div class="errpick"><span class="muted" style="margin-right:4px">错因：</span>'
          + ERRS.map(function(e){ return '<button class="btn '+(S.errPick===e?'on':'')+'" data-act="err" data-id="'+e+'">'+e+'</button>'; }).join('')
          + '</div></div>'
          + '<div class="rate">'
          + (q.type==='zh'?'<button class="btn ghost" data-act="zhflip">我写的意思对（自判答对）</button>':'')
          + '<span class="muted">已记入错词本，稍后会安排复习。</span>'
          + '<button class="btn pri" data-act="next">下一个</button></div>';
      }
    }
    return '<div class="vcard">'+head+body+fb+'</div>'
      + '<div class="demo-note" style="margin-top:12px">词库 v2：考义优先（前 2 义项）· 真题例句覆盖 36%（标注年份来源，其余为词典例句）· 熟词僻义 258 词自研整理。</div>';
  }

  /* ---------- 渲染：错词本 ---------- */
  function wrongHTML(){
    var list=Object.keys(S.wrong).map(function(id){ return {w:byId(id),r:S.wrong[id]}; })
      .filter(function(x){ return x.w; });
    var byErr={}; ERRS.forEach(function(e){ byErr[e]=0; });
    list.forEach(function(x){ (x.r.reasons||[]).forEach(function(e){ if(e in byErr) byErr[e]++; }); });
    var rows=list.length?list.map(function(x){
      return '<tr><td><b>'+esc(x.w.word)+'</b><div class="tiny">'+esc(x.w.sense)+'</div></td>'
        + '<td class="num">'+x.r.count+'</td><td>'+esc((x.r.reasons||[]).join('、')||'—')+'</td>'
        + '<td>'+esc(String(x.r.last||'').slice(0,16))+'</td>'
        + '<td>'+(x.r.mastered?'<span class="tag green">已攻克</span>':'<span class="tag amber">待攻克</span>')
        + ' <button class="btn" data-act="master" data-id="'+x.w.id+'">'+(x.r.mastered?'取消':'标记已攻克')+'</button></td></tr>';
    }).join(''):'<tr><td colspan="5" class="muted">还没有错词。先去「记单词」做几题，答错会自动归集到这里。</td></tr>';
    var confuse=D.confuseGroups.map(function(g){
      var hit=g.words.filter(function(w){ return list.some(function(x){return x.w.word===w;}); });
      return '<div class="mini"><h3>'+esc(g.words.join(' / '))+'</h3>'
        + '<div class="row"><b>已错</b><span>'+hit.length+' / '+g.words.length+' 个</span></div>'
        + '<div class="quote">'+esc(g.note)+'</div></div>';
    }).join('');
    return '<div class="panel"><h2 class="sec">错词本 <span>四类错因 · 混淆词组自动聚合</span></h2>'
      + '<div class="statline">'+ERRS.map(function(e){return '<span>'+e+' <b>'+byErr[e]+'</b></span>';}).join('')+'</div>'
      + '<table style="margin-top:10px"><tr><th>单词</th><th>错误次数</th><th>错因</th><th>最近</th><th>状态</th></tr>'+rows+'</table></div>'
      + '<div class="panel"><h2 class="sec">混淆词组 <span>方案 4.2</span></h2><div class="cardgrid">'+confuse+'</div>'
      + '<p class="muted" style="margin-top:9px">记录维度：词 ID / 题型 / 错因 / 时间戳 / 第几次错。教师端班级热力图属于 P2 服务端范围，本演示版不含。</p></div>';
  }

  /* ---------- 渲染：熟词僻义 ---------- */
  function rareHTML(){
    var all=D.words.filter(function(w){return w.rare;});
    var list=all.slice(0,80);
    var cards=list.map(function(w){
      var rareTxt=typeof w.rare==='string'?w.rare:(w.rare.sense||'');
      return '<div class="mini"><h3>'+esc(w.word)+' <span class="tag '+({L1:'green',L2:'amber',L3:'blue'}[w.layer]||'gray')+'">'+w.layer+'</span></h3>'
        + '<div class="row"><b>常见义</b><span>'+esc(w.senseExam||w.sense)+'</span></div>'
        + '<div class="row"><b>考研僻义</b><span style="color:var(--red,#c0392b)">'+esc(rareTxt)+'</span></div>'
        + (w.sentence?'<div class="quote">'+esc(w.sentence)+'<br><span class="tiny">'+esc(w.sentenceLabel||'词典例句 · 非真题')+'</span></div>':'')
        + '</div>';
    }).join('');
    return '<div class="panel"><h2 class="sec">熟词僻义对照卡 <span>考研失分重灾区 · '+all.length+' 词</span></h2>'
      + '<p class="muted">考研英语的核心陷阱：认识的词考你不认识的意思（act=法案、address=解决）。'
      + '本卡 '+all.length+' 词为自研整理（依考研高频考点归纳），例句优先配真题原句并标注来源年份。本页展示前 '+list.length+' 张。</p>'
      + '<div class="cardgrid" style="margin-top:11px">'+cards+'</div></div>';
  }

  /* ---------- 渲染：分层展示 ---------- */
  function layersHTML(){
    var l1=D.words.filter(function(w){return w.layer==='L1';});
    var arts=l1.map(function(w){
      return '<div class="artitem">'+(ART[w.art]||'')+'<div class="cap">'+esc(w.word)+'</div>'
        + '<div class="credit">'+esc(w.artCredit||'')+'</div></div>';
    }).join('');
    var roots=D.rootFamilies.map(function(f){
      return '<div class="rootrow"><b>'+esc(f.root)+'</b><span class="muted">'+esc(f.meaning)+'</span> → '
        + f.words.map(function(w){return '<span class="tag blue">'+esc(w)+'</span>';}).join('')
        + '<div class="tiny" style="width:100%">'+esc(f.note)+'</div></div>';
    }).join('');
    var table=D.layers.map(function(l){
      return '<tr><td><b>'+l.id+'</b></td><td>'+esc(l.name)+'</td><td>'+esc(l.ratio)+'</td>'
        + '<td>'+esc(l.policy)+'<div class="tiny">'+esc(l.caution)+'</div></td></tr>';
    }).join('');
    var deps=D.meta.thirdParty.map(function(t){
      return '<tr><td>'+esc(t.name)+'</td><td>'+esc(t.use)+'</td><td><span class="tag green">'+esc(t.license)+'</span></td>'
        + '<td>'+esc(t.status||'已接入')+'</td></tr>';
    }).join('');
    return '<div class="panel"><h2 class="sec">分层配图策略 <span>方案 4.4 · 只给 15–20% 具象词配图</span></h2>'
      + '<table><tr><th>层</th><th>词类</th><th>占比</th><th>处理</th></tr>'+table+'</table></div>'
      + '<div class="grid2">'
      + '<div class="layerbox"><h3>L1 · 具象词配图</h3><div class="artgrid">'+arts+'</div>'
      + '<p class="tiny" style="margin-top:8px">演示版为工作台自绘 SVG（自有版权）。正式版换 <code>image</code> + <code>image_credit</code> 字段，满足 CC BY 4.0 署名要求。</p></div>'
      + '<div class="layerbox"><h3>L2 · 抽象词不配图</h3>'
      + '<p class="muted">'+esc(D.words.filter(function(w){return w.rare;}).slice(0,40).map(function(w){return w.word;}).join('、'))+'</p>'
      + '<p class="tiny">改用「熟词僻义」页的义项对照卡与真题原句高亮。不为抽象词生成图片。</p>'
      + '<h3 style="margin-top:14px">L3 · 词根树</h3>'+roots+'</div></div>'
      + '<div class="panel" style="margin-top:14px"><h2 class="sec">协议合规 <span>方案判断一：只用 MIT / BSD / Apache / CC BY</span></h2>'
      + '<table><tr><th>依赖</th><th>用途</th><th>协议</th><th>状态</th></tr>'+deps+'</table>'
      + '<p class="tiny" style="margin-top:9px">qwerty-learner / TypeWords 均为 GPL-3.0，本工具只参考四题型交互设计，未复制任何源码。发音使用浏览器原生 Web Speech API。</p></div>';
  }

  /* ---------- 渲染：词库会话页 ---------- */
  function libHTML(){
    var l=S.lib||'L1', st=libStats(l), names={L1:'基础词',L2:'核心词',L3:'拔高词'};
    var descs={L1:'最高频的日常与学术基础词，先拿下它们',L2:'考研阅读的主力词汇，重点投入',L3:'低频拔高词，冲刺阶段补足'};
    var p=st.total?Math.round((st.mastered+st.learning)/st.total*100):0;
    return '<div class="vpanel" style="margin-top:0">'
      + '<div class="vptitle">'+l+' '+names[l]+' <span class="vpsub">'+descs[l]+'</span></div>'
      + '<div class="lvbar" style="margin-top:10px;height:10px"><i style="width:'+p+'%"></i></div>'
      + '<div class="statline" style="margin-top:10px">'
      + '<span>已掌握 <b>'+st.mastered+'</b></span><span>学习中 <b>'+st.learning+'</b></span>'
      + '<span>未开始 <b>'+st.fresh+'</b></span><span>错词 <b>'+st.wrong+'</b></span>'
      + '<span>今日到期 <b>'+st.due+'</b></span><span>共 <b>'+st.total+'</b> 词</span></div>'
      + '<div style="margin-top:14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap">'
      + '<label style="font-size:13px">今天背</label>'
      + '<input id="libN" type="number" min="5" max="200" step="5" value="'+(S.libGoal||30)+'" style="width:76px;padding:6px 8px;border:1px solid #d0c9b4;border-radius:8px;font-size:13px">'
      + '<label style="font-size:13px">个</label>'
      + '<button class="btn pri" data-act="libstart">开始学习</button></div>'
      + '<div class="tiny" style="margin-top:9px">抽题规则：只抽本层没学过的新词，一律「看英文写中文」。到期复习和错词请回首页点「开始今日复习」。</div>'
      + '</div>';
  }

  /* ---------- 渲染：学习报告（按周结算） ---------- */
  function weekDays(){
    var out=[];
    for(var j=6;j>=0;j--){
      var d=new Date(); d.setDate(d.getDate()-j);
      var k=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
      out.push({k:k, label:(d.getMonth()+1)+'/'+d.getDate(), wd:'日一二三四五六'[d.getDay()], rec:S.days[k]||null});
    }
    return out;
  }
  function reportHTML(){
    var total=D.words.length, learned=Object.keys(S.cards).length;
    var wrongList=Object.keys(S.wrong).map(function(id){return {w:byId(id),r:S.wrong[id]};}).filter(function(x){return x.w&&!x.r.mastered;});
    var m=mastery();
    var wk=weekDays();
    var wNew=0,wRev=0,wC=0,wT=0,active=0;
    wk.forEach(function(d){ if(d.rec&&d.rec.total>0){ active++; wNew+=d.rec.new||0; wRev+=d.rec.rev||0; wC+=d.rec.correct||0; wT+=d.rec.total||0; } });
    var acc=wT?Math.round(wC/wT*100):0;
    /* 本周分层正确率 */
    var layerStat={};
    var wkStart=wk[0].k;
    S.log.forEach(function(l){
      if(!l.first||(l.ts||'').slice(0,10)<wkStart) return;
      var w=byId(l.id); if(!w) return;
      var st=layerStat[w.layer]=layerStat[w.layer]||{c:0,t:0};
      st.t++; if(l.correct) st.c++;
    });
    /* 优秀点 */
    var good=[];
    if(active>=6) good.push('本周出勤 '+active+'/7 天，节奏非常稳');
    else if(active>=4) good.push('本周学习 '+active+' 天，保持了连续投入');
    if(acc>=85&&wT>=20) good.push('本周正确率 '+acc+'%，记忆质量不错');
    if(streak()>=5) good.push('连续打卡 '+streak()+' 天，习惯正在成型');
    Object.keys(layerStat).forEach(function(l){
      var st=layerStat[l]; if(st.t>=10&&st.c/st.t>=0.85) good.push(l+' 层本周正确率 '+Math.round(st.c/st.t*100)+'%（'+st.t+' 词），这层可以提速');
    });
    if(!good.length) good.push('本周刚开始积累，数据还少——先把「每天都在」做到');
    /* 薄弱点 */
    var weak=[];
    if(acc&&acc<70) weak.push('本周正确率 '+acc+'% 偏低，新词可能进得太快');
    var weakLayer=Object.keys(layerStat).map(function(l){return {l:l,st:layerStat[l]};})
      .filter(function(x){return x.st.t>=10;}).sort(function(a,b){return a.st.c/a.st.t-b.st.c/b.st.t;})[0];
    if(weakLayer&&weakLayer.st.c/weakLayer.st.t<0.7) weak.push(weakLayer.l+' 层正确率仅 '+Math.round(weakLayer.st.c/weakLayer.st.t*100)+'%，是本周最弱的一层');
    var stubborn=wrongList.filter(function(x){return x.r.count>=2;}).sort(function(a,b){return b.r.count-a.r.count;}).slice(0,5);
    if(stubborn.length) weak.push('顽固错词 '+stubborn.length+' 个（错 2 次以上）：'+stubborn.map(function(x){return x.w.word;}).join('、'));
    var dueTotal=0,t=now(); D.words.forEach(function(w){ if(!isNew(w.id)&&dueOf(w.id)<=t) dueTotal++; });
    if(dueTotal>60) weak.push('到期复习积压 '+dueTotal+' 个，复习欠账在滚雪球');
    if(!weak.length) weak.push('本周没有明显短板，保持住');
    /* 建议 */
    var tips=[];
    if(stubborn.length) tips.push('每天开背前，先在「错词本」过一遍 '+stubborn.slice(0,3).map(function(x){return x.w.word;}).join('、')+' 这几个顽固词');
    if(acc&&acc<70) tips.push('下周每日新词量减半，把省下的时间给复习——记牢比赶进度重要');
    if(dueTotal>60) tips.push('明天先清空到期复习（'+dueTotal+' 个）再学新词');
    if(active<3) tips.push('本周只学了 '+active+' 天——单词靠的是每天 15 分钟的频率，不是周末突击');
    if(acc>=85&&active>=5) tips.push('状态很好，可以把每日目标上调 10-20 个');
    if(!tips.length) tips.push('按当前节奏继续，下周同一时间再来看周报');
    /* 顽固错词表 */
    var stubRows=stubborn.length?stubborn.map(function(x){
      return '<tr><td><b>'+esc(x.w.word)+'</b><div class="tiny">'+esc(x.w.senseExam||x.w.sense)+'</div></td>'
        +'<td class="num">'+x.r.count+'</td><td>'+esc((x.r.reasons||[]).join('、')||'—')+'</td></tr>';
    }).join(''):'';
    /* 本周打卡条 */
    var wkcal=wk.map(function(d){
      var on=d.rec&&d.rec.total>0;
      return '<span class="wkcell'+(on?' on':'')+'"><i>'+d.wd+'</i>'+d.label+'<b>'+(d.rec?d.rec.total:0)+'</b></span>';
    }).join('');
    var mp=m.mastered/m.total*100, lp=m.learning/m.total*100;
    return '<div class="panel"><h2 class="sec">本周学习报告 <span>'+wk[0].label+' — '+wk[6].label+' · 按周结算</span></h2>'
      + '<div class="statline">'
      + '<span>学习天数 <b>'+active+' / 7</b></span>'
      + '<span>新学 <b>'+wNew+'</b> 词</span>'
      + '<span>复习 <b>'+wRev+'</b> 词</span>'
      + '<span>正确率 <b>'+(wT?acc+'%':'—')+'</b></span>'
      + '<span>连续打卡 <b>'+streak()+'</b> 天</span>'
      + '</div>'
      + '<div class="wkcal">'+wkcal+'</div>'
      + '<div style="margin-top:12px"><b style="font-size:13px">掌握度分布（全部词库）</b>'
      + '<div class="mbar" style="margin-top:6px"><i class="m1" style="width:'+mp+'%"></i><i class="m2" style="width:'+lp+'%"></i></div>'
      + '<div class="tiny" style="margin-top:4px">已掌握 '+m.mastered+' · 学习中 '+m.learning+' · 未开始 '+m.fresh+' · 已学 '+learned+'/'+total+'</div></div>'
      + '<div class="rpt3">'
      + '<div class="rptcol good"><h3>💪 优秀点</h3><ul>'+good.map(function(x){return '<li>'+esc(x)+'</li>';}).join('')+'</ul></div>'
      + '<div class="rptcol bad"><h3>⚠️ 薄弱点</h3><ul>'+weak.map(function(x){return '<li>'+esc(x)+'</li>';}).join('')+'</ul></div>'
      + '<div class="rptcol tip"><h3>🧭 下周建议</h3><ul>'+tips.map(function(x){return '<li>'+esc(x)+'</li>';}).join('')+'</ul></div>'
      + '</div>'
      + (stubRows?'<div style="margin-top:14px"><b style="font-size:13px">顽固错词 Top '+stubborn.length+'</b><table style="margin-top:6px"><tr><th>单词</th><th>错次</th><th>错因</th></tr>'+stubRows+'</table></div>':'')
      + '<div style="margin-top:16px;text-align:right"><button class="btn ghost" data-act="reset">重置全部进度</button></div></div>';
  }

  /* ---------- 总渲染 ---------- */
  function render(){
    var st=$('#stage'); if(!st) return;
    if(S.view==='home'){
      st.innerHTML=homeHTML();
    }else{
      var body=S.view==='wrong'?wrongHTML():S.view==='rare'?rareHTML():S.view==='layers'?layersHTML():S.view==='report'?reportHTML():S.view==='lib'?libHTML():learnHTML();
      st.innerHTML=slimTop()+body;
    }
    var sp=$('#spellIn'); if(sp&&!sp.disabled) sp.focus();
    reportHeight();
  }
  V.render=render;

  /* ---------- 交互 ---------- */
  function answer(val){
    var q=S.cur; if(!q||q.answered) return;
    q.answered=true; q.picked=val;
    /* 译义题按中文词块模糊判分（命中任一义项即对，误判可在反馈区自判纠正）；拼写题保持精确比对 */
    q.correct=(q.type==='zh') ? zhHit(val,q.answer)
                              : (String(val).trim().toLowerCase()===String(q.answer).trim().toLowerCase());
    if(q.correct){
      S.combo=(S.combo||0)+1; if(S.combo>(S.bestCombo||0)) S.bestCombo=S.combo;
      fxPulse(true);
      if(S.combo>=5&&S.combo%5===0) fxCombo(S.combo);          /* 5/10/15/20 大爆发 */
      else fxFloat(PRAISE[Math.floor(Math.random()*PRAISE.length)]);
    }else{
      S.combo=0; fxPulse(false); fxShake();
    }
    if(q.first){ S.score.first++; if(q.correct) S.score.correct++; }
    var w=wordOf(q);
    var dr=dayRec();
    if(q.first){ if(isNew(q.id)) dr.new++; else dr.rev++; dr.total++; if(q.correct) dr.correct++; }
    if(q.correct && S.combo>(dr.maxCombo||0)) dr.maxCombo=S.combo;
    S.log.push({id:q.id,word:w.word,type:q.type,correct:q.correct,first:q.first,ts:now().toISOString()});
    if(!q.correct){
      var err=S.errPick||defaultErr(q.type,w);
      var r=S.wrong[q.id]||{count:0,reasons:[],last:'',mastered:false};
      r.count++; r.last=now().toISOString();
      if(r.reasons.indexOf(err)<0) r.reasons.push(err);
      r.mastered=false; S.wrong[q.id]=r;
    }
    save(); render();
  }

  /* ---------- 游戏特效层 ---------- */
  var PRAISE=['太棒了！','漂亮！','完美！','稳！','Nice!','Perfect!','继续！','手感来了！'];
  function fxLayer(){
    var el=document.getElementById('fxLayer');
    if(!el){ el=document.createElement('div'); el.id='fxLayer'; document.body.appendChild(el); }
    return el;
  }
  /* 中央大字飘起 */
  function fxFloat(text, cls){
    var el=document.createElement('div');
    el.className='fx-float '+(cls||'');
    el.textContent=text;
    el.style.left=(38+Math.random()*24)+'%';
    fxLayer().appendChild(el);
    setTimeout(function(){ el.remove(); }, 1300);
  }
  /* 撒花：从顶部喷彩色纸屑 */
  function fxConfetti(n){
    var colors=['#2f6b4f','#f59e0b','#ea7123','#3b82f6','#e0655f','#8b5cf6','#22c55e'];
    for(var i=0;i<(n||36);i++){
      var p=document.createElement('i');
      p.className='fx-conf';
      p.style.left=(Math.random()*100)+'%';
      p.style.background=colors[i%colors.length];
      p.style.animationDelay=(Math.random()*0.35)+'s';
      p.style.animationDuration=(1.1+Math.random()*0.9)+'s';
      if(i%3===0) p.style.borderRadius='50%';
      if(i%4===0){ p.style.width='6px'; p.style.height='6px'; }
      fxLayer().appendChild(p);
      (function(el){ setTimeout(function(){ el.remove(); }, 2400); })(p);
    }
  }
  /* 连击大爆发：中央大徽章 + 撒花 */
  function fxCombo(n){
    var el=document.createElement('div');
    var tier=n>=20?'t4':n>=10?'t3':'t2';
    el.className='fx-combo '+tier;
    el.innerHTML='<div class="fx-n">'+n+'</div><div class="fx-t">连击 COMBO</div>';
    fxLayer().appendChild(el);
    setTimeout(function(){ el.remove(); }, 1500);
    fxConfetti(n>=10?60:36);
  }
  /* 卡片震动（答错） */
  function fxShake(){
    var c=document.querySelector('.vcard'); if(!c) return;
    c.classList.remove('fx-shake'); void c.offsetWidth; c.classList.add('fx-shake');
  }
  /* 屏幕边缘脉冲（答对绿闪 / 答错红闪） */
  function fxPulse(ok){
    var el=document.createElement('div');
    el.className='fx-pulse '+(ok?'ok':'no');
    fxLayer().appendChild(el);
    setTimeout(function(){ el.remove(); }, 600);
  }

  /* ---------- 发音：预热引擎 + 缓存语音，点击即播 ---------- */
  var _voice=null, _warm=false;
  function pickVoice(){
    if(!window.speechSynthesis) return;
    var vs=window.speechSynthesis.getVoices(); if(!vs.length) return;
    /* 优先本地英文语音（本地引擎延迟最低），再任意 en 语音 */
    _voice=vs.filter(function(v){return /^en[-_]US/i.test(v.lang)&&v.localService;})[0]
        || vs.filter(function(v){return /^en/i.test(v.lang)&&v.localService;})[0]
        || vs.filter(function(v){return /^en[-_]US/i.test(v.lang);})[0]
        || vs.filter(function(v){return /^en/i.test(v.lang);})[0] || null;
  }
  function warmTTS(){
    if(_warm||!window.speechSynthesis) return; _warm=true;
    pickVoice();
    if(window.speechSynthesis.onvoiceschanged!==undefined){
      window.speechSynthesis.onvoiceschanged=pickVoice;
    }
    /* 静音预热：让 TTS 引擎提前初始化，首次点击不卡 */
    setTimeout(function(){
      try{
        var u=new SpeechSynthesisUtterance(' '); u.volume=0; u.rate=2;
        if(_voice) u.voice=_voice;
        window.speechSynthesis.speak(u);
      }catch(e){}
    }, 800);
  }
  function speak(){
    var w=wordOf(S.cur); if(!w||!window.speechSynthesis) return;
    try{
      window.speechSynthesis.cancel();
      var u=new SpeechSynthesisUtterance(w.word); u.lang='en-US'; u.rate=.85;
      if(_voice) u.voice=_voice;
      window.speechSynthesis.speak(u);
    }catch(e){}
  }
  function onAction(act,id){
    if(act==='view'){ if(id==='learn') S.libCtx=null; S.view=id; save(); render(); return; }
    if(act==='quick'){
      /* 一键继续：全局队列（到期复习优先 + 新词补位），复习词混合拼写/听音题型 */
      buildQueue(); S.libCtx=null; S.sessionEnd=false; S.cur=null; S.view='learn';
      save(); render(); return;
    }
    if(act==='lib'){ S.lib=id; S.view='lib'; save(); render(); return; }
    if(act==='libstart'){
      var nEl=document.getElementById('libN');
      var n=Math.max(5,Math.min(200,parseInt(nEl&&nEl.value,10)||30));
      S.libGoal=n; buildLibQueue(S.lib, n); S.libCtx=S.lib; S.sessionEnd=false;
      S.cur=null; S.view='learn'; save(); render(); return;
    }
    if(act==='goal'){
      var g=prompt('每日新学词数（10-100）', S.goal||30);
      if(g===null) return;
      var gv=Math.max(10,Math.min(100,parseInt(g,10)||30));
      var rv=prompt('每日复习上限（20-200，防复习量滚雪球）', S.revCap||60);
      S.goal=gv; if(rv!==null) S.revCap=Math.max(20,Math.min(200,parseInt(rv,10)||60));
      buildQueue(); S.cur=null; save(); render(); return;
    }
    if(act==='extra'){
      /* 超量加练：不动每日目标，临时再排一队（今天已答过的词不再出现） */
      var t=now(), k=todayStr();
      var doneIds={}; S.log.forEach(function(l){ if((l.ts||'').slice(0,10)===k) doneIds[l.id]=1; });
      var due=[], fresh=[];
      D.words.forEach(function(w){
        if(doneIds[w.id]) return;
        if(isNew(w.id)) fresh.push(w); else if(dueOf(w.id)<=t) due.push(w);
      });
      due.sort(function(a,b){ return dueOf(a.id)-dueOf(b.id); });
      fresh.sort(function(a,b){ return (a.freq||999999)-(b.freq||999999); });
      S.queue=due.slice(0,30).concat(fresh.slice(0,20)).map(function(w){ return w.id; });
      S.qi=0; S.cur=null; S.sessionEnd=false; save(); render(); return;
    }
    if(act==='reset'){ if(confirm('清空本机记单词进度（FSRS 排期、错词本、正确率）？')) V.reset(); return; }
    if(act==='ans'){ answer(id); return; }
    if(act==='zhflip'){
      /* 译义题自判答对：撤销误判（错词本回退、正确率回补、连击恢复） */
      var zq=S.cur;
      if(zq&&zq.type==='zh'&&zq.answered&&!zq.correct){
        zq.correct=true;
        var zr=S.wrong[zq.id];
        if(zr){ zr.count--; if(zr.count<=0) delete S.wrong[zq.id]; }
        var zl=S.log[S.log.length-1];
        if(zl&&zl.id===zq.id) zl.correct=true;
        var zdr=dayRec(); if(zq.first){ zdr.correct++; S.score.correct++; }
        S.combo=Math.max(1,(S.combo||0));
        save(); render();
      }
      return;
    }
    if(act==='spellgo'){ var el=$('#spellIn'); if(el) answer(el.value||''); return; }
    if(act==='speak'){ speak(); return; }
    if(act==='err'){ S.errPick=id; if(S.cur){ var r=S.wrong[S.cur.id]; if(r){ r.reasons=[id]; r.last=now().toISOString(); } } save(); render(); return; }
    if(act==='rate'){
      var q=S.cur, w=wordOf(q);
      var res=schedule(q.id,Number(id));
      S.log.push({id:q.id,word:w.word,type:'fsrs',rating:Number(id),
                  interval:res?res.days:null,ts:now().toISOString()});
      advance(); render(); return;   /* 评分即完成本题，直接下一题 */
    }
    if(act==='next'){ advance(); render(); return; }
    if(act==='master'){
      var r2=S.wrong[id]; if(r2){ r2.mastered=!r2.mastered; save(); render(); } return;
    }
  }
  V.onAction=onAction;

  document.addEventListener('click',function(e){
    var el=e.target.closest('[data-act]'); if(!el) return;
    onAction(el.dataset.act,el.dataset.id);
  });
  document.addEventListener('keydown',function(e){
    if(e.key==='Enter'&&e.target&&e.target.id==='spellIn'){
      e.preventDefault(); var el=$('#spellIn'); if(el) answer(el.value||'');
    }
  });

  /* ---------- 嵌入主台时上报高度（复用主台 sk3-height 协议） ---------- */
  function reportHeight(){
    try{ parent.postMessage({type:'sk3-height',h:document.documentElement.scrollHeight},'*'); }catch(e){}
  }
  (function(){
    var q=new URLSearchParams(location.search);
    /* 入口统一为功能卡片首页；只有 URL 显式指定视图时才直达 */
    S.view='home';
    var v=q.get('view'); if(v&&['home','learn','report','wrong','rare','layers'].indexOf(v)>=0) S.view=v;
    if(q.get('embed')==='1'){
      document.body.classList.add('embed');
      if(window.ResizeObserver) new ResizeObserver(reportHeight).observe(document.body);
      window.addEventListener('load',reportHeight);
      setTimeout(reportHeight,200); setTimeout(reportHeight,900); setTimeout(reportHeight,2000);
    }
  })();
  warmTTS();
  buildQueue(); nextQ(); render();
})();
