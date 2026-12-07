/* منطق الشعلة: يُحسب من سجل حضور الطالب (يوم، حالة) دون تخزين أرقام */
(function(){
  var LV=[
    {n:'شرارة',min:1,c:'#F59E0B'},
    {n:'لهب',min:7,c:'#E5484D'},
    {n:'شعلة النور',min:30,c:'#2F7DE1'},
    {n:'شعلة الفجر',min:90,c:'#8B5CF6'},
    {n:'شعلة الذهب',min:180,c:'#D4A24C'},
    {n:'فارس الفجر',min:365,c:'#F2A900'}
  ];
  function levelOf(c){var l=0;for(var i=0;i<LV.length;i++)if(c>=LV[i].min)l=i+1;return l}
  /* history: [[يوم 'YYYY-MM-DD', 'p'|'a'|'e'], ...]  from: تاريخ التصفير (الأيام بعده فقط تُحسب) */
  function calc(history,from){
    var byDay={};
    (history||[]).forEach(function(h){if(!h||!h[1])return;if(from&&h[0]<=from)return;byDay[h[0]]=h[1]});
    var days=Object.keys(byDay).sort(),count=0,abs=0,best=0;
    days.forEach(function(d){
      var v=byDay[d];
      if(v==='p'){count++;abs=0;if(count>best)best=count}
      else if(v==='a'){abs++;if(abs>=3&&count>0){var l=levelOf(count);count=l>=2?LV[l-2].min:0}}
      /* العذر: لا يزيد ولا يكسر */
    });
    var lvl=levelOf(count),cur=lvl?LV[lvl-1].min:0,nxt=lvl<LV.length?LV[lvl].min:null;
    return{count:count,lvl:lvl,abs:abs,best:best,bestLvl:levelOf(best),
      risk:count>0&&abs>=1,
      next:nxt?nxt-count:0,nextName:nxt?LV[lvl].n:'',
      pct:nxt?Math.round((count-cur)/(nxt-cur)*100):100,
      name:lvl?LV[lvl-1].n:'مطفأة',color:lvl?LV[lvl-1].c:'#CFC6BA'};
  }
  function riskText(f){
    if(!f.risk)return'';
    return f.abs===1?'فاتك يوم، ولديك مهلة يوم آخر':'فاتك يومان، وإن غبت غدًا ينزل مستواك';
  }
  function svg(lvl,size){
    var c=lvl?LV[lvl-1].c:'#CFC6BA',s=size||20,extra=lvl===6?'<circle cx="12" cy="13" r="10.5" fill="none" stroke="#FFE08A" stroke-width=".7" opacity=".8"/>':'';
    return'<svg width="'+s+'" height="'+s+'" viewBox="0 0 24 24" aria-hidden="true">'+extra+'<path fill="'+c+'" d="M12 1.5c.8 4.2 6.4 6.3 6.4 12.4a6.4 6.4 0 0 1-12.8 0c0-3.2 2.2-4.6 3.2-7.2.6 2 1.7 3.1 2.7 3.3C11.2 8.4 11 5 12 1.5z"/><path fill="#fff" opacity=".55" d="M12 12c.4 2 2.6 3 2.6 5.2a2.6 2.6 0 0 1-5.2 0c0-1.4.9-1.9 1.4-3 .3.8.7 1.2 1.2 1.3z"/></svg>';
  }
  window.Flame={LV:LV,calc:calc,riskText:riskText,svg:svg,levelOf:levelOf};
})();
