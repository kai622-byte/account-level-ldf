// Offline counterpart of src/ldf/account_level_ldf.py. Keep the two in sync with test_desktop_engine.py.
const LDF = (() => {
  "use strict";

  function check(condition, message) {
    if (!condition) throw new Error(message);
  }

  function finite(...values) {
    check(values.every(Number.isFinite), "Expected finite numbers. Check missing values and units.");
  }

  function counts(year, reported, open) {
    check(0 <= open && open <= reported, year + " requires 0 <= open count <= reported count");
  }

  // Python's :g formatting in diagnostic messages uses six significant digits.
  function diagnostic(value) {
    const rounded = Number(value.toPrecision(6));
    if (rounded === 0 || (rounded >= 1e-4 && rounded < 1e6)) return String(rounded);
    return rounded.toExponential().replace(/e([+-])(\d)$/, "e$10$2");
  }

  const whole = {maximumFractionDigits: 0, roundingMode: "halfEven"};
  const fourPlaces = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: 4, maximumFractionDigits: 4, useGrouping: false, roundingMode: "halfEven"
  });

  // Match Python's compensated sum for volume-weighted links and account totals.
  function sum(values) {
    let total = 0, error = 0;
    for (const value of values) {
      const next = total + value;
      error += Math.abs(total) >= Math.abs(value) ? total - next + value : value - next + total;
      total = next;
    }
    return total + error;
  }

  function cumulative(ages, years, field, tail, label) {
    const factors = Array(ages.length).fill(tail);
    let product = 1;
    for (let k = ages.length - 2; k >= 0; --k) {
      const paired = years.slice(0, years.length - k - 1);
      const base = sum(paired.map(y => y[field][k]));
      check(base > 0, "Undefined " + label + " link at age " + ages[k] + " (nonpositive base)");
      product *= sum(paired.map(y => y[field][k + 1])) / base;
      factors[k] = product * tail;
    }
    finite(...factors);
    return factors;
  }

  const tailCaution = "At 120 months (10 years) or later, few portfolio open claims make development " +
    "uncertain. Use affected account LDFs with caution. Review the tail and open files.";

  function lookup({ages, by_age}, age) {
    check(Number.isInteger(age) && age >= ages[0],
      "Use a whole month at or above the first age " + ages[0]);
    let k = 0;
    while (k + 1 < ages.length && age > ages[k]) ++k;
    const upper = ages[k], right = by_age[upper];
    if (age >= upper) return {k, factors: right};

    // Split the observed link geometrically. Open development and counts vary linearly.
    const lower = ages[k - 1], left = by_age[lower];
    const weight = (age - lower) / (upper - lower);
    const linear = (a, b) => a + weight * (b - a);
    const factor = (a, b) => {
      check(a > 0 && b > 0, "Age " + age + " requires positive bracketing factors");
      return b * Math.pow(a / b, 1 - weight);
    };
    const count_factor = factor(left.count_factor, right.count_factor);
    return {
      k, linear,
      factors: {
        loss_factor: factor(left.loss_factor, right.loss_factor),
        count_factor, reported_share: 1 / count_factor,
        open_development: linear(left.open_development, right.open_development),
        incurred_rate: linear(left.incurred_rate, right.incurred_rate)
      },
      warning: "Age " + age + " interpolated between " + lower + " and " + upper +
        " months using compounded links and linear open-claim development."
    };
  }

  function calibrate(ages, years, {
    tail_incurred = 1, tail_count = 1, closed_load = 0, late_relativity = 1, minimum_support = 10,
    sparse_method = "same_age"
  } = {}) {
    check(["same_age", "pooled"].includes(sparse_method), "Choose same_age or pooled for sparse_method");
    finite(tail_incurred, tail_count, closed_load, late_relativity, minimum_support);
    check(tail_incurred > 0 && tail_count >= 1 && late_relativity >= 0 && minimum_support >= 0,
      "Invalid tail, late-report relativity or minimum support");
    check(Array.isArray(ages) && Array.isArray(years) && ages.length && years.length >= ages.length,
      "Need at least one age and at least as many years as ages");
    ages = ages.slice();
    for (const labels of [ages, years.map(y => y?.year)]) {
      check(labels.every((v, i) => Number.isInteger(v) && (!i || v > labels[i - 1])),
        "Years and ages must be strictly increasing whole numbers");
    }
    years.forEach((y, i) => {
      const size = Math.min(ages.length, years.length - i);
      for (const row of [y.incurred, y.reported, y.open]) {
        check(Array.isArray(row) && row.length === size,
          "Expected " + size + " observed cells in each triangle for " + y.year);
        finite(...row);
      }
      y.reported.forEach((n, k) => counts(y.year, n, y.open[k]));
      check((y.exposure == null) === (years[0].exposure == null),
        "Provide portfolio exposure for all years or none");
      if (y.exposure != null) {
        finite(y.exposure);
        check(y.exposure > 0, "Portfolio exposure must be positive for " + y.year);
      }
    });

    const loss = cumulative(ages, years, "incurred", tail_incurred, "incurred");
    const count = cumulative(ages, years, "reported", tail_count, "reported count");
    const warnings = [], by_year = {}, by_age = {};
    const lastLink = loss[ages.length - 2];
    if (tail_incurred === 1 && lastLink > 1.005) {
      warnings.push("Last incurred link is " + fourPlaces.format(lastLink) + ". A tail factor may be needed.");
    }
    const projected = years.map(y => {
      const k = y.incurred.length - 1;
      const amount = y.incurred[k] * loss[k], claims = y.reported[k] * count[k];
      finite(amount, claims);
      check(claims > 0, "No ultimate claims to estimate severity for " + y.year);
      const frequency = y.exposure == null ? null : claims / y.exposure;
      if (frequency != null) finite(frequency);
      by_year[y.year] = {severity: amount / claims, frequency, reported: y.reported.slice()};
      return {amount, claims};
    });

    // Fit the signed balance after closed and late claims.
    const denominators = [], carried = [];
    let previousLate = 1;
    ages.forEach((age, k) => {
      check(count[k] > 0, "Nonpositive count factor at age " + age);
      const share = 1 / count[k], late = (1 - share) * late_relativity;
      check(share <= 1 + 1e-12 && late <= 1 && late <= previousLate + 1e-12,
        "Inconsistent reported or late share at age " + age);
      previousLate = late;
      let development = 0, closedCost = 0, lateCost = 0, denominator = 0, opens = 0;
      let incurredBase = 0;
      for (let i = 0; i < years.length - k; ++i) {
        const y = years[i], severity = by_year[y.year].severity;
        development += projected[i].amount - y.incurred[k];
        closedCost += severity * (y.reported[k] - y.open[k]);
        lateCost += severity * (projected[i].claims - y.reported[k]);
        denominator += severity * y.open[k];
        incurredBase += Math.max(y.incurred[k], 0);
        opens += y.open[k];
      }
      const balance = development - closed_load * closedCost - late_relativity * lateCost;
      denominators.push(denominator);
      carried.push(opens ? balance : 0);
      let start = k, pooled = opens, d = 0, incurred_rate = 0;
      const thin = k > 0 && sparse_method === "same_age" && (opens < minimum_support || !opens);
      if (thin) {
        const prefix = "Age " + age + " has " + diagnostic(opens) + " portfolio open " +
          (opens === 1 ? "claim. " : "claims. ");
        if (incurredBase > 0) {
          const weight = denominator > 0 && minimum_support > 0 ? opens / minimum_support : 0;
          d = denominator > 0 ? weight * balance / denominator : 0;
          incurred_rate = (1 - weight) * balance / incurredBase;
          warnings.push(prefix + "Same-age allocation uses " + diagnostic(100 * weight) +
            "% on open claims and the rest on positive incurred.");
        } else if (denominator > 0) {
          d = balance / denominator;
          warnings.push(prefix + "No positive incurred. Using open claims only.");
        } else {
          warnings.push(prefix + "Residual " + balance.toLocaleString("en-US", whole) +
            " unallocated. No positive base.");
        }
      } else {
        while (start && pooled < minimum_support) pooled += by_age[ages[--start]].support;
        const base = sum(denominators.slice(start));
        d = base > 0 ? sum(carried.slice(start)) / base : 0;
      }
      const residual = balance - d * denominator - incurred_rate * incurredBase;
      finite(share, d, incurred_rate, residual, pooled);
      by_age[age] = {
        loss_factor: loss[k], count_factor: count[k], reported_share: share, open_development: d,
        support: opens, pooled_support: pooled, pool_start: ages[start], residual, incurred_rate
      };
      if (age >= 120 && opens < Math.max(10, minimum_support) && !warnings.includes(tailCaution))
        warnings.push(tailCaution);
      if (k === 0 && opens < minimum_support) warnings.push("Age " + age + " has only " +
        diagnostic(opens) + " open " + (opens === 1 ? "claim" : "claims") +
        ", below the minimum of " + diagnostic(minimum_support) +
        ". There is no earlier age to pool with. Use the estimate with caution.");
      if (start < k) warnings.push("Age " + age + " pooled from age " + ages[start] +
        " (" + diagnostic(pooled) + " open claims)");
      if (!opens && !thin) warnings.push("Age " + age + " has no open claims. Residual " +
        residual.toLocaleString("en-US", whole) + " unallocated.");
      if (d < 0) warnings.push("Age " + age + " has negative open development " +
        fourPlaces.format(d) + " at r=" + diagnostic(late_relativity));
    });

    const profile = {ages, by_age, by_year, closed_load, late_relativity, minimum_support, sparse_method, warnings};
    profile.at_age = age => lookup(profile, age).factors;
    profile.link_ratios = (start, end) => {
      check(ages[0] <= start && start < end && end <= ages[ages.length - 1],
        "Choose two increasing ages within the observed range");
      const a = profile.at_age(start), b = profile.at_age(end);
      check(a.loss_factor > 0 && b.loss_factor > 0, "Link ratios require positive loss factors");
      return [a.loss_factor / b.loss_factor, a.count_factor / b.count_factor];
    };
    return profile;
  }

  function reserveRule(settings) {
    check(settings && typeof settings === "object" && !Array.isArray(settings),
      "Supply reserve settings as a percentage or amount per open claim");
    const {percent = 0, per_open = 0, through_age = null} = settings;
    finite(percent, per_open);
    check(!percent || !per_open, "Choose either a reserve percentage or an amount per open claim");
    check(percent >= -100, "Reserve adjustment cannot reduce booked reserves by more than 100%");
    check(through_age == null || (Number.isInteger(through_age) && through_age > 0),
      "Reserve adjustment age must be a positive whole number of months");
    const active = !!(percent || per_open);

    function amount({year, age, incurred, open, case_reserve}) {
      if (case_reserve != null) {
        finite(case_reserve);
        check(case_reserve >= 0 && case_reserve <= Math.max(incurred, 0),
          year + " case reserve must be nonnegative and within incurred");
        check(!case_reserve || open, year + " has a case reserve but no open claims");
      }
      if (!active || !open || (through_age != null && age > through_age)) return 0;
      check(case_reserve != null || (!percent && per_open >= 0),
        year + " needs a booked case reserve for this adjustment");
      let change = percent ? case_reserve * (percent / 100) : per_open * open;
      if (!percent && case_reserve != null && change < -case_reserve) {
        check(-change - case_reserve <= 1e-9, year + " reserve reduction exceeds the booked case reserve");
        change = -case_reserve;
      }
      finite(change);
      return change;
    }
    return {active, amount};
  }

  function withFactors(row) {
    return {
      ...row, reserve_impact: row.ultimate_loss - row.base_ultimate_loss,
      loss_factor: row.incurred > 0 ? row.ultimate_loss / row.incurred : null,
      count_factor: row.reported > 0 ? row.ultimate_count / row.reported : null
    };
  }

  function estimate(profile, rows, {credibility = 10, policy_year = false, reserve_adjustment = {}} = {}) {
    const rule = reserveRule(reserve_adjustment);
    check(Array.isArray(rows) && rows.length && rows.length <= 10,
      "Supply one to ten years of account history");
    check(new Set(rows.map(r => r?.year)).size === rows.length, "Duplicate account year");
    finite(credibility);
    check(credibility >= 0, "Credibility constant must be nonnegative");

    const warnings = profile.warnings.slice(), last = profile.ages[profile.ages.length - 1];
    const hasExposure = rows[0]?.exposure != null;
    let useExposure = false, reported = 0, expected = 0, portfolioReports = 0;
    const prepared = rows.map(row => {
      check(Number.isInteger(row?.year) && Number.isInteger(row.age),
        "Year and age must be whole numbers");
      finite(row.incurred, row.reported, row.open);
      counts(row.year, row.reported, row.open);
      check((row.exposure != null) === hasExposure, "Provide account exposure for all years or none");
      if (row.exposure != null) {
        finite(row.exposure);
        check(row.exposure >= 0, "Negative account exposure for " + row.year);
      }
      const origin = profile.by_year[row.year];
      check(origin, "Year " + row.year + " is absent from the portfolio");
      const {k, factors, linear, warning} = lookup(profile, row.age);
      if (row.age > last) warnings.push("Age " + row.age + " exceeds the last age. Using age " +
        last + " and the tail.");
      if (warning) warnings.push(warning);
      if (row.age >= 120 && profile.ages.slice(linear ? k - 1 : k, k + 1).some(
        age => profile.by_age[age].support < Math.max(10, profile.minimum_support)
      )) warnings.push(tailCaution);
      const reports = origin.reported;
      portfolioReports += linear && k < reports.length
        ? linear(reports[k - 1], reports[k]) : reports[Math.min(k, reports.length - 1)];
      let prior = 1;
      if (hasExposure && origin.frequency != null) {
        useExposure = true;
        prior = row.exposure * origin.frequency;
      }
      reported += row.reported;
      expected += prior * factors.reported_share;
      return {row, factors, severity: origin.severity, prior};
    });

    const K = useExposure ? credibility : 0;
    finite(reported + K, expected + K);
    check(expected + K !== 0, "Zero expected reports require positive credibility constant K");
    const scale = (reported + K) / (expected + K);
    if (!useExposure) {
      if (hasExposure) warnings.push("Portfolio has no exposure. Pooled the account's years.");
      if (!reported) warnings.push("No exposure and no reported claims. Unreported count is zero.");
    }

    const results = prepared.map(({row, factors: f, severity, prior}) => {
      const missing = scale * prior * (1 - f.reported_share);
      const opened = f.open_development * severity * row.open;
      const incurred_development = f.incurred_rate * Math.max(row.incurred, 0);
      const closed = profile.closed_load * severity * (row.reported - row.open);
      const late = profile.late_relativity * severity * missing;
      const base = row.incurred + (opened + closed + late + incurred_development);
      const adjustment = rule.amount(row);
      const raw = base + adjustment;
      const benchmark = row.incurred + (f.loss_factor - 1) * row.incurred;
      finite(raw, benchmark, missing);
      if (raw < 0) warnings.push("Ultimate loss floored at zero for " + row.year);
      return withFactors({
        year: row.year, age: row.age, incurred: row.incurred, reported: row.reported,
        ultimate_loss: Math.max(raw, 0), ultimate_count: row.reported + Math.max(missing, 0),
        portfolio_loss: Math.max(benchmark, 0), base_ultimate_loss: Math.max(base, 0),
        reserve_adjustment: adjustment, open_development: opened, closed_development: closed, incurred_development,
        unreported: late, unreported_count: missing, portfolio_loss_factor: f.loss_factor,
        portfolio_count_factor: f.count_factor, floored: raw < 0
      });
    });

    const totals = {reported};
    for (const key of ["incurred", "ultimate_loss", "ultimate_count", "portfolio_loss",
                       "base_ultimate_loss", "reserve_adjustment"]) {
      totals[key] = sum(results.map(row => row[key]));
    }
    finite(...Object.values(totals));
    if (rule.active && !results.some(row => row.reserve_adjustment)) {
      warnings.push("No eligible open claim amount for the selected reserve adjustment.");
    }
    if (policy_year) warnings.push("Policy years treated as accident years. Exposure timing may differ.");
    if (portfolioReports > 0 && reported / portfolioReports > 0.2) {
      const share = 100 * (reported / portfolioReports);
      warnings.push("Account holds " + share.toLocaleString("en-US", {...whole, useGrouping: false}) +
        "% of portfolio reports in these cells. Calibration partly reflects its own experience.");
    }
    const mode = useExposure ? "with exposure" : "without exposure";
    return {rows: results, totals: withFactors(totals), mode, warnings: [...new Set(warnings)]};
  }

  return {calibrate, estimate};
})();
