# Getting started with the calculator

This guide takes you from nothing installed to your first account result in about fifteen minutes. You do not need to know Python or use a terminal. The calculator runs on your own computer; nothing you load into it is uploaded anywhere.

**In short:** download the folder, create a one-line launcher in Notepad, double-click it, and the calculator opens in your browser with example data already loaded. Then swap in your own portfolio triangles and account.

[Part 1: Install](#part-1-install-once) · [Part 2: Start](#part-2-start-the-calculator) · [Part 3: First result](#part-3-your-first-result-with-the-example-files) · [Part 4: Your own data](#part-4-use-your-own-data) · [Part 5: Read the results](#part-5-read-the-results) · [Troubleshooting](#troubleshooting)

## What you need

- A Windows or Mac computer with internet access for the first run.
- About 1 GB of free disk space for Python and its libraries.
- Your portfolio's three triangles (reported incurred, open counts, reported counts) and the account's figures by accident year. Part 4 shows the layout.

## Part 1: Install (once)

### Step 1. Download the project

1. Go to <https://github.com/kai622-byte/account-level-ldf>.
2. Click the green **Code** button, then **Download ZIP**.
3. Check the file in your Downloads folder. **It should be a few MB.** If it is 0 KB, your company's web filter stopped it; see [Troubleshooting](#troubleshooting).

### Step 2. Unzip it

1. Right-click the ZIP and choose **Extract All** (on a Mac, double-click it).
2. Move the extracted folder somewhere permanent, such as `Documents\account-level-ldf`.
3. Open the folder. You should see `pyproject.toml`, a `src` folder and an `examples` folder.

**Do not run anything from inside the ZIP.** Windows lets you open a ZIP like a folder, but the calculator cannot start from there.

### Step 3. Create the launcher (Windows)

The launcher ships as a text file, because company filters often block downloads that contain a runnable script. You turn it into a launcher yourself:

1. Double-click `Start calculator (Windows).txt`. It opens in Notepad.
2. Choose **File → Save As**.
3. Leave the folder as it is (the project folder).
4. Set **Save as type** to **All files (\*.\*)**.
5. Type the name `Start calculator.bat` and click **Save**.

You now have `Start calculator.bat` in the project folder. **This is the file you double-click from now on.** You can right-click it and choose *Send to → Desktop (create shortcut)* for a desktop icon.

**On a Mac**, skip this step: use `Start calculator (Mac).command` in the folder. The first time, right-click it and choose **Open**, then confirm.

## Part 2: Start the calculator

1. Double-click **Start calculator.bat**.
2. If Windows shows *"Windows protected your PC"*, click **More info**, then **Run anyway**.
3. A black window opens. **The first run takes a few minutes**: it installs a small tool called uv, then downloads Python and the libraries the calculator uses. Later runs start in seconds.
4. Your browser opens at `http://localhost:8501` with the calculator.

**Keep the black window open while you work.** Closing it stops the calculator. To use it again, double-click the launcher again.

## Part 3: Your first result with the example files

The page opens with a simulated portfolio and a simulated account already loaded, so you can see a full result before preparing any data.

1. At the top, **Portfolio triangles** is set to *Example files* and **Account rows** to *Example account*.
2. Scroll down. You will see:
   - **Portfolio development**: the portfolio's factors by age.
   - **Account results**: ultimate loss and count by accident year, with the adjusted factor beside the portfolio's factor.
   - **Four totals**, including the account's five-year ultimate loss (2,475,816 in the example) and what the portfolio factor alone would give (2,671,977).
3. Open the sidebar on the left (the **>** arrow at the top left if it is hidden) to see the assumptions. Change the **Closed-claim load c** to 0.05 and watch the results update.

## Part 4: Use your own data

### Prepare the portfolio triangles

**Easiest: one Excel workbook.** Copy `examples\book_triangles.xlsx` and replace its numbers with yours. It has these sheets:

| Sheet | Content |
|---|---|
| `incurred` | reported incurred (paid plus case outstanding), cumulative |
| `open_counts` | claims open at each valuation |
| `reported_counts` | every claim ever reported, including those closed without payment, cumulative |
| `exposure` | optional: one value per accident year, for the credibility count of unreported claims |

Each triangle has **accident years down the first column and ages in months across the header row**:

| accident_year | 12 | 24 | 36 | … |
|---|---|---|---|---|
| 2016 | 28,710,633 | 36,619,617 | 41,132,162 | … |
| 2017 | 32,806,765 | 36,674,908 | 43,504,136 | … |
| 2018 | 27,796,612 | 33,705,868 | | |

Leave the cells below the latest diagonal empty. **A zero is read as data, not as missing.** The exposure sheet has two columns, `accident_year` and `exposure`.

You can instead give three CSV files with the same layout; choose *Three CSV files* on the page.

### Prepare the account

One row per accident year, up to ten rows, as a CSV (copy `examples\account_history.csv`):

| accident_year | age | reported_incurred | reported_count | open_count | exposure | case_reserve |
|---|---|---|---|---|---|---|
| 2021 | 60 | 135,227.50 | 9 | 0 | 200 | 0 |
| 2022 | 48 | 231,664.17 | 16 | 1 | 200 | 4,997.36 |
| 2023 | 36 | 865,662.44 | 13 | 4 | 200 | 26,003.01 |

- `age` is months from the start of the accident year to the account's valuation, in whole months. Enter 17 if the account is 17 months old. The calculator automatically splits the link between the surrounding portfolio ages, such as 12 and 24.
- `reported_count` counts every claim ever reported, the same way the portfolio counts them.
- `exposure` is optional. Leave the column out if you have none.
- `case_reserve` is the outstanding amount already included in reported incurred. Leave unknown amounts blank. You can omit this column for a neutral estimate or a positive amount per open claim.

In Excel, save it with **File → Save As → CSV (Comma delimited)**. Type numbers without commas or currency signs.

**The portfolio and the account must be on the same basis**: the same claim-count definition and the same limit and deductible. The sidebar has a box to label each basis, and the labels are printed with the results.

### Load them

1. Under **Portfolio triangles**, choose **One workbook** and drag your workbook onto the upload box (or choose *Three CSV files*).
2. Under **Account rows**, choose **Upload CSV** and drop your account file. For a quick try you can also choose **Type rows** and edit the rows on the page.
3. If something in the files is wrong, a red message names the cell or row. Fix it in Excel, save, and upload again.

### Try a reserve adjustment

1. Leave the example loaded. In the sidebar under **Reserve adequacy**, choose **Percent of case reserves**.
2. Enter **20** and set **Apply through age (months)** to **24**. This example assumes reserves are booked more slowly than usual in the two youngest years.
3. The estimated ultimate should increase by **19,548.16**. The portfolio comparison stays unchanged. Enter **0** to return to the base estimate.

For your own account, choose a correction only for the difference from the portfolio's usual reserving practice. For a positive adjustment without a reserve split, select **Amount per open claim**.

### Set the assumptions

The sidebar holds the assumptions. The defaults are a reasonable start; the ones most worth a look:

| Assumption | When to change it |
|---|---|
| Incurred tail factor | Your portfolio still develops after the last age in the triangle. The page warns you when the last factor suggests a tail is needed. |
| Count tail factor | Claims are still being reported after the last age. |
| Closed-claim load c | Closed claims reopen in your line. Set it in units of average severity: 0.02 means a closed claim carries 2% of a claim's average cost in further development. |
| Late-report severity relativity r | Claims reported late are larger or smaller than average. |

The [calculator guide](calculator-guide.md) explains every assumption in detail.

## Part 5: Read the results

- **Interpolated development factors** appears only for ages between portfolio columns. It shows both parts of each loss and count link and the remaining factors to ultimate. The export includes these on the *interpolated links* sheet.
- **Account results table**: for each accident year, the **ultimate loss**, the **loss factor** (ultimate over reported) and the **portfolio loss factor** beside it. Where the two differ, the account's mix of open and closed claims differs from the portfolio's at that age.
- **How each ultimate splits** shows incurred, development on open and closed claims, development allocated by incurred, unreported losses and any reserve adjustment.
- **Read the warnings** whenever you update a portfolio. If the first age has fewer than ten open claims under the default settings, the estimate stays unchanged and the calculator flags it. Later ages with few open claims allocate some development by incurred. **At 120 months or later, review the tail and remaining claims and use affected account factors with caution.**
- **Totals**: the five-year factor is total ultimate over total reported, not an average of the yearly factors.
- **Warnings** (yellow boxes) flag inputs that need a second look, such as an account that makes up a large share of the portfolio.
- **When the adjustment is unreliable**: the page lists the situations where the portfolio factor did better in testing. Read these before relying on a result.

**To keep a record**, click **Export workbook** at the bottom. It saves one Excel file with your inputs, the portfolio development, the results, the assumptions and the warnings.

## Troubleshooting

| What you see | What to do |
|---|---|
| The downloaded ZIP is 0 KB | Your company's web filter blocked it. Try another browser (Chrome or Edge). If it is still 0 KB, ask IT to allow downloads from github.com, or have the folder sent to you through OneDrive or Teams. |
| Double-clicking the launcher does nothing, or a window flashes and closes | Right-click the ZIP, choose **Properties**, tick **Unblock**, click OK, then extract it again and repeat Step 3. |
| *"This app has been blocked by your system administrator"* | Your company does not allow batch files to run. Ask IT. |
| *"uv could not be installed"* | The installer needs winget, which may be missing or blocked. Ask IT to install **uv by Astral** (winget id `astral-sh.uv`), then double-click the launcher again. |
| The black window shows an error while downloading | Your network is blocking the download of Python or its libraries. Send the last lines of the window to whoever maintains the calculator, or ask IT to allow downloads from github.com and pypi.org. |
| The browser does not open | Open your browser yourself and go to `http://localhost:8501`. |
| *"Cannot compute: …"* in red | The message names the problem in your files, such as a blank cell inside a triangle or an account year missing from the portfolio. Fix it and upload again. |
| The page looks stuck | Close the black window, double-click the launcher again, and refresh the browser. |
