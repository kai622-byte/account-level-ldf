# Account LDF simulator

Extract the ZIP and double-click **ldf-simulator.html**. The calculator, charts and CSV import work offline in a modern desktop browser. The optional explanation connector has a separate launcher.

## A two-minute check

1. Start with **LDFs** and the built-in five-year example. The LDF-only estimate is $1,381,876 and the plain LDF estimate is $1,339,100. Select **Calculation** to see the difference by year.
2. In **Simulation**, select **90th**. For each method, 90% of the trials have an absolute error at or below the amount shown. Lower is better. Click or tap the chart to pin a different percentile, or use the arrow keys when the chart has focus. The two curves sort errors separately. **Trials won** compares the methods on each paired trial.
3. Change **Booking noise** and select **Run simulation**. On a phone, open **Inputs & settings** first. Keep the seed fixed to compare the same underlying losses. The forecast on the entered data stays fixed as the trial results change.
4. Switch to **Triangles** for a second example. Try **Open mix effect** at 0% and 100%. The calculator always uses open claims. This control changes whether the scenario assumes that open status carries extra information about the remaining loss.
5. Select **Export** for annual results, all paired trials, a JSON report with assumptions, or the print view. Retain the original input files and the tool version with your report to reproduce a run.

**For an accuracy check on your own history**, use data as they looked at a past valuation. Add later final losses in the optional `actual_ultimate` column. **Actuals** compares the methods on those years without using the final losses in estimation. Avoid fitting the portfolio or selecting factors with later data. Historical accuracy cannot be established from a simulation alone.

## Import files

Choose **Import CSV or paste** (**Import data** on a phone), then **LDFs** or **Triangles**. Use **View data** to inspect or edit the existing tables. Download a template beside each input. The ZIP’s `templates` directory contains the same examples. Use UTF-8 CSV or paste a spreadsheet selection including headers. Do not include names, claim IDs or free text. Use a consistent currency, policy limit and claim definition. Dollar signs in results are display labels. There is no currency conversion.

| Available data | Files to use |
|---|---|
| Account with both age-to-ultimate factors | Use `ldf.csv`. Enter paid plus case reserves, all reported counts and each year’s loss and reported-count LDFs. |
| Schedule of factors and an account | Use `ldf-by-age.csv` and `ldf-account.csv`. Every account age must match a schedule age in months. |
| Only a schedule of factors | Use `ldf-by-age.csv` and enter outside severity. The simulator constructs up to ten years from the youngest ages, indexed back from year 10. Each age represents one consecutive year for trend. Change the assumed reports per age after import. The point estimates agree by construction. |
| Portfolio triangles with an account | Use `book_incurred.csv`, `book_reported_counts.csv`, `book_open_counts.csv` and `account_history.csv`. Include `book_exposure.csv` if all account and portfolio exposures are available. |
| Only the three triangles | Leave account history blank to use the latest diagonal for up to ten recent years. This reuses the calibration data and is an in-sample check. |

Use up to 10 distinct account years, 500 rows and 240 development ages per triangle, and 5 MB per file. Sort triangle years and months in ascending order. Cumulative incurred and cumulative reported counts must align with open-count snapshots. Preserve blanks for future cells and zeros for measured zero values. Reported-count LDFs must be at least 1. Counts are whole numbers. Use nonnegative amounts. Leave unknown final losses blank, including the trailing comma if the last field is empty.

**LDF-only inputs.** Outside severity is the average ultimate cost per claim at the latest accident year’s level. Enter 3 for a 3% annual trend. With no external estimate the calculation uses the account’s severity. With one such year, the result equals the plain LDF. The default credibility constant of 100 is an assumption. Increasing it puts more weight on the external estimate.

**Triangle inputs.** The account calculation uses the original portfolio adjustment, including its sparse-age treatment and intermediate-age interpolation. Review the loss and count tails and all notes in **Calculation**. The default tails are 1. The optional case reserve column is already included in incurred and is not added again.

## What a trial means

The two top estimates come from the input data. Each of the 500 to 20,000 trials is a different synthetic account conditional on the same reported counts, ages, open counts, exposure and factors. Both methods predict the same account before the tool compares them with its simulated final loss. This is a sensitivity exercise separate from the paper’s claim-level simulation. It does not calibrate uncertainty from one uploaded account.

