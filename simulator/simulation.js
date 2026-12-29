// Synthetic accounts conditional on the supplied reported counts, ages and status mix.
// LDF.estimate and calc are the original calculator engines, bundled at build time.
const Simulation = (() => {
  "use strict";
  const defaults = {
    trials: 2000, seed: 314159, sizeCV: 2, accountCV: 0.25, signal: 0.75, noise: 0, statusEffect: 0,
    outside: null, credibility: 100, trend: 0, simReports: 10, tailLoss: 1, tailCount: 1
  };
  const total = (rows, fn) => rows.reduce((s, r) => s + fn(r), 0);
  function requireValue(ok, message) {
    if (!ok) throw new Error(message);
  }
  function validate(o) {
    const range = (key, lo, hi, label, integer = false) => {
      const v = o[key];
      requireValue(Number.isFinite(v) && v >= lo && v <= hi && (!integer || Number.isInteger(v)),
        label + " must be " + (integer ? "a whole number " : "") + "between " + lo + " and " + hi + ".");
    };
    range("trials", 100, 20000, "Trial count", true);
    range("seed", 1, 2147483646, "Seed", true);
    range("sizeCV", 0, 10, "Claim size CV");
    range("accountCV", 0, 3, "Account severity CV");
    range("signal", 0, 1, "Incurred signal");
    range("noise", 0, 2, "Booking noise");
    range("statusEffect", 0, 1, "Open mix effect");
    range("trend", -0.99, 3, "Trend as a decimal");
    range("simReports", 1, 1000000, "Assumed claims per age", true);
    for (const [key, label] of [["outside", "Outside severity"], ["credibility", "Credibility"]]) {
      if (key === "outside" && o[key] === null) continue;
      requireValue(Number.isFinite(o[key]) && o[key] > 0, label + " must be positive.");
    }
  }

  function openShare(profile, age) {
    const {ages, by_year, by_age} = profile;
    function share(i) {
      const count = total(Object.values(by_year), y => y.reported[i] ?? 0);
      return count ? by_age[ages[i]].support / count : 0;
    }
    const k = ages.findIndex(a => a >= age);
    if (k < 0) return share(ages.length - 1);
    if (!k || ages[k] === age) return share(k);
    const weight = (age - ages[k-1]) / (ages[k] - ages[k-1]);
    return (1 - weight) * share(k-1) + weight * share(k);
  }

  function randomStream(seed) {
    // Park–Miller uniform draws on the open unit interval. No persisted state.
    const uniform = () => (seed = seed * 48271 % 2147483647) / 2147483647;
    const normal = () => Math.sqrt(-2 * Math.log(uniform())) * Math.cos(2 * Math.PI * uniform());
    function poisson(mean) {
      if (mean === 0) return 0;
      if (mean >= 50) return Math.max(0, Math.round(mean + Math.sqrt(mean) * normal()));
      const limit = Math.exp(-mean);
      let product = 1, n = -1;
      do { product *= uniform(); n++; } while (product > limit);
      return n;
    }
    function multiplier(cv) {
      const logVariance = Math.log1p(cv * cv);
      return Math.exp(normal() * Math.sqrt(logVariance) - logVariance / 2);
    }
    return {poisson, multiplier};
  }

  function score(profile, rows, o) {
    if (profile) {
      const result = LDF.estimate(profile, rows);
      return {
        model: result.totals.ultimate_loss, plain: result.totals.portfolio_loss,
        years: result.rows, warnings: result.warnings
      };
    }
    const result = calc(rows.map(r => ({
      year: r.year, I: r.incurred, n: r.reported, f: r.loss_ldf, g: r.count_ldf
    })), o.outside, o.trend, o.credibility);
    if (result.errors.length) throw new Error(result.errors.join(" "));
    return {
      model: result.ultimate, plain: result.ldf, warnings: result.notes,
      severity: result.S, weight: result.Z,
      years: result.years.map(y => ({
        ultimate_loss: y.ultimate, portfolio_loss: y.ldf, severity: y.severity,
        ultimate_count: y.claims
      }))
    };
  }

  function run(mode, files, options = {}) {
    const o = {...defaults, ...options};
    validate(o);
    const {profile, rows, warnings, synthetic = false} = Inputs.parse(mode, files, o);
    const last = Math.max(...rows.map(r => r.year));
    requireValue(last - Math.min(...rows.map(r => r.year)) <= 100,
      "Use account years within a 100-year span.");
    const point = score(profile, rows, o);
    const detail = rows.map((r, i) => {
      const y = point.years[i];
      // An outside assumption, when available, sets trial severity independently of the blend.
      const center = profile ? profile.by_year[r.year].severity :
        (o.outside ?? point.severity) * (1 + o.trend) ** (r.year - last);
      requireValue(Number.isFinite(center) && center >= 0 && Number.isFinite(y.ultimate_loss) &&
        Number.isFinite(y.portfolio_loss) && Number.isFinite(r.reported * r.count_ldf),
        "Check severity, trends and factors for year " + r.year + ".");
      // Optional status scenario: shift booked value with the account's open mix.
      // The per-open shortfall is capped at 100% of ultimate cost.
      const share = profile ? openShare(profile, r.age) : 0;
      const ratio = r.count_ldf / r.loss_ldf;
      const shift = share && r.reported ? o.statusEffect *
        (share - r.open / r.reported) * Math.min(1, (1 - ratio) / share) : 0;
      return {...r, ...y, center, bookedRatio: Math.max(0, ratio + shift)};
    });
    requireValue(detail.some(r => r.reported && r.center > 0),
      "Simulating losses needs a positive claim count and severity. Check the account and severity inputs.");
    const known = detail.filter(r => r.actual !== null);
    const observed = known.length ? {
      years: known.length, actual: total(known, r => r.actual),
      model: total(known, r => r.ultimate_loss), plain: total(known, r => r.portfolio_loss),
      modelMae: total(known, r => Math.abs(r.ultimate_loss - r.actual)) / known.length,
      plainMae: total(known, r => Math.abs(r.portfolio_loss - r.actual)) / known.length
    } : null;

    const {poisson, multiplier} = randomStream(o.seed);
    const draws = [];
    let wins = 0, ties = 0, modelAbs = 0, plainAbs = 0, sumTruth = 0;
    const simulated = rows.map(r => ({...r, actual: null}));
    for (let k = 0; k < o.trials; k++) {
      const shift = multiplier(o.accountCV);
      let truth = 0;
      detail.forEach((r, i) => {
        const n = r.reported, f = r.loss_ldf, g = r.count_ldf;
        const late = poisson(n * (g - 1));
        // Match the first two moments of each group of independent claim amounts.
        const loss = count => count ? count * r.center * shift * multiplier(o.sizeCV / Math.sqrt(count)) : 0;
        const reportedLoss = loss(n);
        truth += reportedLoss + loss(late);
        const noise = multiplier(o.noise * Math.min(1, Math.abs(1 - 1/f)));
        // A fully developed year is known. Else vary how closely booked incurred
        // tracks eventual reported costs instead of the expected group cost.
        simulated[i].incurred = f === 1 && g === 1 ? reportedLoss :
          r.bookedRatio * noise * (o.signal * reportedLoss + (1 - o.signal) * n * r.center);
      });
      const {model, plain} = score(profile, simulated, o);
      const a = Math.abs(truth - model), b = Math.abs(truth - plain);
      if (Math.abs(a - b) <= 1e-10 * Math.max(1, truth, model, plain)) ties++;
      else if (a < b) wins++;
      modelAbs += a;
      plainAbs += b;
      sumTruth += truth;
      draws.push({truth, model, plain});
    }
    requireValue(sumTruth > 0 && [sumTruth, modelAbs, plainAbs, point.model, point.plain].every(Number.isFinite),
      "The simulation exceeded its numeric range. Check claim counts, amounts and factors.");
    const pct = (a,b) => Math.round(a / b * 10000) / 100;
    const summary = {
      method: mode, trials: o.trials,
      adjustmentPct: point.plain ? pct(point.model - point.plain, point.plain) : null,
      simulatedWinsPct: pct(wins, o.trials), modelErrorPct: pct(modelAbs, sumTruth),
      ldfErrorPct: pct(plainAbs, sumTruth), observedYears: known.length
    };
    requireValue(Object.values(summary).every(v => typeof v !== "number" || Number.isFinite(v)),
      "The comparison is too large. Check your units.");
    return {
      model: point.model, plain: point.plain, weight: point.weight, severity: point.severity,
      incurred: total(rows, r => r.incurred), rows: detail, draws, wins, ties, summary,
      observed, synthetic, options: o, warnings: [...warnings, ...point.warnings]
    };
  }
  return {run, defaults};
})();
