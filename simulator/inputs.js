// Convert local CSVs or spreadsheet pastes to the same account rows for either calculator.
const Inputs = (() => {
  "use strict";

  function check(condition, message) {
    if (!condition) throw new Error(message);
  }

  function csv(text, label = "Table", maxRows = 500, maxColumns = 241) {
    check(typeof text === "string" && text.trim(), label + " is missing or empty.");
    check(text.length <= 5 * 1024 * 1024, label + " is too large. Use at most 5 MB.");
    text = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n") + "\n";
    const separator = text.trimStart().split("\n", 1)[0].includes("\t") ? "\t" : ",";
    const lines = [];
    let row = [], value = "", quoted = false, closed = false;
    for (let i = 0; i < text.length; ++i) {
      const c = text[i];
      if (quoted) {
        if (c !== '"') value += c;
        else if (text[i + 1] === '"') { ++i; value += '"'; }
        else { quoted = false; closed = true; }
      } else if (c === separator || c === "\n") {
        check(row.length < maxColumns, label + " exceeds " + maxColumns + " columns including the year.");
        row.push(value.trim());
        value = "";
        closed = false;
        if (c === "\n") {
          if (row.some(Boolean)) {
            check(lines.length <= maxRows, label + " exceeds " + maxRows + " data rows.");
            check(!lines.length || row.length === lines[0].length,
              label + " row " + (lines.length + 1) + " has the wrong width. Keep trailing blanks and quote commas.");
            lines.push(row);
          }
          row = [];
        }
      } else if (c === '"' && !value && !closed) quoted = true;
      else {
        check(c !== '"' && !closed, label + " has invalid quotation marks.");
        value += c;
      }
    }
    check(!quoted, label + " has an unclosed quote.");
    check(lines.length >= 2, label + " needs a header and at least one data row.");
    lines[0] = lines[0].map(cell => cell.toLowerCase());
    check(lines[0].every(Boolean) && new Set(lines[0]).size === lines[0].length,
      label + " has a blank or duplicate header.");
    return lines;
  }

  const aliases = new Map([
    ["accident_year", "year"], ["reported_incurred", "incurred"], ["reported_count", "reported"],
    ["open_count", "open"], ["actual_ultimate", "actual"]
  ]);
  const numeric = /^[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;
  function number(text, label, integer = false) {
    const n = Number(text.replace(/,/g, ""));
    check(numeric.test(text) && n >= 0 && n <= Number.MAX_SAFE_INTEGER,
      "Enter a nonnegative number for " + label + ".");
    check(!integer || Number.isSafeInteger(n), "Use a whole number for " + label + ".");
    return n;
  }

  function yearLabel(n) {
    check(n >= 1 && n <= 9999, "Use years between 1 and 9999.");
    return n;
  }

  function table(text, label) {
    const [header, ...lines] = csv(text, label);
    const keys = header.map(k => aliases.get(k) ?? k);
    check(new Set(keys).size === keys.length, label + " has duplicate columns.");
    return {label, keys, lines};
  }

  function records({label, keys, lines}, required, optional = []) {
    for (const name of required) check(keys.includes(name), label + " needs the " + name + " column.");
    const allowed = [...required, ...optional];
    check(keys.every(key => allowed.includes(key)), label + " has unexpected columns. Check the template.");
    return lines.map((line, i) => Object.fromEntries(allowed.map(key => {
      const value = line[keys.indexOf(key)];
      if (!value && optional.includes(key)) return [key, null];
      const field = label + " row " + (i + 2) + ", " + key;
      const n = number(value, field, ["year", "age", "reported", "open"].includes(key));
      if (key === "year") yearLabel(n);
      if (key === "age") check(n > 0, field + " must be positive.");
      return [key, n];
    })));
  }

  function account(data, mode) {
    check(data.lines.length <= 10, "Use at most ten account years.");
    const required = ["year", "incurred", "reported"];
    const optional = ["exposure", "actual", "case_reserve"];
    if (mode === "combined") required.push("loss_ldf", "count_ldf");
    (mode === "combined" ? optional : required).push("age");
    (mode === "triangle" ? required : optional).push("open");
    const rows = records(data, required, optional);
    check(new Set(rows.map(r => r.year)).size === rows.length, "Duplicate account year.");
    for (const r of rows) {
      check(r.reported || !r.incurred, r.year + " has incurred losses but no reported claims.");
      check(r.open === null || r.open <= r.reported, r.year + " has more open than reported claims.");
      check((r.exposure === null) === (rows[0].exposure === null), "Supply account exposure for all years or none.");
      check(r.case_reserve === null || (r.case_reserve <= r.incurred && (!r.case_reserve || r.open !== 0)),
        "Check the case reserve for " + r.year + ".");
      delete r.case_reserve; // Accepted for compatibility with the desktop CSV. Already included in incurred.
    }
    return rows;
  }

  function factors({loss_ldf, count_ldf}, label) {
    check(Number.isFinite(loss_ldf) && loss_ldf > 0, label + " needs a positive loss LDF.");
    check(Number.isFinite(count_ldf) && count_ldf >= 1, label + " needs a count LDF of at least 1.");
    return {loss_ldf, count_ldf};
  }

  function syntheticAccount(schedule, {simReports, outside, trend = 0}) {
    check(Number.isSafeInteger(simReports) && simReports > 0 && Number.isFinite(outside) && outside > 0,
      "For a schedule without account data, enter positive outside severity and a positive whole number of simulated reports.");
    check(Number.isFinite(trend) && trend > -1, "Use an annual severity trend above −100%.");
    const ages = [...schedule.keys()].sort((a, b) => a - b).slice(0, 10);
    const rows = ages.map((age, i) => {
      const {loss_ldf, count_ldf} = schedule.get(age);
      const incurred = simReports * count_ldf * outside / (loss_ldf * (1 + trend) ** i);
      check(Number.isFinite(incurred) && incurred > 0 && incurred <= Number.MAX_SAFE_INTEGER,
        "Simulated incurred loss is out of range. Check severity, reports, trend and LDFs.");
      return {
        year: 10 - i, age, incurred, reported: simReports, open: null, exposure: null,
        loss_ldf, count_ldf, actual: null
      };
    });
    const warning = "Synthetic account from the first " + rows.length + " ages in the LDF schedule. " +
      "Year 10 is the newest index. Each age uses the same assumed report count. " +
      "Incurred losses are derived from the LDFs and trended outside severity, so agreement is by construction.";
    return {profile: null, rows, warnings: [warning], synthetic: true};
  }

  function fromLdfs(files, options) {
    const data = table(files.ldf, "LDF table");
    if (data.keys.includes("year")) {
      check(!files.account?.trim(), "Use the combined LDF rows alone, or a schedule and a separate account.");
      const rows = account(data, "combined");
      for (const row of rows) factors(row, row.year);
      return {profile: null, rows, warnings: []};
    }
    const schedule = new Map();
    for (const r of records(data, ["age", "loss_ldf", "count_ldf"])) {
      check(!schedule.has(r.age), "Duplicate LDF age " + r.age + ".");
      schedule.set(r.age, factors(r, "Age " + r.age));
    }
    if (!files.account?.trim()) return syntheticAccount(schedule, options);
    const rows = account(table(files.account, "Account for LDF schedule"), "schedule").map(r => {
      check(schedule.has(r.age), "Missing LDFs for age " + r.age + " months.");
      return {...r, ...schedule.get(r.age)};
    });
    return {profile: null, rows, warnings: []};
  }

  function portfolio(files) {
    const triangles = ["incurred", "reported", "open"].map(key => table(files[key], key + " triangle"));
    const {keys, lines} = triangles[0];
    check(keys[0] === "year" && keys.length >= 2, "Start the triangles with accident_year and development months.");
    const ages = keys.slice(1).map(k => number(k, "development month", true));
    check(ages[0] > 0, "Development months must be positive.");
    for (const t of triangles) {
      check(t.keys.join("\t") === keys.join("\t") && t.lines.length === lines.length,
        "All triangles must have the same age columns and accident years.");
    }
    const exposures = files.exposure?.trim()
      ? records(table(files.exposure, "Portfolio exposure"), ["year", "exposure"]) : null;
    check(!exposures || exposures.length === lines.length, "Portfolio exposure must cover every year.");
    const years = lines.map(([label], i) => {
      const year = yearLabel(number(label, "portfolio year", true));
      check(!exposures || exposures[i].year === year, "Portfolio exposure year mismatch at " + year + ".");
      const size = Math.min(ages.length, lines.length - i);
      const [incurred, reported, open] = triangles.map((t, index) => {
        const line = t.lines[i];
        check(number(line[0], t.label + " year", true) === year, "Triangle year mismatch at " + year + ".");
        check(!line.slice(size + 1).some(Boolean), "Leave future cells blank in the " + t.label + " for " + year + ".");
        return line.slice(1, size + 1).map((cell, j) =>
          number(cell, t.label + " in " + year + " at " + ages[j] + " months", index !== 0));
      });
      return {year, incurred, reported, open, exposure: exposures?.[i].exposure ?? null};
    });
    return {ages, years};
  }

  function parse(mode, files, options = {}) {
    if (mode === "ldf") return fromLdfs(files, options);
    check(mode === "triangle", "Choose triangles or LDFs.");
    const {ages, years} = portfolio(files);
    const profile = LDF.calibrate(ages, years, {
      tail_incurred: options.tailLoss, tail_count: options.tailCount
    });
    const warnings = [];
    let rows;
    if (files.account?.trim()) {
      rows = account(table(files.account, "Account"), "triangle");
      if ((rows[0].exposure === null) !== (years[0].exposure === null)) {
        warnings.push("Exposure is present on only one side. Using pooled counts without exposure.");
        for (const row of rows) row.exposure = null;
      }
    } else {
      warnings.push("No account supplied. Using the latest portfolio diagonal for the last " +
        Math.min(years.length, 10) + " years. This in-sample comparison reuses the calibration data.");
      rows = years.slice(-10).map(y => ({
        year: y.year, age: ages[y.incurred.length - 1], incurred: y.incurred.at(-1),
        reported: y.reported.at(-1), open: y.open.at(-1), exposure: y.exposure, actual: null
      }));
    }
    for (const row of rows) {
      check(profile.by_year[row.year], "Account year " + row.year + " is absent from the triangles.");
      const f = profile.at_age(row.age);
      Object.assign(row, factors({loss_ldf: f.loss_factor, count_ldf: f.count_factor}, row.year));
    }
    return {profile, rows, warnings};
  }

  return {csv, parse};
})();
