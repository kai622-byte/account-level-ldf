const LOCAL_BRIDGE = false;
const PINNED_GATEWAY = null;
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const modes = ["ldf","triangle"];
  const demo = mode => ({
    files: {...SAMPLE[mode]}, sample:true,
    options:{...Simulation.defaults,...(mode==="ldf" ? {outside:25000,trend:0.03} : {})}
  });
  const data = {ldf:demo("ldf"), triangle:demo("triangle")};
  const percentFields = ["trend","sizeCV","accountCV","signal","noise","statusEffect"];
  const keys = Object.keys(Simulation.defaults);
  let mode = "ldf", current, loading = false;
  const mobile = window.matchMedia("(max-width: 840px)");
  function expandInputs(open) {
    $("toggleInputs").setAttribute("aria-expanded",String(open));
    $("controls").parentElement.classList.toggle("expanded",open);
  }
  $("toggleInputs").onclick=()=>expandInputs($("toggleInputs").getAttribute("aria-expanded")!=="true");
  function revealResults() {
    if (!mobile.matches) return;
    expandInputs(false);
    $("results").focus({preventScroll:true});
    window.scrollTo(0,0);
  }

  function sliders() {
    for (const slider of document.querySelectorAll("input[type=range]")) {
      slider.style.setProperty("--fill",slider.value*100/Number(slider.max)+"%");
      slider.parentNode.querySelector("output").textContent=slider.value+"%";
    }
  }
  function readControls() {
    const values={};
    for (const k of keys) {
      if(k==="outside" && !$(k).value) values[k]=null;
      else if(k==="trials") values[k]=Number($(k).value);
      else values[k]=$(k).valueAsNumber / (percentFields.includes(k)?100:1);
    }
    return values;
  }
  function controls() {
    const value=data[mode].options;
    for (const k of keys) {
      $(k).value=value[k]===null ? "" : percentFields.includes(k)?Number((value[k]*100).toFixed(8)):value[k];
    }
    for (const m of modes) $(m).setAttribute("aria-pressed",String(mode===m));
    $("triangleOptions").hidden=mode==="ldf";
    $("statusLabel").hidden=mode==="ldf";
    $("ldfOptions").hidden=mode==="triangle";
    $("reportsLabel").hidden=!current.synthetic;
    sliders();
  }
  function markChanged(changed) {
    $("stale").hidden=!changed; $("export").disabled=changed; $("connect").disabled=changed;
    $("runError").hidden=true;
    $("runInfo").textContent=changed?"Update pending":"Seed "+current.options.seed;
  }
  function setError(id,error) {
    $(id).textContent=error.message;
    $(id).hidden=false;
  }
  function evaluate(nextMode, files, sample, options) {
    const result=Simulation.run(nextMode,files,options);
    mode=nextMode;
    current=result;
    data[mode]={files,sample,options};
    controls(); markChanged(false);
    Results.draw(result,sample);
    resetSharing();
  }
  function loadMode(m) {
    const d=data[m];
    evaluate(m,d.files,d.sample,d.options);
    Results.tab("performance");
  }
  for(const m of modes) $(m).onclick=()=>{ if(mode!==m) loadMode(m); };
  $("reset").onclick=()=>{ data[mode]=demo(mode); loadMode(mode); };
  $("parameters").oninput=()=>{ sliders(); markChanged(true); };
  $("parameters").onsubmit=async e=>{
    e.preventDefault();
    if(loading) return;
    loading=true;
    $("run").disabled=true;
    $("runInfo").textContent="Simulating…";
    await new Promise(resolve=>setTimeout(resolve,25));
    try {
      evaluate(mode,data[mode].files,data[mode].sample,readControls());
      Results.tab("performance");
      revealResults();
    } catch(err) { markChanged(true); setError("runError",err); }
    finally { $("run").disabled=false; loading=false; }
  };

  const show=id=>$(id).showModal();
  document.querySelectorAll(".close").forEach(b=>b.onclick=()=>b.closest("dialog").close());
  $("how").onclick=()=>{ show("guide"); $("guide").scrollTop=0; };
  $("trialHelp").onclick=()=>{ show("guide"); $("assumptions").scrollIntoView(); };
  function download(name,text,type="text/csv") {
    const a=document.createElement("a");
    const url=URL.createObjectURL(new Blob([text],{type:type+";charset=utf-8"}));
    a.href=url; a.download=name;
    document.body.append(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),20000);
  }
  const labels = {
    ldf:"Industry LDFs", incurred:"Cumulative incurred", reported:"Cumulative reported count",
    open:"Open count at each valuation", account:"Account history", exposure:"Portfolio exposure"
  };
  let revision=0;
  function openImport(view,format=mode,drafts={}) {
    const rev=++revision;
    const ldf=format==="ldf", box=$("files"), prior=data[format], draft=drafts[format];
    const options=format===mode ? readControls() : {...prior.options};
    const readTables=()=>Object.fromEntries([...box.querySelectorAll("textarea")].map(t=>[t.dataset.key,t.value]));
    box.replaceChildren();
    $("importError").hidden=true;
    $("importTitle").textContent=view?"View or edit "+(ldf?"LDF data":"triangle data"):"Import data";
    $("importFormat").hidden=view;
    const choices=$("importFormat").querySelectorAll("button");
    for(const choice of choices) {
      choice.disabled=false;
      choice.setAttribute("aria-pressed",String(choice.dataset.mode===format));
      choice.onclick=()=>{
        if (format===choice.dataset.mode) return;
        drafts[format]={files:readTables()};
        if(ldf) Object.assign(drafts[format],{outside:$("importOutside").value,trend:$("importTrend").value});
        openImport(false,choice.dataset.mode,drafts);
      };
    }
    $("instructions").textContent=ldf?
      "Use one combined table or a schedule by age. For a schedule, add an account with matching ages or enter outside severity to simulate one.":
      "Match years and ages across all three triangles. Start with the oldest year and leave future cells blank. Without an account, the simulator uses the latest diagonal.";
    let reading=0;
    function loadingFiles(delta) {
      reading+=delta;
      if(rev!==revision) return;
      for(const button of [...choices,$("apply")]) button.disabled=reading>0;
    }
    for(const key of ldf?["ldf","account"]:["incurred","reported","open","account","exposure"]) {
      const section=document.createElement("div");section.className="file";
      const title=document.createElement("div"); title.className="filetitle";
      const label=document.createElement("strong");
      label.textContent=labels[key]+(["account","exposure"].includes(key)?" · optional":"");
      const actions=document.createElement("div"); actions.className="actions";
      function link(text,fn) {
        const b=document.createElement("button");b.className="link"; b.textContent=text;b.onclick=fn;actions.append(b);
      }
      link("Template",()=>download(key+".csv",key==="account"&&ldf?SAMPLE.scheduleAccount:SAMPLE[format][key]));
      if (key==="ldf") link("By age",()=>download("ldf-by-age.csv",SAMPLE.schedule));
      const file=document.createElement("input");file.type="file";file.accept=".csv,.tsv,.txt";
      file.setAttribute("aria-label","Choose "+labels[key]);
      const text=document.createElement("textarea");
      text.dataset.key=key; text.spellcheck=false; text.autocomplete="off";
      text.setAttribute("aria-label","Paste "+labels[key]);
      text.placeholder="or paste rows";
      text.rows=view?5:1;
      text.value=(view?prior:draft)?.files[key]??"";
      const entry=document.createElement("div");entry.className=view?"entry editing":"entry";
      const pick=document.createElement("label");pick.className="choose";
      const caption=document.createElement("span"), selected=document.createElement("small");
      selected.className="filename";
      pick.append(caption,file);
      function indicateData() {
        const filled=!!text.value.trim();
        caption.textContent=filled?"Replace file":"Choose file";
        section.classList.toggle("filled",filled);
        selected.textContent=filled ? file.files[0]?.name??"" : "";
      }
      indicateData();
      file.onchange=async()=>{
        const f=file.files[0];
        if(!f) return;
        text.value=""; text.disabled=true; file.disabled=true;
        $("importError").hidden=true;
        loadingFiles(1);
        try {
          if(!f.size || f.size>5*1024*1024) throw new Error("Choose a nonempty UTF-8 CSV or TSV up to 5 MB.");
          const contents=await f.text();
          if(revision===rev) text.value=contents;
        } catch(e) { if(revision===rev) setError("importError",e); }
        finally {
          text.disabled=false; file.disabled=false; indicateData(); loadingFiles(-1);
        }
      };
      text.oninput=()=>{ file.value=""; indicateData(); };
      link("Clear",()=>{if(!text.disabled){text.value="";file.value="";indicateData();}});
      title.append(label,actions);entry.append(pick,text);section.append(title,entry,selected);box.append(section);
    }
    if(ldf) {
      const pair=document.createElement("div");pair.className="pair";
      pair.innerHTML='<label>Outside severity ($)<input type="number" id="importOutside" step="any" placeholder="Use account only"></label>'+
        '<label>Trend (% / yr)<input type="number" id="importTrend" step="any"></label>';
      box.append(pair);
      // Never carry example pricing into an imported account.
      const reset=!view && prior.sample;
      $("importOutside").value=draft?.outside??(reset?"":options.outside??"");
      $("importTrend").value=draft?.trend??(reset?0:options.trend*100);
    }
    $("apply").disabled=false;
    $("apply").onclick=()=>{
      const contents=readTables();
      if(ldf) {
        options.outside=$("importOutside").value===""?null:$("importOutside").valueAsNumber;
        options.trend=$("importTrend").valueAsNumber/100;
      }
      const unchanged=view && Object.keys(contents).every(k=>contents[k]===(prior.files[k]??""));
      try {
        evaluate(format,contents,unchanged && prior.sample,options);
        $("importDialog").close();
        Results.tab(current.observed?"history":"performance");
        revealResults();
      } catch(e) { setError("importError",e); $("importError").scrollIntoView({block:"nearest"}); }
    };
    if(!$("importDialog").open) show("importDialog");
    $("importDialog").scrollTop=0;
  }
  $("importDialog").onclose=()=>{
    if($("importDialog").open) return;
    revision++;
    $("files").replaceChildren();
    $("apply").onclick=null;
    for(const b of $("importFormat").querySelectorAll("button")) b.onclick=null;
  };
  $("import").onclick=$("mobileImport").onclick=$("actualImport").onclick=()=>openImport(false);
  $("edit").onclick=()=>openImport(true);

  $("export").onclick=()=>show("exportDialog");
  function csvExport(file,columns,records) {
    // Only trusted headers and numeric values go into exported rows.
    const lines=[columns.join(","),...records.map(r=>columns.map(k=>r[k]??"").join(","))];
    download(file,lines.join("\r\n")+"\r\n");
    $("exportDialog").close();
  }
  $("annualCSV").onclick=()=>csvExport("annual-results.csv",
    ["year","age","incurred","reported","open","loss_ldf","count_ldf","ultimate_count","severity",
     "open_development","incurred_development","unreported","ultimate_loss","portfolio_loss","actual"],current.rows);
  $("trialsCSV").onclick=()=>csvExport("paired-trials.csv",
    ["trial","truth","model","plain","model_abs_error","plain_abs_error"],
    current.draws.map((d,i)=>({...d,trial:i+1,model_abs_error:Math.abs(d.truth-d.model),plain_abs_error:Math.abs(d.truth-d.plain)})));
  $("reportJSON").onclick=()=>{
    const {draws,...report}=current;
    download("simulation-results.json",JSON.stringify({...report,demo:data[mode].sample},null,2),"application/json");
    $("exportDialog").close();
  };
  $("print").onclick=()=>{$("exportDialog").close();Results.tab("performance");window.print();};

  const providers = {
    off:{url:"",note:""},
    claude:{url:"https://api.anthropic.com/v1/messages",
      note:"Use a Claude Messages endpoint and its model ID. A Claude app subscription alone does not provide API access."},
    copilot:{url:"",note:"Use your organization’s OpenAI-compatible Chat Completions URL, model ID and bearer token. A Copilot chat webpage is not an API endpoint."},
    m365:{url:"https://graph.microsoft.com/beta/copilot/conversations",
      note:"Microsoft 365 Copilot needs a licensed work or school account and a delegated Graph token with Copilot Chat permissions. This starts a new chat using UTC with web grounding off. Organization context and retention may still apply."}
  };
  if (PINNED_GATEWAY) $("provider").querySelector('[value="m365"]').disabled=true;
  let inFlight=false, generation=0;
  function checkConsent() {
    const valid=$("provider").value!=="off" && $("endpoint").value.startsWith("https://") &&
      ($("provider").value==="m365" || $("modelId").value.trim()) && $("token").value.trim();
    $("send").disabled=!(LOCAL_BRIDGE && valid && $("consent").checked) || inFlight;
  }
  function invalidate() {
    $("consent").checked=false;
    $("recipient").textContent="Send to "+($("endpoint").value.trim()||"your approved HTTPS endpoint")+
      (PINNED_GATEWAY ? ". This launcher is locked to the configured gateway." :
        ". Use public HTTPS on port 443. For a company intranet, start with --gateway.")+
      " The provider also receives authorization and any selected model ID.";
    checkConsent();
  }
  function configure() {
    ++generation;
    const key=$("provider").value, provider=providers[key];
    $("token").value=""; $("modelId").value="";
    $("endpoint").value=PINNED_GATEWAY || provider.url; $("endpoint").readOnly=key==="m365" || !!PINNED_GATEWAY;
    $("modelLabel").hidden=key==="m365";
    $("providerBox").hidden=key==="off";
    $("providerNote").textContent=provider.note;
    $("fileNote").hidden=LOCAL_BRIDGE;
    $("settings").hidden=!LOCAL_BRIDGE;
    $("approval").hidden=key==="off" || !LOCAL_BRIDGE;
    $("sendStatus").textContent="";
    $("answer").hidden=true; $("answer").textContent="";
    $("connectorLabel").textContent=key==="off" || !LOCAL_BRIDGE ? "Connectors" : "Connector selected";
    invalidate();
  }
  function resetSharing() {
    $("provider").value="off"; configure();
    $("preview").textContent=PROMPT+"\n"+JSON.stringify(current.summary);
    $("copy").textContent="Copy prompt";
  }
  $("connect").onclick=()=>show("connectDialog");
  $("provider").onchange=configure;
  $("consent").onchange=checkConsent;
  $("endpoint").oninput=()=>{ $("token").value="";invalidate(); };
  $("modelId").oninput=$("token").oninput=invalidate;
  $("connectDialog").onclose=()=>{$("token").value="";invalidate();};
  window.addEventListener("pagehide",()=>{$("token").value="";});
  $("copy").onclick=async()=>{
    try {
      await navigator.clipboard.writeText($("preview").textContent);
      $("copy").textContent="Copied";
    } catch {
      const range=document.createRange(); range.selectNodeContents($("preview"));
      const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);
      $("copy").textContent="Press Ctrl+C or ⌘C to copy";
    }
  };
  $("send").onclick=async()=>{
    checkConsent();
    if ($("send").disabled) return;
    const batch=++generation;
    const payload=JSON.stringify({
      provider:$("provider").value,endpoint:$("endpoint").value.trim(),model:$("modelId").value.trim(),
      token:$("token").value.trim(),summary:current.summary
    });
    inFlight=true; $("token").value=""; invalidate();
    $("answer").hidden=true;
    $("sendStatus").textContent="Requesting an explanation…";
    try {
      const response=await fetch("/explain",{method:"POST",credentials:"omit",redirect:"error",cache:"no-store",
        headers:{"Content-Type":"application/json","X-LDF-Simulator":"1"},body:payload});
      const result=await response.json();
      if(batch!==generation) return;
      if(!response.ok || !result.text) {
        $("sendStatus").textContent=result.error||"The connector could not explain these results.";
        return;
      }
      $("sendStatus").textContent="Provider explanation · check against the calculation.";
      $("answer").textContent=result.text; $("answer").hidden=false;
    } catch {
      if(batch===generation) $("sendStatus").textContent="The local connector is unavailable. Check the launcher.";
    } finally { inFlight=false; checkConsent(); }
  };
  loadMode("ldf");
})();
