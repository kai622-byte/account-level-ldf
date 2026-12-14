"""Generate a self-contained comparison from the final CSVs."""

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODES = ["without exposure", "with exposure"]
LABELS = {
    "status": "Standard",
    "status-severity": "Tuned severity",
    "blend-0.75": "75% blend",
    "open-dollar": "Open dollar",
    "rule": "Selection rule",
    "severity-K300": "Fixed severity",
    "known-count": "Known count",
}


def chart():
    data = []
    for mode in MODES:
        values = {}
        for filename in ("selection", "heldout"):
            with (HERE / f"{filename}.csv").open() as stream:
                for row in csv.DictReader(stream):
                    key = row["method"]
                    if row["mode"] != mode:
                        continue
                    values.setdefault(key, {"label": LABELS.get(key, key)})
                    for field in (
                        "selected",
                        "reporting_lowest_or_tied",
                        "delta_pct",
                        "low_pct",
                        "high_pct",
                    ):
                        if field in row:
                            values[key][field] = float(row[field])
        for field in ("reporting_lowest_or_tied", "selected"):
            assert sum(x.get(field, 0) for k, x in values.items() if k != "status-regression") == 32
        assert values["status-regression"]["delta_pct"] == 0
        data.append(values)
    return TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":")))


TEMPLATE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Estimator selection and held-out error</title>
<style>
*{box-sizing:border-box}
body{margin:0;font:14px/1.4 var(--font-sans,system-ui);color:var(--foreground,CanvasText)}
main{max-width:750px;margin:auto;font-variant-numeric:tabular-nums}
nav{display:flex;gap:4px;width:fit-content;background:var(--secondary,#8882);
padding:3px;border-radius:var(--radius,8px)}
button{padding:5px 12px;cursor:pointer;font:inherit;font-size:13px;
color:inherit;background:transparent;border:1px solid transparent;border-radius:6px}
button[aria-pressed=true]{background:var(--card,Canvas);font-weight:600;
border-color:var(--border,#8885)}
h2{font-size:15px;margin:17px 0 3px;font-weight:650}
p{color:var(--muted-foreground,GrayText);font-size:12px;margin:0 0 9px;line-height:1.45}
.grid{display:grid;gap:7px 15px;grid-template-columns:110px 1fr 1fr;
align-items:center;font-size:13px}
.head{font-size:12px;color:var(--muted-foreground,GrayText)}
.count{display:flex;align-items:center;gap:6px}
.track{height:11px;border-radius:2px;flex:auto;background:var(--secondary,#8882)}
.fill{height:100%;border-radius:2px;background:var(--chart-1,#4172b9)}
.held{background:var(--chart-2,#128377)}
.num{width:18px;text-align:right}
.plot{display:grid;grid-template-columns:110px 1fr 64px;align-items:center;column-gap:12px;
font-size:13px}
.line{height:27px;position:relative}
.line i{position:absolute;width:1px;top:0;bottom:0;background:var(--border,#8884)}
.line .zero{background:var(--foreground,CanvasText);opacity:.65}
.interval{position:absolute;top:12px;height:3px;background:currentColor;border-radius:3px}
.dot{position:absolute;top:9px;height:9px;width:9px;border-radius:50%;
transform:translateX(-50%);background:currentColor}
.right{text-align:right}
.scale{position:relative;height:20px}
.scale span{position:absolute;transform:translateX(-50%);font-size:11px;
color:var(--muted-foreground,GrayText)}
.foot{margin:9px 0 0;font-size:12px}
@media(max-width:470px){.grid,.plot{font-size:12px;column-gap:7px}
.grid{grid-template-columns:94px 1fr 1fr}
.plot{grid-template-columns:94px 1fr 52px}
button{font-size:12px;padding:5px 8px}.head{font-size:11px}
.count{gap:2px}}
</style>
<main>
<nav aria-label="Exposure data">
<button type="button" aria-pressed="true">Without exposure</button>
<button type="button" aria-pressed="false">With exposure</button>
</nav>
<div aria-live="polite" id="result"></div>
</main>
<script>
const data=__DATA__, buttons=Array.from(document.querySelectorAll("button"));
const always=["status","status-severity","blend-0.75"];
const keys=Object.keys(data[0]).filter(k=>k!=="status-regression"&&
 (always.includes(k)||data.some(d=>d[k].selected||d[k].reporting_lowest_or_tied)));
const compare=["status-severity","severity-K300","rule","blend-0.75","open-dollar","known-count"];
const all=data.flatMap(d=>compare.map(k=>d[k]));
const low=Math.min(-1,Math.floor(Math.min(...all.map(x=>x.low_pct))));
const high=Math.max(3,Math.ceil(Math.max(...all.map(x=>x.high_pct))));
const pos=x=>100*(x-low)/(high-low);
const fmt=x=>(x>0?"+":"")+x.toFixed(2)+"%";
const ticks=Array.from({length:high-low+1},(_,i)=>low+i);
const bar=(n,c)=>`<div class="count"><div class="track"><div class="fill ${c}"
 style="width:${n/32*100}%"></div></div><span class="num">${n}</span></div>`;
function render(i){
 buttons.forEach((b,n)=>b.setAttribute("aria-pressed",n===i));
 const d=data[i];
 let rows=keys.map(k=>`<div>${d[k].label}</div>${bar(d[k].selected,"")}
 ${bar(d[k].reporting_lowest_or_tied,"held")}`).join("");
 let ci=compare.map(k=>{
 const a=d[k];
 const label=`${a.label}  ${fmt(a.delta_pct)} (95% CI ${fmt(a.low_pct)} to ${fmt(a.high_pct)})`;
 return `<div>${a.label}</div><div class="line" role="img" aria-label="${label}" title="${label}">
 ${ticks.map(t=>`<i class="${t===0?"zero":""}" style="left:${pos(t)}%"></i>`).join("")}
 <div class="interval" style="left:${pos(a.low_pct)}%;
 width:${pos(a.high_pct)-pos(a.low_pct)}%"></div>
 <div class="dot" style="left:${pos(a.delta_pct)}%"></div></div>
 <div class="right">${fmt(a.delta_pct)}</div>`}).join("");
 document.getElementById("result").innerHTML=`
 <h2>How often each method won</h2>
 <p>Each of 32 runs used 5,500 portfolios for selection and 5,500 for testing.</p>
 <div class="grid"><div></div><div class="head">Rule selected</div>
 <div class="head">Best on test</div>${rows}</div>
 <p class="foot">Standard and regression tied in every run and count as one method.</p>
 <h2>Change in held-out error versus standard</h2>
 <p>Negative values favor switching. Lines show 95% intervals for the average change.</p>
 <div class="plot">${ci}<div></div><div class="scale">
 ${ticks.map(t=>`<span style="left:${pos(t)}%">${t>0?"+":""}${t}%</span>`).join("")}</div></div>
 <p class="foot">Error is normalized mean squared error, compared geometrically across
 44 cells and 32 seeds.
 Fixed severity uses K<sub>s</sub> = 300. The selection rule uses each run’s chosen method.</p>`;
}
buttons.forEach((b,i)=>b.addEventListener("click",()=>render(i)));
render(0);
</script></html>"""

if __name__ == "__main__":
    (HERE / "comparison.html").write_text(chart())
