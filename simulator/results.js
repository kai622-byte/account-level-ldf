const Results = (() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const set = (id,text) => { $(id).textContent = text; };
  const fmt = (v,digits=0) => v.toLocaleString("en-US", {maximumFractionDigits:digits});
  const money = v => (v < -0.5 ? "−" : "") + "$" + fmt(Math.abs(v));
  const pct = v => fmt(v,2) + "%";
  const signed = v => (v > 0 ? "+" : "") + money(v);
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

  // Each line is a separate empirical quantile curve. Full paired data stay in the CSV.
  let series, name, percentile = 50;
  function plot() {
    const svg = $("chart"), w = svg.clientWidth, h = svg.clientHeight;
    if (!w || !series) return;
    const left = 66, right = w-14, base = h-27;
    const top = Math.max(1,...series.map(s=>at(s,95)));
    const step = 10 ** Math.floor(Math.log10(top/4));
    const max = 4*step*Math.ceil(top/(4*step));
    const x = p => left+(right-left)*p/95, y = v => base-(base-13)*v/max;
    const compact = new Intl.NumberFormat("en-US",{notation:"compact",maximumSignificantDigits:3});
    let body = "";
    for (let i=0;i<=4;i++) {
      const v=max*i/4;
      body += '<path stroke="#e2eae9" d="M'+left+' '+y(v)+'H'+right+'"/><text text-anchor="end" x="'+
        (left-10)+'" y="'+(y(v)+4)+'">$'+compact.format(v)+'</text>';
    }
    for (const p of [0,25,50,75,95]) {
      body += '<text x="'+x(p)+'" y="'+(h-5)+'" text-anchor="middle">'+p+'%</text>';
    }
    const colors = ["#0c9077","#596bc1"];
    series.forEach((s,j) => {
      const d = Array.from({length:191},(_,i)=> (i ? "L":"M")+x(i/2)+" "+y(at(s,i/2))).join(" ");
      body += '<path d="'+d+'V'+base+'H'+left+'Z" fill="'+colors[j]+'" opacity=".055"/>'+
        '<path d="'+d+'" stroke="'+colors[j]+'" stroke-width="2.6" stroke-linejoin="round" fill="none"/>';
    });
    svg.innerHTML = body + '<g id="mark"></g>';
    function show(p) {
      percentile = Math.max(0,Math.min(95,Math.round(p)));
      const u=x(percentile), a=at(series[0],percentile), b=at(series[1],percentile);
      $("mark").innerHTML='<path stroke="#80959b" stroke-dasharray="4 3" d="M'+u+' 8V'+base+'"/>'+
        [a,b].map((v,j)=>'<circle cx="'+u+'" cy="'+y(v)+'" r="4.5" fill="'+colors[j]+'" stroke="white" stroke-width="2"/>').join("");
      const tip=$("tip");
      tip.textContent="Percentile "+percentile+"\n"+name+"   "+money(a)+"\nPlain LDF   "+money(b);
      tip.hidden=false;
      tip.style.left=Math.max(0,u+tip.offsetWidth+12>w ? u-tip.offsetWidth-9 : u+9)+"px";
    }
    function hide() { $("mark").replaceChildren(); $("tip").hidden=true; }
    hide();
    svg.onpointermove=svg.onpointerdown=e=>show((e.clientX-svg.getBoundingClientRect().left-left)*95/(right-left));
    svg.onpointerleave=$("plot").onblur=hide;
    $("plot").onfocus=()=>show(percentile);
    $("plot").onkeydown=e=>{
      if (["ArrowRight","ArrowLeft"].includes(e.key)) {
        e.preventDefault();
        show(percentile+(e.key==="ArrowRight"?1:-1));
      }
    };
  }
  new ResizeObserver(plot).observe($("chart"));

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
    const description = (triangles?"Triangles":"Industry LDFs")+" · "+(r.synthetic?years.length+" ages":range);
    set("origin",source); set("description",description); set("runInfo","Seed "+r.options.seed);
    set("dataset",source); set("sourceDetail",description);
    set("methodTitle",name+" ultimate"); set("model",money(r.model));
    set("development",signed(r.model-r.incurred)+" development");
    set("plain",money(r.plain)); set("difference",signed(r.model-r.plain));
    set("relative",s.adjustmentPct==null?"Zero comparison base":s.adjustmentPct===0?"Same as plain LDF":
      pct(Math.abs(s.adjustmentPct))+(s.adjustmentPct>0?" above":" below")+" plain LDF");
    const alert = r.warnings.find(t=>/Synthetic account|in-sample|No reported claims|One year with no outside/.test(t));
    $("important").hidden=!r.warnings.length;
    set("important",(alert || r.warnings[0])+"  See Calculation for all notes.");
    set("trialCount",fmt(n)+" paired trials");
    document.querySelector(".accountName").textContent=name;
    series=[by(r.draws,"model"),by(r.draws,"plain")];
    $("metrics").replaceChildren();
    series.forEach((v,i)=>row($("metrics"),[i?"Plain LDF":name,money(at(v,50)),money(at(v,90)),
      pct(i?s.ldfErrorPct:s.modelErrorPct)]));
    const counts=[r.wins,r.ties,n-r.wins-r.ties];
    $("wins").replaceChildren();
    counts.forEach((v,i)=>{
      $("splitBar").children[i].style.width=v/n*100+"%";
      const span=document.createElement("span");
      span.textContent=[name,"Ties","Plain LDF"][i]+" "+pct(100*v/n);
      $("wins").append(span);
    });
    const baseline=triangles && r.options.statusEffect ?
      "The open mix effect changes booked amounts with the account’s share of open claims." :
      "The plain LDF matches average development by design. Try changing the signal or booking noise.";
    set("meaning","Both forecasts use the same simulated accounts. "+baseline);
    set("actualCount",s.observedYears);
    set("formula",triangles?"The account estimate adds development on open claims, positive incurred losses and late reports, with a zero floor.":
      "Severity used at the latest year’s level: "+money(r.severity)+" · "+pct(r.weight*100)+" account, "+pct((1-r.weight)*100)+" outside. Development = ultimate claims × severity × (1 − 1 / loss LDF).");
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
