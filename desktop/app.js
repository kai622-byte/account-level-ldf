(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const text = (id, value) => { $(id).textContent = value; };
  function check(test, message) { if (!test) throw Error(message); }
  const fmt = (x, digits = 0) => x == null ? "—" :
    x.toLocaleString("en-US", {minimumFractionDigits: digits, maximumFractionDigits: digits});
  const money = (x, signed = false) => (x < 0 ? "−" : signed && x > 0 ? "+" : "") + "$" + fmt(Math.abs(x));
  const signed = x => (x > 0 ? "+" : "") + fmt(x, 1) + "%";
  // Group the integer part without rounding the decimal digits between edits.
  function grouped(value) {
    if (value == null) return "";
    if (/e/i.test(String(value))) return String(value);
    const [whole, fraction] = String(value).split(".");
    return whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (fraction ? "." + fraction : "");
  }
  function number(raw, label, optional = false) {
    const value = String(raw ?? "").trim();
    if (!value && optional) return null;
    const n = Number(value.replace(/,/g, ""));
    check(/^[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value)
      && Number.isFinite(n) && Math.abs(n) <= Number.MAX_SAFE_INTEGER, "Check " + label + ". Enter a valid number.");
    return n;
  }

  // Parse UTF-8 CSV, including escaped quotes, grouped numeric cells and CRLF.
  function csv(source) {
    const lines = [];
    let row = [], value = "", quoted = false, closed = false;
    source = source.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n") + "\n";
    for (let i = 0; i < source.length; i++) {
      const c = source[i];
      if (quoted) {
        if (c !== '"') value += c;
        else if (source[i + 1] === '"') { ++i; value += '"'; }
        else { quoted = false; closed = true; }
      } else if (c === "," || c === "\n") {
        row.push(value.trim());
        value = ""; closed = false;
        if (c === "\n") {
          if (row.some(Boolean)) lines.push(row);
          row = [];
        }
      } else if (c === '"' && !value && !closed) quoted = true;
      else {
        check(c !== '"' && !closed, "Check quotation marks in the CSV.");
        value += c;
      }
    }
    check(!quoted && lines.length >= 2, "The CSV needs a header and at least one complete row.");
    check(lines.every(line => line.length === lines[0].length), "CSV rows must match the header width. Quote values containing commas.");
    lines[0] = lines[0].map(x => x.toLowerCase());
    check(new Set(lines[0]).size === lines[0].length, "Duplicate column name in CSV.");
    return lines;
  }
  const fields = ["year", "age", "incurred", "reported", "open", "exposure", "case_reserve"];
  const columns = ["accident_year", "age", "reported_incurred", "reported_count", "open_count", "exposure", "case_reserve"];
  const books = {book_incurred:"Incurred", book_reported_counts:"Reported counts",
                 book_open_counts:"Open counts", book_exposure:"Exposure (optional)"};
  function readAccount(source) {
    const [header, ...rows] = csv(source);
    for (const name of columns.slice(0,5)) check(header.includes(name), "Missing account column " + name);
    for (const name of header) check(columns.includes(name), "Unknown account column “" + name + "”. Check the template.");
    check(rows.length <= 10, "Import at most ten account years.");
    return rows.map((line, i) => Object.fromEntries(fields.map((key, j) =>
      [key, number(line[header.indexOf(columns[j])], columns[j] + " on row " + (i + 2), j >= 5)])));
  }
  function readBook(files, name) {
    const [inc, reported, open, exposure] = Object.keys(books).map(k => files[k] ? csv(files[k]) : null);
    check(inc && reported && open, "Choose all three portfolio triangles.");
    check(inc[0][0] === "accident_year" && [reported,open].every(t =>
      t.length === inc.length && t[0].join(",") === inc[0].join(",")), "Triangle ages and year labels must match the templates.");
    if (exposure) check(exposure.length === inc.length && exposure[0].join(",") === "accident_year,exposure",
      "Use the exposure template with the same years as the triangles.");
    const ages = inc[0].slice(1).map(x => number(x, "portfolio age"));
    const years = inc.slice(1).map(([label], i) => {
      const year = number(label, "portfolio year");
      check([reported,open,exposure].every(t => !t || t[i+1][0] === label), "Portfolio year mismatch at " + label);
      function triangle(t) {
        const cells = t[i+1].slice(1);
        while (cells.length && !cells.at(-1)) cells.pop();
        return cells.map(x => number(x, "portfolio cells in " + label));
      }
      return {year,incurred:triangle(inc),reported:triangle(reported),open:triangle(open),
              exposure:exposure ? number(exposure[i+1][1], "portfolio exposure") : null};
    });
    return {name, ages, years};
  }
  function fit(book) {
    check(typeof book?.name === "string" && book.name.length <= 260 && book.ages?.[0] > 0, "Invalid portfolio name or first age.");
    return LDF.calibrate(book.ages, book.years, {
      tail_incurred:book.tail_incurred, tail_count:book.tail_count
    });
  }
  const example = readBook(SAMPLE, "Simulated");
  let book, profile, result, records, rule, simulated, dirty = false;
  function error(id, message = "") {
    $(id).hidden = !message;
    text(id, message);
  }
  function download(name, content) {
    if (window.webkit?.messageHandlers?.saveFile) window.webkit.messageHandlers.saveFile.postMessage({name,content});
    else if (window.chrome?.webview?.postMessage) window.chrome.webview.postMessage(name + "\n" + content);
    else {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([content], {type:name.endsWith(".csv") ? "text/csv;charset=utf-8" : "application/json"}));
      a.download = name;
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    }
  }
  async function fileText(file, limit = 5) {
    check(file && file.size > 0 && file.size <= limit * 1024 * 1024, "Choose a nonempty file up to " + limit + " MB.");
    return file.text();
  }
  function getRows() {
    return [...$("inputs").rows].map((tr, i) => Object.fromEntries(fields.map((key, j) => {
      const raw = tr.cells[j].firstChild.value, label = columns[j] + " in row " + (i+1);
      if (key === "exposure" && !$("exposure").checked) {
        // Retain valid values for toggling back, never block on a hidden input.
        try {
          const value = number(raw,label,true);
          return [key,value >= 0 ? value : null];
        }
        catch { return [key,null]; }
      }
      return [key, number(raw,label,j >= 5)];
    })));
  }
  function setRows(rows) {
    $("inputs").replaceChildren();
    rows.forEach((row, i) => {
      const tr = $("inputs").insertRow();
      fields.forEach((key, j) => {
        const cell = tr.insertCell(), input = document.createElement("input");
        if (key === "exposure") cell.className = "exp";
        input.value = j ? grouped(row[key]) : row[key] ?? "";
        input.autocomplete = "off";
        input.inputMode = "decimal";
        input.setAttribute("aria-label", columns[j].replaceAll("_"," ") + ", row " + (i+1));
        if (j) input.className = "num";
        cell.append(input);
      });
      tr.insertCell(); tr.insertCell();
      const remove = document.createElement("button");
      remove.textContent = "×";
      remove.setAttribute("aria-label", "Delete row " + (i+1));
      remove.disabled = rows.length === 1;
      remove.onclick = () => {
        tr.remove();
        [...$("inputs").querySelectorAll("button")].forEach(btn => btn.disabled = $("inputs").rows.length <= 1);
        changed();
      };
      tr.insertCell().append(remove);
    });
  }
  function tableRow(id, values) {
    const tr = $(id).insertRow();
    for (const value of values) tr.insertCell().textContent = value;
    return tr;
  }
  function selectedRule() {
    return {[$("basis").value]:number($("amount").value,"reserve change"),
            through_age:number($("cutoff").value,"age limit",true)};
  }
  function calculate(p, rows, exposure, settings) {
    for (const r of rows) {
      check([r.year,r.age,r.incurred,r.reported,r.open].every(Number.isFinite), "Missing or invalid account value.");
      check([r.reported,r.open].every(Number.isInteger), "Use whole claim counts for " + r.year + ".");
      check(r.exposure == null || Number.isFinite(r.exposure) && r.exposure >= 0, "Check exposure for " + r.year + ".");
      check(!exposure || r.exposure != null, "Enter exposure for " + r.year + " or uncheck Use exposure.");
    }
    return LDF.estimate(p, rows.map(r => ({...r,exposure:exposure ? r.exposure : null})), {reserve_adjustment:settings});
  }
  function update() {
    const use = $("exposure").checked;
    $("years").classList.toggle("noExposure", !use);
    $("add").disabled = $("inputs").rows.length >= Math.min(10,book.years.length);
    for (const id of ["totals","breakdown","warnings"]) $(id).replaceChildren();
    for (const id of ["export","saveCase"]) $(id).disabled = true;
    error("error");
    result = null;
    try {
      rule = selectedRule();
      records = getRows();
      result = calculate(profile, records, use, rule);
    } catch (e) {
      for (const tr of $("inputs").rows) tr.cells[7].textContent = tr.cells[8].textContent = "—";
      for (const id of ["adjusted","base","impact","benchmark"]) text(id,"—");
      for (const id of ["ldf","baseFactor","impactPct","difference","eligibility","summary"]) text(id,"");
      text("ruleStatus","Check inputs");
      $("details").hidden = $("notes").hidden = true;
      error("error", e.message);
      return;
    }
    const t = result.totals;
    text("adjusted",money(t.ultimate_loss));
    text("base",money(t.base_ultimate_loss));
    text("impact",money(t.reserve_impact,true));
    text("benchmark",money(t.portfolio_loss));
    text("ldf","Account LDF  " + fmt(t.loss_factor,4));
    text("baseFactor","Base LDF  " + fmt(t.incurred > 0 ? t.base_ultimate_loss / t.incurred : null,4));
    text("impactPct", t.base_ultimate_loss ? signed(100*t.reserve_impact/t.base_ultimate_loss) + " of base" : "Change from base");
    text("difference","Account-level " + money(t.ultimate_loss-t.portfolio_loss,true) + " vs portfolio");
    const eligible = records.filter(r => r.open > 0 && (rule.through_age == null || r.age <= rule.through_age));
    const sum = (rows,k) => rows.reduce((n,r) => n + (r[k] || 0),0);
    const adjustment = rule.percent || rule.per_open || 0;
    text("ruleStatus",adjustment ? (adjustment > 0 ? "Strengthening" : "Releasing") : "Neutral");
    const balances = eligible.every(r => r.case_reserve != null) ? money(sum(eligible,"case_reserve")) + " booked" : "booked reserves incomplete";
    text("eligibility",fmt(sum(eligible,"open")) + " eligible open claims · " + balances +
       (rule.through_age ? " through month " + rule.through_age + " (inclusive). Clear the age limit for all ages." : " across all ages."));
    result.rows.forEach((r,i) => {
      const tr = $("inputs").rows[i];
      tr.cells[7].textContent = fmt(r.loss_factor,4);
      tr.cells[8].textContent = fmt(r.ultimate_loss);
      tableRow("breakdown",[r.year,fmt(r.open_development),fmt(r.incurred_development),fmt(r.closed_development),fmt(r.unreported),
        fmt(r.base_ultimate_loss),fmt(r.reserve_impact),fmt(r.ultimate_loss),fmt(r.ultimate_count,2),fmt(r.portfolio_loss)]);
    });
    const booked = records.every(r => !r.open || r.case_reserve != null) ? fmt(sum(records,"case_reserve")) : "—";
    tableRow("totals",["Total","",fmt(t.incurred),fmt(t.reported),fmt(sum(records,"open")),fmt(sum(records,"exposure")),
      booked,fmt(t.loss_factor,4),fmt(t.ultimate_loss),""]).cells[5].className = "exp";
    const interpolated = records.filter(r => r.age < profile.ages.at(-1) && !profile.ages.includes(r.age)).length;
    text("summary",fmt(t.ultimate_count,2)+" ultimate claims · "+result.mode+" · Portfolio years "+book.years[0].year+"–"+book.years.at(-1).year +
      " · Incurred tail " + (book.tail_incurred ?? 1) + " · Count tail " + (book.tail_count ?? 1) +
      (interpolated ? " · Interpolated ages in " + interpolated + (interpolated === 1 ? " row" : " rows") : ""));
    $("details").hidden = false;
    $("notes").hidden = !result.warnings.length;
    text("noteTitle","Calculation notes (" + result.warnings.length + ")");
    for (const message of result.warnings) {
      const item = document.createElement("li");
      item.textContent = message; $("warnings").append(item);
    }
    for (const id of ["export","saveCase"]) $(id).disabled = false;
  }
  function changed() { dirty = true; update(); }
  function syncSlider(amount) {
    const pct = $("basis").value === "percent", step = pct ? 1 : 250;
    const limit = Math.max(100,Math.ceil(Math.abs(amount) / step)) * step;
    Object.assign($("range"), {min:pct ? -100 : -limit,max:limit,step,value:amount});
  }
  function setBasis(basis, amount) {
    $("basis").value = basis;
    text("unit",basis === "percent" ? "Change (%)" : "Change ($)");
    syncSlider(amount);
    $("amount").value = grouped(amount);
  }
  function setBook(value) {
    profile = fit(value);
    book = value;
    const comparable = b => JSON.stringify([b.ages, b.years.map(y => [y.year,y.incurred,y.reported,y.open])]);
    simulated = comparable(book) === comparable(example);
    text("portfolio","Portfolio · " + (simulated ? "Simulated" : book.name) + "  ▾");
    text("benchmarkTitle",simulated ? "Simulated portfolio LDF" : "Portfolio LDF estimate");
    $("exposure").disabled = book.years[0].exposure == null;
    if ($("exposure").disabled) $("exposure").checked = false;
    text("expLabel",$("exposure").disabled ? "No portfolio exposure" : "Use exposure");
  }
  function loadAccount(name, rows, exposure, settings = {percent:0,through_age:24}) {
    $("accountName").value = name.slice(0,70);
    $("exposure").checked = exposure && !$("exposure").disabled;
    $("cutoff").value = settings.through_age ?? "";
    setBasis(settings.per_open != null ? "per_open" : "percent",settings.per_open ?? settings.percent ?? 0);
    setRows(rows);
    error("fileError");
    update();
  }
  function loadExample() {
    setBook(example);
    loadAccount("Example account", readAccount(SAMPLE.account_history),true);
    dirty = false;
  }
  function replace(action) {
    if (!dirty) return action();
    $("replace").onclick = () => { $("confirm").close(); action(); };
    $("confirm").showModal();
  }
  function nextYear(rows) {
    const unused = book.years.map(y => y.year).reverse().find(y => !rows.some(r => r.year === y));
    const first = rows[0];
    const age = first ? Math.max(profile.ages[0],first.age + 12*(first.year-unused)) : profile.ages[0];
    return {year:unused,age,reported:0,open:0,incurred:0,exposure:null,case_reserve:null};
  }
  $("new").onclick = () => replace(() => {
    loadAccount("",[nextYear([])],false);
    dirty = true;
    $("accountName").focus();
  });
  $("example").onclick = () => replace(loadExample);
  $("add").onclick = () => {
    try {
      const rows = getRows();
      setRows([nextYear(rows),...rows]); changed();
      $("inputs").rows[0].cells[2].firstChild.select();
    } catch (e) { error("error",e.message); }
  };
  $("accountName").oninput = () => { dirty = true; };
  $("range").oninput = () => { $("amount").value = grouped($("range").value); changed(); };
  $("amount").oninput = () => {
    changed();
    if (result) syncSlider(rule.percent || rule.per_open || 0);
  };
  $("cutoff").oninput = $("inputs").oninput = $("exposure").onchange = changed;
  $("basis").onchange = () => { setBasis($("basis").value,0); changed(); };
  $("reset").onclick = () => { setBasis("percent",0); $("cutoff").value = 24; changed(); };
  document.addEventListener("focusin",e => {
    if (!e.target.matches("input.num")) return;
    try {
      number(e.target.value,"value",true);
      e.target.value = e.target.value.replace(/,/g,"");
    } catch { /* Keep invalid grouping visible. */ }
  });
  document.addEventListener("focusout",e => {
    if (!e.target.matches("input.num")) return;
    try { e.target.value = grouped(number(e.target.value,"value",true)); } catch { /* Keep invalid text for correction. */ }
  });
  for (const [key,label] of Object.entries(books)) {
    const line = document.createElement("div"), field = document.createElement("input");
    const title = document.createElement("label"), template = document.createElement("button");
    line.className = "line";
    Object.assign(field,{type:"file",id:key,accept:".csv"});
    title.htmlFor = key; title.textContent = label;
    template.textContent = "Template"; template.className = "link"; template.dataset.template = key;
    line.append(title,field,template);
    $("bookFiles").append(line);
  }
  for (const btn of document.querySelectorAll("[data-template]")) {
    const key = btn.dataset.template;
    btn.onclick = () => download(key+".csv",SAMPLE[key]);
  }
  for (const btn of document.querySelectorAll("[data-close]")) btn.onclick = () => btn.closest("dialog").close();
  $("help").onclick = () => $("guide").showModal();
  $("portfolio").onclick = () => {
    text("currentBook","Current portfolio · "+book.name+" · "+book.years.length+" years · "+book.ages[0]+"–"+book.ages.at(-1)+" months");
    $("tailIncurred").value = grouped(book.tail_incurred ?? 1);
    $("tailCount").value = grouped(book.tail_count ?? 1);
    error("bookError");
    for (const key of Object.keys(books)) $(key).value = "";
    $("bookDialog").showModal();
  };
  $("applyBook").onclick = async () => {
    try {
      const files = {}, name = $("book_incurred").files[0]?.name;
      for (const key of Object.keys(books)) {
        if ($(key).files[0]) files[key] = await fileText($(key).files[0]);
      }
      const tail_incurred = number($("tailIncurred").value,"incurred tail");
      const tail_count = number($("tailCount").value,"count tail");
      check(tail_incurred > 0 && tail_count >= 1, "Use a positive incurred tail and a count tail of at least 1.");
      const importing = Object.keys(files).length > 0;
      check(importing || tail_incurred !== (book.tail_incurred ?? 1) || tail_count !== (book.tail_count ?? 1),
        "Choose three portfolio triangles or change a tail factor.");
      setBook({...(importing ? readBook(files,name) : book), tail_incurred, tail_count});
      $("bookDialog").close();
      error("fileError"); changed();
    } catch (e) { error("bookError",e.message); }
  };
  function snapshot() {
    return {format:"account-level-ldf-1",name:$("accountName").value,book,rows:records,exposure:$("exposure").checked,rule};
  }
  function loadCase(source) {
    const data = JSON.parse(source);
    check(["account-level-ldf-1","ldf-lite-1"].includes(data?.format) && typeof data.name === "string" && data.name.length <= 70 &&
      typeof data.exposure === "boolean" && Array.isArray(data.rows) && data.rule &&
      (("percent" in data.rule) !== ("per_open" in data.rule)), "Select a case saved by this calculator.");
    const candidate = fit(data.book);
    calculate(candidate,data.rows,data.exposure,data.rule);
    return () => {
      setBook(data.book);
      loadAccount(data.name,data.rows,data.exposure,data.rule);
      dirty = false;
    };
  }
  function onFile(button, id, parse) {
    $(button).onclick = () => $(id).click();
    $(id).onchange = async () => {
      const file = $(id).files[0];
      $(id).value = "";
      if (!file) return;
      try { replace(parse(await fileText(file,id === "caseFile" ? 32 : 5),file.name)); }
      catch (e) { error("fileError",e.message); }
    };
  }
  onFile("openCase","caseFile",loadCase);
  onFile("import","accountFile",(source,name) => {
    const rows = readAccount(source), exposure = !$("exposure").disabled && rows.some(r => r.exposure != null);
    calculate(profile,rows,exposure,{});
    return () => { loadAccount(name.replace(/\.csv$/i,""),rows,exposure); dirty = true; };
  });
  function outputName(suffix) {
    const stem = $("accountName").value.trim().replace(/[^a-zA-Z0-9_-]+/g,"-").slice(0,60) || "account";
    return "LDF-"+stem+suffix;
  }
  $("saveCase").onclick = () => {
    if (result) download(outputName(".json"),JSON.stringify(snapshot()));
  };
  function exportCSV() {
    const components = ["open_development","incurred_development","closed_development","unreported"];
    const fieldsOut = [...components,"base_ultimate_loss",
      "reserve_adjustment","reserve_impact","ultimate_loss","loss_factor","ultimate_count","count_factor",
      "portfolio_loss","portfolio_loss_factor","portfolio_count_factor","floored"];
    const settings = [rule.percent ?? 0,rule.per_open ?? 0,rule.through_age,result.mode,simulated,
      book.tail_incurred ?? 1,book.tail_count ?? 1,profile.sparse_method];
    const lines = [[...columns,...fieldsOut,"change_pct","change_per_open","through_month","mode","simulated_portfolio",
      "tail_incurred","tail_count","sparse_method"]];
    for (const [i,row] of result.rows.entries()) {
      const raw = {...records[i], exposure:$("exposure").checked ? records[i].exposure : null};
      lines.push([...fields.map(k => raw[k]),...fieldsOut.map(k => row[k]),...settings]);
    }
    const total = result.totals;
    const sum = (rows,key) => rows.reduce((n,r) => n + (r[key] ?? 0),0);
    const extra = Object.fromEntries(components.map(k => [k,sum(result.rows,k)]));
    const totals = {...extra,...total};
    lines.push(["Total","",total.incurred,total.reported,sum(records,"open"),
      $("exposure").checked ? sum(records,"exposure") : null,
      records.every(r => !r.open || r.case_reserve != null) ? sum(records,"case_reserve") : null,
      ...fieldsOut.map(k => totals[k]),...settings]);
    return lines.map(row => row.join(",")).join("\r\n") + "\r\n";
  }
  $("export").onclick = () => { if (result) download(outputName("-results.csv"),exportCSV()); };

  loadExample();
  window.ldfSelfTest = () => {
    const stored = JSON.stringify(snapshot()), prior = dirty;
    function near(value, expected) { check(Math.abs(value - expected) < 0.00001,"Unexpected total " + value); }
    try {
      loadExample();
      near(result.totals.ultimate_loss,2475815.637341);
      near(result.totals.portfolio_loss,2671977.258512198);
      $("amount").value = "20"; $("amount").oninput();
      near(result.totals.reserve_impact,19548.162);
      near(result.totals.ultimate_loss,2495363.799341);
      check($("adjusted").textContent === "$2,495,364","Incorrect adjusted amount on screen");
      const saved = JSON.stringify(snapshot());
      $("reset").click();
      near(result.totals.reserve_impact,0);
      loadCase(saved)();
      near(result.totals.reserve_impact,19548.162);
      const rows = csv(exportCSV());
      check(rows.length === 7 && rows.at(-1)[0] === "Total","CSV export failure");
      near(Number(rows.at(-1)[rows[0].indexOf("ultimate_loss")]),2495363.799341);
      check(rows.at(-1)[rows[0].indexOf("simulated_portfolio")] === "true","Missing simulated portfolio flag");
      check(readAccount(SAMPLE.account_history.replace("135227.5",'"135,227.50"'))[0].incurred === 135227.5,
        "Quoted CSV import failure");
      let rejected = false;
      try { readAccount(SAMPLE.account_history.replace("exposure","exposures")); } catch { rejected = true; }
      check(rejected,"Unexpected account columns accepted");
      for (const tr of $("inputs").rows) tr.cells[1].firstChild.value = Number(tr.cells[1].firstChild.value)+5;
      changed();
      near(result.totals.base_ultimate_loss,2450421.993604668);
      near(result.totals.ultimate_loss,2464295.971604668);
      setBasis("per_open",-500);
      changed();
      near(result.totals.reserve_impact,-1500);
      $("cutoff").value = "";
      changed();
      near(result.totals.reserve_impact,-5000);
      $("inputs").rows[0].cells[5].firstChild.value = "-5";
      $("exposure").checked = false;
      changed();
      check(result.mode === "without exposure","Hidden exposure affected results");
      setBook(readBook({...SAMPLE,book_exposure:null},"Test"));
      check($("exposure").disabled, "Exposure enabled with no portfolio exposure");
      loadCase(saved)();
      check(!$("exposure").disabled && $("exposure").checked, "Exposure not restored");
      $("inputs").rows[0].cells[4].firstChild.value = "999";
      changed();
      check(!result && $("export").disabled && !$("error").hidden,"Invalid inputs still produce results");
      return "OK";
    } finally { loadCase(stored)(); dirty = prior; }
  };
  document.documentElement.dataset.ready = "1";
})();
