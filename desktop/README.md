# Account-Level LDF Calculator for desktop

Choose one version. All three include the same calculator, input templates, simulated portfolio and five-year example. The app runs locally without Python, a terminal, a server or a network connection.

| Version | How to open |
| --- | --- |
| [Windows x64](windows/README.md) | Choose **Extract All** on the Windows ZIP, then double-click **Account-Level-LDF.exe**. Keep **WebView2Loader.dll** beside it. Look for **Windows check passed** in the title bar. Requires the installed Microsoft Edge WebView2 Runtime. |
| [Mac](mac/README.md) | Open the Mac ZIP, then double-click **Account-Level LDF Calculator**. Requires macOS 14 or later on Apple silicon or Intel. |
| Single file | Open **Account-Level-LDF.html** in an up-to-date desktop browser. The calculator works offline. |

The Windows executable is unsigned. The Mac app has an ad hoc signature and no Apple notarization. Managed computers may require approval from IT. Use your organization's approved software and data storage locations.

## Try a saved scenario

1. Extract the four example cases. Select **Open case** and choose **4-inadequate.json**. This is simulated account 1 at month 17. The five years are aged 65, 53, 41, 29 and 17 months.
2. Leave **Through age** at 24. Change **Case reserves (%)** from 0 to 20. Only the youngest year qualifies. The adjustment adds 20% of $161,827.06, or $32,365.41. The five-year estimate moves from $1,790,694 to $1,823,059, rounded to whole dollars. The portfolio control stays at $1,761,816.
3. Clear the age limit to include all years. Expand **Development by year** to see each year's contribution. Use **Reset to zero** to return to the neutral setting and the default age limit of 24 months.
4. Try −20% with **3-redundant.json**. The two cases have identical reported and open counts, payments and final losses. Their booked reserves differ.
5. In **1-few.json** no claims are open at this valuation, so a reserve change has no effect. In **2-many.json** there are nine open claims in the youngest year. Open counts already affect the base estimate.

These cases show a single matched account. The [four-scenario comparison](../tools/reserve_scenarios/README.md) evaluates 1,000 accounts per scenario.

## Use a different portfolio or account

1. Choose **Portfolio**. Save the templates, replace the example values with your portfolio data, then select the CSV triangles for cumulative incurred, cumulative reported counts and open counts at each valuation. Match the accident years and development months exactly. Use increasing whole months in the column headers, oldest accident year first, and leave future cells blank. Preserve trailing commas for blank cells. Optional portfolio exposure must be positive for every year.
2. Select **Use portfolio**. Check the portfolio name and year range. The built-in portfolio is simulated and remains active until you change it. **New account** clears the account and keeps the selected portfolio. **Load example** restores both example inputs.
3. Choose **New account** and enter up to ten accident years, or use **Template** and **Import CSV**. The account columns are `accident_year,age,reported_incurred,reported_count,open_count,exposure,case_reserve`. The last two columns are optional. Use UTF-8 CSV and quote cells containing commas. Each CSV can be up to 5 MB.
4. Match years to the portfolio. Enter age in months. Intermediate ages such as 17 use geometric interpolation of cumulative loss and count factors. Ages beyond the last observation use its factors and tail. Ages before the first observation are rejected.
5. Enter incurred loss including booked case reserves. Reported counts include open and closed claims. For exposure-based estimates, supply comparable exposure for the portfolio and every account year. Otherwise clear **Use exposure** to pool account years.
6. Use the reserve control only for an additional change you intend to model. Enter a signed percentage of booked reserves or a signed amount per open claim. A positive amount strengthens and a negative amount releases reserves. Percentage changes and negative per-claim changes require the booked balance for eligible open years. Reductions cannot exceed that balance. Clearing **Through age** includes all ages. It is inclusive when populated.
7. Review adjusted and unadjusted estimates, the portfolio benchmark, development detail and any calculation notes. Results update immediately. Correct validation errors before saving.
8. Select **Save case** for a reusable JSON copy of the portfolio, account and settings. Choose **Export CSV** for year-level results, the total, controls and reserve settings. Save your work before closing. Files contain plain text.

The calculation adds each year's adjustment once, then floors that year's ultimate at zero. The displayed impact is the change after flooring. Claim counts and portfolio factors stay fixed. The desktop interface uses the Python module's default tail factors of 1, closed load of 0, late-report relativity of 1, minimum open support of 10 and exposure credibility constant of 10. See the [Python integration guide](../docs/account-level-ldf.md) for configuration details.

## Few open claims

Five years of account history is typical. You can use up to ten. **When an updated portfolio has few open claims at 120 months (10 years) or later, use affected account factors with caution.** Check each remaining file and compare the portfolio LDF.

1. Read **Calculation notes**. At the first age, fewer than ten open claims triggers a warning and leaves the direct calculation unchanged. Later ages with fewer than ten opens allocate part of the remaining development in proportion to positive incurred at the same age. **By incurred** shows that amount, even for a year with no open claims.
2. To test a different tail, open **Portfolio**, leave the file selectors blank, change **Incurred tail** or **Count tail**, then choose **Use portfolio**. A factor of 1 assumes no further net development. Changing a portfolio tail changes both the account estimate and the portfolio comparison. Review the selected tails whenever you import new triangles.
3. Save the case or export the CSV to keep the assumptions. Older saved cases default to unit tails and recalculate under the current method. The original pooling remains available in Python with `sparse_method="pooled"`.

## Developer build

From the repository root, run the following commands for the targets you need. The first command uses only Python's standard library and creates the offline file shared by both native applications.

```sh
python3 tools/build_desktop.py
bash desktop/mac/build.sh
uv run --no-project --script desktop/windows/build.py
```

Outputs go to `dist/`. The Mac build requires Apple developer command line tools and a desktop session. The Windows build uses a pinned compiler and WebView2 SDK at build time. See the platform guides above. Run `python -m pytest tests/test_desktop_engine.py` with Node.js and the project test environment for parity checks. Native self-tests exercise the example, reserve edits, interpolation, CSV export, JSON round trips, exposure handling and invalid data.