- **Severity.** Set the starting cost per claim for each year from the trended outside assumption, or the fitted account severity if omitted. The triangle path uses the fitted portfolio cost for that year. Account severity CV controls the spread of a mean-one lognormal multiplier shared across years. CV means standard deviation divided by mean.
- **Counts.** For n reported claims and count LDF g, late count is Poisson with mean n × (g − 1), using a rounded normal approximation floored at zero for means of 50 or more. Zero reported claims therefore generate no late losses. Consider exposure-based estimates for those years.
- **Costs.** For each group of m reported or late claims, draw a lognormal total with mean m times shifted severity and CV equal to claim size CV divided by √m. Empty groups cost zero. Their sum is the simulated ultimate.
- **Incurred signal.** Let R be simulated ultimate on reported claims, B be reports times starting severity before the account shift, f be the loss LDF and w be the signal. Before noise, incurred is (g / f) × [w × R + (1 − w) × B]. If both factors equal 1, incurred equals R. With the default status setting, plain LDF is correct in expectation by construction. This assumption can favor the benchmark. High signal and low noise are particularly favorable to plain LDF.
- **Booking noise.** Multiply incurred by an independent mean-one lognormal draw each year with CV equal to the noise setting times min(1, |1 − 1/f|). For example, at f = 1.5 and 30% noise, this CV is 10%.
- **Open mix effect.** For triangles, let p be the portfolio fraction open among reports at that age, q the account fraction and h the effect. Replace g/f with max(0, g/f + h × (p − q) × min(1, (1 − g/f) / p)). Leave the ratio unchanged when p or the report count is zero. Interpolate portfolio open shares linearly between observed ages. This is a scenario assumption. Open counts are fixed across trials.
- **Scoring.** The percentage error is the sum of absolute account-level errors divided by the sum of simulated final losses. A win means a smaller absolute error in that trial. Errors within 10⁻¹⁰ times the largest of 1, either estimate and the simulated total count as ties. A method can win more often yet have a few large misses. Check the full CSV as well as the chart, which ends at the 95th percentile.

The seed reproduces draws with the same inputs, settings and simulator version. The model holds portfolio factors fixed. It cannot reproduce every reporting, reserving, or settlement practice. Use independent historical data before relying on results.

## Optional explanation connector

The standalone HTML page blocks outgoing requests. Use **Connectors → Copy prompt** if you prefer to review the summary manually. A copied prompt goes to your clipboard. Check your organization’s policy before sharing it.

For a direct connection, open a terminal in the extracted folder. Run `python start.py` with Python 3.10+ (`python3 start.py` on many Macs or `py start.py` on Windows). No additional packages are needed. Use the new browser tab the launcher opens. The launcher listens only on 127.0.0.1. Stop it with Ctrl+C when finished.

1. Keep **Off** for local use. Otherwise select **Connectors** and choose a provider. Nothing is sent just by making a selection.
2. Check the complete HTTPS destination. Supply a model ID when prompted and a short-lived credential approved for that service. Never enter a password, recovery code or session cookie. Keep credentials out of URLs, templates and command lines.
3. Review the prompt and destination. Check the approval box and select **Send summary once**. The explanation is displayed as text. It does not affect calculations.

| Provider | What you need |
|---|---|
| Claude | A [Messages API](https://platform.claude.com/docs/en/build-with-claude/working-with-messages) endpoint, model ID and API key. The default is `https://api.anthropic.com/v1/messages`. |
| Copilot company gateway | An organization-supplied OpenAI-compatible Chat Completions endpoint, model ID and bearer token. Use the full route including the chat completions path. A consumer chat URL will not work. |
| Microsoft 365 Copilot | An eligible work or school account, Copilot license and authorized delegated Graph access token. The launcher [creates a conversation](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/chat/copilotroot-post-conversations) and [sends the message](https://learn.microsoft.com/en-us/microsoft-365-copilot/extensibility/api/ai-services/chat/copilotconversation-chat) via the beta API with UTC and web grounding off. Your organization’s context and retention may apply. Check permissions and availability with IT. |

The default launcher requires a public HTTPS endpoint on port 443. The only supported query parameter is `api-version`. For a company intranet or a strict destination policy, your administrator can pin a single approved Claude or Copilot gateway with the `--gateway` option.

```sh
python start.py --gateway https://ai.example.org/v1/chat/completions
```

Replace the example with the exact URL from IT. This also permits that hostname to resolve to a private corporate address. It disables other destinations including Graph. TLS certificate verification is required. The launcher connects directly without proxies and does not follow redirects.

**What leaves the browser.** Uploaded tables stay on the page. The launcher accepts a fixed summary with the method, trial count, adjustment percentage, simulated win percentage, two aggregate error percentages and number of years with known outcomes. It sends that summary in the previewed prompt, with necessary authorization and service settings. It excludes years, individual outcomes, losses, claim counts, file names and original CSVs. The summary may still be sensitive. The provider may retain it, charge for requests or return an incorrect interpretation. The launcher does not store credentials or log requests. Use a trusted computer, avoid browser password saving and treat downloaded results as private.
