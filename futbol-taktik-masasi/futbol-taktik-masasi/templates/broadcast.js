// Yayın saati maç dakikasından bağımsızdır. Her seek aynı kareyi üretir.
window.MatchBroadcast = class {
  constructor(engine,root,svg,esc) {
    this.e=engine; this.svg=svg; this.esc=esc;
    this.feed=engine.scenario.broadcast;
    this.base=engine._initialTVPlayers ||= engine.compiled.players.map(p=>[p,p.label,p.number]);
    this.layer=svg("g",{"id":"tm-analysis"},engine.cameraG);
    engine.cameraG.insertBefore(this.layer,engine.playersG);
    this.el=document.createElement("div");
    this.el.className="tv";
    root.classList.add("with-tv");
    root.appendChild(this.el);
    this.el.innerHTML='<div class="tv-top"></div><div class="tv-graph"></div><div class="tv-note"></div><div class="tv-rail"></div>';
    [this.top,this.graph,this.note,this.rail]=this.el.children;
    this.span=Math.max(90,...this.feed.items.map(r=>r.minute));
    this.colors=["#ffdc57","#71d5ff"];
    this.marks=this.feed.items.map((r,i)=>{
      const card=r.type==="card", sub=r.type==="substitution", goal=r.type==="goal";
      const color=card?(/red|kırmızı/i.test(r.detail)?"#ff5a55":"#ffdc57"):this.colors[+(r.team==="away")];
      const shape=card?"■":sub?"↔":goal?"●":r.type==="var"?"V":"×";
      const x=r.minute*100/this.span;
      const dup=this.feed.items.slice(0,i).filter(a=>a.minute===r.minute && a.team===r.team).length;
      return '<b style="left:calc('+x+'% + '+dup*18+'px);top:'+(r.team==="home"?-16:14)+'px;color:'+color+'">'+shape+'</b>';
    }).join("");
  }
  seek(time) {
    const f=this.feed, c=this.cue=f.cues.filter(r=>r.t<=time).pop()||{};
    const next=f.cues.find(r=>r.t>time);
    const w=c.sweep && next?Math.min(1,(time-c.t)/(next.t-c.t)):0;
    const m=c.final?this.span:((c.minute||0)+w*((next?.minute??this.span)-(c.minute||0)));
    this.minute=m;
    const rows=f.items.filter(r=>c.final || r.minute<m ||
      (r.minute===m && (r.added||0)<=(c.added||0) && !c.before));
    const score=side=>rows.filter(r=>r.type==="goal" && r.team===side).length;
    this.score=c.final?[f.score.home,f.score.away]:f.complete?[score("home"),score("away")]:["–","–"];
    const lineupKey=rows.filter(r=>["card","substitution"].includes(r.type)).length;
    if(this.key!==lineupKey) this.e._layoutCache?.clear();
    this.key=lineupKey;
    this.sentOff=new Set();
    for(const [p,name,number] of this.base) {
      p.label=name; p.number=number;
      for (const r of rows) {
        if (r.team!==p.team) continue;
        if (r.type==="substitution" && r.out===p.label && r.player) {
          p.label=r.player; p.number=r.number??null;
        }
        if (r.type==="card" && r.player===p.label && /red|kırmızı/i.test(r.detail))
          this.sentOff.add(p.id);
      }
    }
    const clip=f.clips.find(a=>a.t<=time && time<a.until);
    return clip?clip.at+(time-clip.t)*clip.rate:time;
  }
  nameVisible(p,focus) {
    const c=this.cue;
    if(c.names) return c.names.includes(p.id)||c.names.includes(p.label);
    return !c.compact || focus.keep[p.id]>.05;
  }
  draw(time,t) {
    const c=this.cue,e=this.e,E=this.esc,dt=time-(c.t||0);
    const stamp=c.final?"MS":Math.floor(this.minute)+(c.added?"+"+c.added:"")+"′";
    const badges='<i>'+E(stamp)+'</i><b>'+E(e.teams.home.short)+'</b><strong>'+this.score.join(" – ")+'</strong><b>'+E(e.teams.away.short)+'</b>';
    this.top.innerHTML='<div>'+badges+'</div><span>'+E(c.tag||e.scenario.meta.eyebrow||"TAKTİK MASASI")+'</span><em>'+E(e.scenario.meta.brand||"")+'</em>';
    this.note.innerHTML=c.text?'<small>'+E(c.kicker||"TAKTİK MASASI")+'</small>'+E(c.text):"";
    const prev=this.feed.cues[this.feed.cues.indexOf(c)-1];
    const elapsed=prev?.text===c.text && prev?.kicker===c.kicker ? 1 : dt;
    this.note.style.opacity=c.text?Math.min(1,elapsed*6+.1):0;
    this.note.style.transform="translateY("+Math.max(0,12-elapsed*65)+"px)";
    this.rail.innerHTML='<span>'+E(this.feed.source)+'</span><div><u style="width:'+Math.min(100,this.minute*100/this.span)+'%"></u>'+this.marks+'</div><small>● Gol　↔ Değişiklik　■ Kart　V VAR</small>';
    this.graph.style.display=c.chart?"block":"none";
    if(c.chart) this.chart(c.chart,Math.min(1,dt/Math.max(.2,(c.duration||5)-1)));
    this.layer.innerHTML="";
    for (const tool of this.feed.tools) if(time>=tool.t && time<tool.until) this.annotate(tool,t,time);
    const dim=c.hidePlayers?"0":"1";
    e.playersG.style.opacity=dim;
    e.labelsG.style.opacity=dim;
    e.ballG.style.opacity=c.hideBall?"0":"1";
    e.fxG.style.opacity=c.hideFx?"0":"1";
  }
  chart(kind,p) {
    const f=this.feed,isX=kind==="xg",flow=f.xgflow,colors=this.colors;
    const max=isX?Math.max(.1,...flow.home.concat(flow.away).map(v=>v[1])):Math.max(1,...f.momentum.map(a=>Math.abs(a.v)));
    const X=m=>40+Math.min(1,m/this.span)*1120;
    const Y=v=>isX?350-v/max*295:198-v/max*143;
    let g="";
    for(let m=0;m<=this.span;m+=15) {
      g+='<path d="M'+X(m)+' 25V356" stroke="#425461" stroke-dasharray="4 5"/><text x="'+X(m)+'" y="391" text-anchor="middle" fill="#b4c7d0" font-size="22">'+m+'′</text>';
    }
    g+='<path d="M40 '+Y(0)+'H1160" stroke="#b9c5cc" stroke-width="2"/><g clip-path="inset(0 '+(100*(1-p))+'% 0 0)">';
    if(isX){
      ["home","away"].forEach((side,i)=>{
        let path="M40 350";
        for(const [m,v] of flow[side]) path+="H"+X(m)+"V"+Y(v);
        g+='<path d="'+path+'" fill="none" stroke="'+colors[i]+'" stroke-width="7" stroke-linejoin="round"/>';
      });
    }else for(const a of f.momentum) {
      g+='<path d="M'+X(a.m)+' 198V'+Y(a.v)+'" stroke="'+colors[+(a.v<0)]+'" stroke-width="8" stroke-linecap="round"/>';
    }
    for(const a of f.items.filter(a=>a.type==="goal")){
      const x=X(a.minute),col=colors[+(a.team==="away")];
      g+='<path d="M'+x+' 25V350" stroke="'+col+'" opacity=".7" stroke-dasharray="5 6"/><circle cx="'+x+'" cy="'+(a.team==="home"?20:342)+'" r="9" fill="'+col+'"/>';
    }
    this.graph.innerHTML='<small>MAÇ AKIŞI　 /　 '+(isX?"ŞUT VERİSİ":"BASKI")+'</small><h2>'+(isX?"Birikimli gol beklentisi":"Hücum momentumu")+'</h2><svg viewBox="0 0 1200 410">'+g+'</g></svg><footer>'+
      ["home","away"].map((side,i)=>'<strong style="color:'+colors[i]+'">'+this.esc(this.e.teams[side].name)+(isX&&p===1?"　"+(f.xg_toplam?f.xg_toplam[side]:flow[side].at(-1)[1]).toFixed(2).replace(".",","):"")+'</strong>').join("")+'</footer>';
  }
  annotate(a,t,time) {
    const e=this.e,C=e.compiled,col=a.color||"#d4ff2a";
    const refs=a.refs.map(r=>typeof r==="string"?C.posAt(C.playersById[r],t):r);
    const grp=this.svg("g",{opacity:Math.min(1,(time-a.t)*5,(a.until-time)*6)},this.layer);
    const project=r=>e.project(r[0],r[1],0);
    const path=(arr,closed=false,dash=false,width=4)=>{
      const pts=arr.map(project).map(q=>q.x+","+q.y).join(" ");
      this.svg(closed?"polygon":"polyline",{points:pts,fill:closed?col:"none","fill-opacity":.19,stroke:col,
        "stroke-width":width,"stroke-linecap":"round","stroke-linejoin":"round",
        "stroke-dasharray":dash?"13 9":"none","stroke-dashoffset":-time*22},grp);
    };
    const [A,B]=refs;
    let label=a.label||"",pos=a.at||A;
    if(a.kind==="offside") path([[A[0],0],[A[0],100]],false,true);
    else if(a.kind==="compact") {
      const mean=i=>refs.reduce((s,r)=>s+r[i],0)/refs.length;
      const x=mean(0),y=mean(1);
      refs.sort((r,s)=>Math.atan2(r[1]-y,r[0]-x)-Math.atan2(s[1]-y,s[0]-x));
      path(refs,true);
    } else if(a.kind==="count") {
      const x=[A[0],B[0]].sort((a,b)=>a-b),y=[A[1],B[1]].sort((a,b)=>a-b),n=[0,0];
      for(const pl of C.players) if(pl.bornAt<=t && !this.sentOff.has(pl.id)){
        const [u,v]=C.posAt(pl,t);
        if(x[0]<=u && u<=x[1] && y[0]<=v && v<=y[1]) n[+(pl.team==="away")]++;
      }
      path([A,[A[0],B[1]],B,[B[0],A[1]]],true,true);
      if(a.show_count) label=n.join(" × ");
    } else if(["vision","shadow","lane","alternative"].includes(a.kind)){
      const dx=B[0]-A[0],dy=B[1]-A[1],len=Math.hypot(dx,dy)||1;
      const shift=(r,k)=>[r[0]-dy/len*k,r[1]+dx/len*k].map(v=>Math.min(100,Math.max(0,v)));
      const w=a.width||7;
      if(a.kind==="alternative"){
        path(refs,false,true);
        const base=[B[0]-dx/len*2,B[1]-dy/len*2];
        path([shift(base,1.6),B,shift(base,-1.6)],true);
      } else if(a.kind==="lane") path([shift(A,2),shift(B,2),shift(B,-2),shift(A,-2)],true);
      else path([A,shift(B,w),shift(B,-w)],true,a.kind==="shadow");
    } else {
      path(refs,false,a.kind==="gap");
      if(a.kind==="gap") for(const r of refs) path([[r[0],r[1]-3],[r[0],r[1]+3]]);
    }
    if(label) {
      const q=project(pos), w=label.length*12+30;
      this.svg("rect",{x:q.x-w/2,y:q.y-19,width:w,height:37,rx:6,fill:"#081820",stroke:col},grp);
      this.svg("text",{x:q.x,y:q.y+6,fill:col,"font-size":19,"font-weight":850,"text-anchor":"middle"},grp).textContent=label;
    }
  }
};
