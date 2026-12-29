const Results = (() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const set = (id,text) => { $(id).textContent = text; };
  const fmt = (v,digits=0) => v.toLocaleString("en-US", {maximumFractionDigits:digits});
  const money = v => (v < -0.5 ? "−" : "") + "$" + fmt(Math.abs(v));
  const pct = v => fmt(v,2) + "%";
  const signed = v => (v >= 0.5 ? "+" : "") + money(v);
  const by = (list,key) => list.map(d => Math.abs(d[key]-d.truth)).sort((a,b)=>a-b);
  const at = (list,p) => list[Math.max(0,Math.ceil(p*list.length/100)-1)];
  const row = (container,values,cell="td") => {
    const tr = document.createElement("tr");
    for (const value of values) {
      const item = document.createElement(cell);
      item.textContent = value;
      tr.append(item);
    }
    container.append(tr);
  };
  function table(where,headers,rows) {
    const t = document.createElement("table");
    row(t.createTHead(),headers,"th");
    const body = t.createTBody();
    for (const values of rows) row(body,values);
    where.replaceChildren(t);
  }

  // The mini chart uses the same signed differences as the yearly calculation.
  function annualChart(rows) {
    const sorted = [...rows].sort((a,b)=>a.year-b.year);
    const diff = sorted.map(y=>y.ultimate_loss-y.portfolio_loss);
    const lo = Math.min(0,...diff), hi = Math.max(0,...diff);
    const y = amount => 38 - 34*(amount-lo)/(hi-lo || 1);
    const step = 80/sorted.length, width = Math.min(12,step*.72);
    const svg = $("byYear");
    svg.setAttribute("viewBox","0 0 80 54");
    const bars = diff.map((amount,i)=>{
      const height = Math.abs(y(amount)-y(0));
      return '<rect x="'+((i+.5)*step-width/2)+'" width="'+width+'" y="'+
        Math.min(y(0),y(amount))+'" height="'+height+'" opacity="'+(amount<0 ? .52 : .92)+'"/>';
    });
    svg.innerHTML = '<path d="M0 '+y(0)+'h80" stroke="#8993a4" stroke-width=".7"/>'+bars.join("")+
      '<g fill="#596477" font-size="9"><text y="51">'+sorted[0].year+'</text>'+
      '<text x="80" y="51" text-anchor="end">'+sorted.at(-1).year+'</text></g>';
    $("annual").hidden = rows.length<2 || Math.max(hi,-lo)<.5;
    $("annual").title = "Difference from plain LDF by year\n"+
      sorted.map((r,i)=>r.year+"   "+signed(diff[i])).join("\n");
  }
  $("annual").onclick=()=>tab("detail");

  // Draw both empirical quantile curves on one scale. Keep a selected percentile
  // for keyboard and touch users, and preview any other percentile with the mouse.
  let series, name, pinned = 50;
  const plotBox = $("plot"), svg = $("chart");
  const presets = [...document.querySelectorAll("[data-percentile]")];
  const compact = new Intl.NumberFormat("en-US",{notation:"compact",maximumSignificantDigits:3});
  function point(i,x,y) {
    return '<g transform="translate('+x+' '+y+')" class="'+(i?"second":"first")+
      '" fill="currentColor" stroke="white" stroke-width="1.6">'+
      (i?'<path d="M0-6.5 6.5 0 0 6.5-6.5 0Z"/>':'<circle r="5.3"/>')+'</g>';
  }
  function plot(printing = false) {
    const w = printing ? 700 : svg.clientWidth, h = printing ? 235 : svg.clientHeight;
    if (!w || !h || !series) return;
    svg.setAttribute("viewBox","0 0 "+w+" "+h);
    const narrow = w < 560, direct = w >= 610;
    const top = Math.max(1,...series.map(s=>at(s,95)));
    const magnitude = 10**Math.floor(Math.log10(top/4));
    const tick = ([1,1.25,1.5,2,2.5,3,4,5,6,7.5,8,10].find(n=>n*magnitude>=top/4)??10)*magnitude;
    const short = value => "$"+(value>=1e15 ? value.toExponential(1) : compact.format(value));
    const labels = Array.from({length:5},(_,i)=>short(tick*i));
    const left = Math.max(narrow?38:46,Math.max(...labels.map(l=>l.length))*7+9);
    const right = w-(direct?112:15), base = h-29;
    const x = p => left+(right-left)*p/95, y = value => base-(base-16)*(value/tick/4);
    const paths = series.map(s=>Array.from({length:191},(_,i)=>x(i/2)+" "+y(at(s,i/2))));
    let body = '<defs><pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse">'+
      '<path stroke="#c8d3ed" stroke-width="1" d="M-1 1 1-1M0 5 5 0M4 6 6 4"/></pattern></defs>';
    labels.forEach((label,i)=>{
      const v = y(i*tick);
      body+='<path '+(i?'class="rule"':'stroke="#aab1bf"')+' d="M'+left+' '+v+'H'+right+'"/>'+
        '<text text-anchor="end" x="'+(left-10)+'" y="'+(v+4)+'">'+label+'</text>';
    });
    for(const p of (narrow?[0,25,50,75,95]:[0,10,20,30,40,50,60,70,80,90,95])) {
      if(p===90 && right-left<670) continue;
      body+='<text class="xtick" x="'+x(p)+'" y="'+(h-6)+'" text-anchor="middle">'+p+'%</text>';
    }
    // Hatch only the gap. An area to zero would imply a third quantity.
    body+='<path fill="url(#hatch)" d="M'+paths[0].join("L")+"L"+[...paths[1]].reverse().join("L")+'Z"/>';
    const ends = series.map(s=>y(at(s,95)));
    const lastLabels = ends.slice();
    if(Math.abs(ends[0]-ends[1])<25) {
      const above=ends[0]<=ends[1]?0:1;
      lastLabels[above]=Math.max(12,Math.min(base-25,(ends[0]+ends[1])/2-12.5));
      lastLabels[1-above]=lastLabels[above]+25;
    }
    paths.forEach((path,i)=>{
      const cls = i?"second":"first";
      body+='<path class="curve '+cls+'" stroke="currentColor" d="M'+path.join("L")+'"/>';
      if(direct) body+='<path class="'+cls+'" stroke="currentColor" fill="none" d="M'+right+' '+
        ends[i]+'l13 '+(lastLabels[i]-ends[i])+'h4"/>'+
        '<text class="direct '+cls+'" x="'+(right+22)+'" y="'+(lastLabels[i]+4)+'">'+(i?"Plain LDF":name)+'</text>';
    });
    svg.innerHTML=body+'<g id="mark"></g><g id="tip"></g>';
    const ticks=svg.querySelectorAll(".xtick");
    const tip=$("tip");
    function show(p) {
      const u=x(p), values=series.map(s=>at(s,p)), yy=values.map(y);
      const same=money(values[0])===money(values[1]);
      for(const t of ticks) t.style.visibility=Math.abs(Number(t.getAttribute("x"))-u)<34?"hidden":"";
      $("mark").innerHTML='<path stroke="#7c879a" stroke-dasharray="3 3" d="M'+u+' 11V'+(base+3)+'"/>'+
        point(0,u,yy[0])+point(1,u,yy[1])+
        '<text class="tick" x="'+u+'" y="'+(h-6)+'" text-anchor="middle">'+p+'%</text>';
      // Label the curves directly, keeping the readout away from axis and end labels.
      const above = yy[0]<=yy[1] ? 0 : 1;
      const topY = yy[above], lowY = yy[1-above];
      const prices = values.map(v=>money(v).length>11?short(v):money(v));
      const space = Math.max(...prices.map(t=>t.length))*8+18;
      const nearStart = u-left<space, nearEnd = right-u<space;
      tip.innerHTML=prices.map((price,i)=>{
        if(i && same) return "";
        const upper=i===above || same;
        let before=upper, ty=upper?topY-11:lowY+19;
        if(nearStart || nearEnd || lowY>base-24) {
          before=u-left>right-u;
          const anchor = Math.min(base-22,Math.max(17,topY-30));
          ty=upper ? anchor : anchor+18;
        }
        const cls=same?"tick":i?"direct second":"direct first";
        return '<text class="'+cls+'" x="'+(u+(before?-10:10))+'" y="'+ty+
          '" text-anchor="'+(before?"end":"start")+'">'+price+'</text>';
      }).join("");
      plotBox.setAttribute("aria-valuenow",String(p));
      plotBox.setAttribute("aria-valuetext",p+"%, "+name+" "+money(values[0])+", plain LDF "+money(values[1]));
    }
    function select(p) {
      pinned=Math.min(95,Math.max(0,p));
      for (const b of presets) b.setAttribute("aria-pressed",String(+b.dataset.percentile===pinned));
      show(pinned);
    }
    const position = e=>Math.min(95,Math.max(0,Math.round((e.clientX-svg.getBoundingClientRect().left-left)*95/(right-left))));
    for(const b of presets) b.onclick=()=>select(+b.dataset.percentile);
    svg.onpointermove=e=>{if(e.pointerType==="mouse") show(position(e));};
    svg.onpointerdown=e=>select(position(e));
    svg.onpointerleave=()=>show(pinned);
    plotBox.onkeydown=e=>{
      const moves={ArrowLeft:pinned-1,ArrowDown:pinned-1,ArrowRight:pinned+1,ArrowUp:pinned+1,
        PageUp:pinned+10,PageDown:pinned-10,Home:0,End:95};
      if(Object.hasOwn(moves,e.key)) { e.preventDefault(); select(moves[e.key]); }
    };
    select(pinned);
  }
  new ResizeObserver(()=>plot(window.matchMedia("print").matches)).observe(svg);
  window.addEventListener("beforeprint",()=>plot(true));
  window.addEventListener("afterprint",()=>plot());

  function reportSettings(r,triangles) {
    const o=r.options;
    const settings=[
      ["Inputs",triangles?"Triangles":"LDFs"],
      ["Claim size CV",pct(100*o.sizeCV)],["Account severity CV",pct(100*o.accountCV)],
      ["Incurred signal",pct(100*o.signal)],["Booking noise",pct(100*o.noise)]
    ];
    if (triangles) {
      settings.push(["Open mix effect",pct(100*o.statusEffect)],["Loss tail",o.tailLoss],["Count tail",o.tailCount]);
    } else {
      settings.push(["Outside severity",o.outside??"Account only"],["Annual trend",o.trend*100+"%"],["Credibility (K)",o.credibility]);
      if(r.synthetic) settings.push(["Reports per age",o.simReports]);
    }
    $("runSettings").replaceChildren();
    for(const [label,value] of settings) {
      const item=document.createElement("div");
      const dt=document.createElement("dt"), dd=document.createElement("dd");
      dt.textContent=label;
      dd.textContent=value;
      item.append(dt,dd);
      $("runSettings").append(item);
    }
  }

  function tab(id) {
    document.querySelectorAll("[data-tab]").forEach(b=>{
      $(b.dataset.tab).hidden=b.dataset.tab!==id;
      b.setAttribute("aria-pressed",String(b.dataset.tab===id));
    });
    if (id==="performance") plot();
  }
  for (const b of document.querySelectorAll("[data-tab]")) b.onclick=()=>tab(b.dataset.tab);
  $("seeActuals").onclick=()=>tab("history");

  function draw(r,demo) {
    const s=r.summary, triangles=s.method==="triangle", n=s.trials;
    name=triangles?"Open claims":"LDF-only";
    const source = demo ? "Demo data" : r.synthetic ? "Synthetic account" : "Imported data";
    const years = r.rows.map(row=>row.year);
    const range = Math.min(...years)===Math.max(...years) ? years[0] : Math.min(...years)+"–"+Math.max(...years);
    set("origin",source);
    set("description",r.synthetic?years.length+" assumed ages":(years.length===1?"Accident year ":"Accident years ")+range);
    set("sourceDetail",r.synthetic?"Assumed account":years.length+(years.length===1?" accident year":" accident years"));
    set("methodTitle",name); set("model",money(r.model));
    set("development",signed(r.model-r.incurred)+" development");
    set("plain",money(r.plain)); set("difference",signed(r.model-r.plain));
    set("relative",s.adjustmentPct==null?"Zero comparison base":s.adjustmentPct===0?"Same as plain LDF":
      pct(Math.abs(s.adjustmentPct))+(s.adjustmentPct>0?" above":" below")+" plain LDF");
    for (const id of ["model","plain","difference"]) {
      $(id).classList.toggle("long",$(id).textContent.length>(id==="difference"?9:11));
    }
    annualChart(r.rows);
    const alert = r.warnings.find(t=>/Synthetic account|in-sample|No reported claims|One year with no outside/.test(t));
    $("important").hidden=!r.warnings.length;
    set("important",r.warnings.length?(alert || r.warnings[0])+" See Calculation for all notes.":"");
    set("trialCount",fmt(n)+" paired trials");
    series=[by(r.draws,"model"),by(r.draws,"plain")];
    $("metrics").replaceChildren();
    const counts=[r.wins,n-r.wins-r.ties];
    const metrics=series.map((v,i)=>[money(at(v,50)),money(at(v,90)),pct(i?s.ldfErrorPct:s.modelErrorPct),pct(100*counts[i]/n)]);
    table($("mobileMetrics"),["Measure",name,"Plain LDF"],
      ["Median error","90th percentile","Total error %","Trials won"].map((label,i)=>[label,metrics[0][i],metrics[1][i]]));
    metrics.forEach((values,i)=>{
      row($("metrics"),[i?"Plain LDF":name,...values.slice(0,3)]);
      const wins=$("metrics").lastElementChild.insertCell();
      const track=document.createElement("span"), amount=document.createElement("span");
      track.className="track";
      track.append(document.createElement("i"));
      track.firstChild.style.width=100*counts[i]/n+"%";
      amount.className="fraction"; amount.textContent=values[3];
      wins.append(track,amount);
    });
    const closer=counts[0]>counts[1]?name:"Plain LDF";
    const caption=counts[0]===counts[1] ?
      (r.ties===n?"Both estimates tied in every trial.":"Each method was closer in "+fmt(counts[0])+" trials.") :
      closer+" was closer in "+fmt(Math.max(...counts))+" of "+fmt(n)+" trials.";
    set("takeaway",caption+(r.ties && r.ties!==n?" Ties accounted for "+pct(100*r.ties/n)+".":""));
    set("meaning",triangles && r.options.statusEffect ?
      "This scenario lets the share of open claims affect booked amounts." :
      "These assumptions make plain LDF correct on average.");
    set("actualCount",s.observedYears||"");
    reportSettings(r,triangles);
    set("formula",triangles?"The account estimate adds development on open claims, positive incurred losses and late reports, with a zero floor.":
      "Latest-year severity is "+money(r.severity)+" ("+pct(r.weight*100)+" account, "+pct((1-r.weight)*100)+" outside). Development = ultimate claims × severity × (1 − 1 / loss LDF).");
    $("yearHead").replaceChildren(); $("yearBody").replaceChildren();
    row($("yearHead"),["Year","Incurred","Reports","Loss LDF","Count LDF",name,"Plain LDF"],"th");
    for(const y of r.rows) row($("yearBody"),[y.year,money(y.incurred),fmt(y.reported),fmt(y.loss_ldf,5),
      fmt(y.count_ldf,5),money(y.ultimate_loss),money(y.portfolio_loss)]);
    row($("yearBody"),["Total",money(r.incurred),"","","",money(r.model),money(r.plain)]);
    if(triangles) {
      table($("breakdown"),["Year","Age (mo)","Open","On open","On incurred","Late loss","Difference"],
        r.rows.map(y=>[y.year,y.age,y.open,money(y.open_development),money(y.incurred_development),
          money(y.unreported),signed(y.ultimate_loss-y.portfolio_loss)]));
    } else {
      table($("breakdown"),["Year","Ult. claims","Severity","Development","Difference"],
        r.rows.map(y=>[y.year,fmt(y.ultimate_count,3),money(y.severity),signed(y.ultimate_loss-y.incurred),
          signed(y.ultimate_loss-y.portfolio_loss)]));
    }
    $("warnings").replaceChildren();
    for(const warning of r.warnings) {
      const p=document.createElement("div"); p.className="notice"; p.textContent=warning; $("warnings").append(p);
    }
    const known=r.observed;
    $("backtest").replaceChildren();
    if (known) {
      const view=document.createElement("div"); view.className="scroll";
      table(view,["Year","Actual",name,"Plain LDF","Error · "+name,"Error · plain"],
        r.rows.filter(y=>y.actual!=null).map(y=>[y.year,money(y.actual),money(y.ultimate_loss),
          money(y.portfolio_loss),money(Math.abs(y.ultimate_loss-y.actual)),money(Math.abs(y.portfolio_loss-y.actual))]));
      const p=document.createElement("p");
      p.textContent="Mean absolute error over "+known.years+" known year(s): "+money(known.modelMae)+" for "+name+
        " and "+money(known.plainMae)+" for plain LDF. These are year-level errors, separate from trial totals.";
      $("backtest").append(p,view);
    } else {
      const p=document.createElement("p"); p.className="notice";
      p.textContent="No known outcomes supplied. The simulation results do not measure historical accuracy.";
      $("backtest").append(p);
    }
    plot();
  }
  return {draw,tab};
})();
