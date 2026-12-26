"""Generate a portable, escaped HTML research report with no external resources."""

from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from .models import RunOutput


def link(url: str, label: str | None = None) -> str:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return escape(label or url)
    return f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{escape(label or url)}</a>'


def write_report(output: RunOutput, path: Path) -> None:
    cards = []
    for result in output.results:
        intel = result.intelligence
        score = f"{intel.data_confidence_score:.0%}" if intel else "—"
        contacts = (
            "".join(
                f"<li>{escape(c.email)} <small>{link(c.evidence.source_url, 'source')}</small></li>"
                for c in intel.contact_points
            )
            if intel
            else ""
        )
        people = (
            "".join(
                f"<li><strong>{escape(p.name)}</strong> · {escape(p.role)} "
                f"<small>{link(p.evidence.source_url, 'source')} "
                f"{link(p.linkedin_url, 'LinkedIn') if p.linkedin_url else ''}</small></li>"
                for p in intel.key_people
            )
            if intel
            else ""
        )
        sources = "".join(
            f"<li>{link(p.url)} <span class='tag'>{escape(p.status)}</span>"
            f"<small>{escape(p.error or p.title)}</small></li>"
            for p in result.pages
        )
        warnings = "".join(f"<li>{escape(w)}</li>" for w in result.warnings)
        evidence = (
            "".join(
                f"<blockquote>{escape(e.quote)}<small>{link(e.source_url, 'Source')}</small></blockquote>"
                for e in [*intel.overview_evidence, *intel.audience_evidence]
            )
            if intel
            else ""
        )
        cost = (
            f"${result.usage.estimated_cost_usd:.6f}"
            if result.usage.estimated_cost_usd is not None
            else "Not configured"
        )
        cards.append(f"""<article>
<div class="card-head"><div><span class="eyebrow">COMPANY INTELLIGENCE</span>
<h2>{escape(result.domain)}</h2></div><span class="status {result.status}">{result.status}</span></div>
<p class="overview">{escape(intel.company_overview or "Overview not found") if intel else "Research results are not available for this run."}</p>
<div class="metrics"><div><b>{score}</b><span>Evidence / completeness score</span></div>
<div><b>{len([p for p in result.pages if p.status == "ok"])}</b><span>Pages retrieved</span></div>
<div><b>{result.usage.input_tokens + result.usage.output_tokens:,}</b><span>Tokens processed</span></div>
<div><b>{cost}</b><span>Estimated API cost</span></div></div>
<h3>Ideal customer profile</h3><p>{escape(intel.target_audience or "Not found in sources") if intel else "Not available"}</p>
<div class="columns"><section><h3>Public contact points</h3><ul>{contacts or '<li class="muted">Not found in sources</li>'}</ul></section>
<section><h3>Leadership &amp; team</h3><ul>{people or '<li class="muted">Not found in sources</li>'}</ul></section></div>
<details><summary>Evidence and research trail</summary>{evidence}<ul>{sources}</ul></details>
{"<aside><b>Research notes</b><ul>" + warnings + "</ul></aside>" if warnings else ""}
</article>""")
    html = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lead Atlas · Company research</title><style>
:root{font-family:Inter,"Segoe UI",Arial,sans-serif;color:#dce7f3;background:#070b14;line-height:1.65;color-scheme:dark}
*{box-sizing:border-box}html{min-height:100%;scroll-behavior:smooth}body{margin:0;background:radial-gradient(ellipse at 8% 8%,#123a514a,transparent 42%),radial-gradient(ellipse at 90% 32%,#35245f50,transparent 42%),radial-gradient(ellipse at 30% 80%,#0b494838,transparent 40%);background-attachment:fixed}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:linear-gradient(125deg,transparent 25%,#79cfff08 45%,transparent 62%);pointer-events:none}
header,main,footer{max-width:1120px;margin:auto;padding:30px 28px}header{padding-top:64px;padding-bottom:34px}
h1{font-size:clamp(34px,5vw,58px);font-weight:650;letter-spacing:-.045em;line-height:1.1;margin:26px 0 20px;color:#f0f7ff;text-wrap:balance}
h2{font-size:28px;letter-spacing:-.025em;margin:6px 0;color:#f1f7ff}h3{font-size:11px;text-transform:uppercase;letter-spacing:.14em;margin-top:28px;color:#a8c2d8}
.eyebrow{font-size:10px;letter-spacing:.18em;font-weight:600;color:#8aaac5}.brand{display:inline-flex;align-items:center;padding:9px 14px;border:1px solid #b7e7ff29;border-radius:12px;background:linear-gradient(140deg,#a9d9ff15,#80c5ff04);box-shadow:inset 0 1px 0 #ffffff12,0 6px 24px #0003;color:#b6e8f4;font-size:12px;font-weight:750;letter-spacing:.16em;backdrop-filter:blur(20px)}
.lead{max-width:650px;color:#a1b2c8;font-size:16px}.runbar{display:flex;flex-wrap:wrap;gap:12px 24px;border-top:1px solid #c0dfff1c;padding-top:22px;margin-top:28px;font-size:12px;color:#99acc2;overflow-wrap:anywhere}.runbar b{color:#e5f6ff}
article{position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(135deg,#c5e7ff12,#85b8de06 45%,#d1b7ff09);border:1px solid #b7d9ff29;border-radius:24px;padding:32px;margin:0 0 28px;backdrop-filter:blur(28px) saturate(130%);-webkit-backdrop-filter:blur(28px) saturate(130%);box-shadow:inset 0 1px 0 #e0f2ff21,inset 0 -1px 0 #ffffff05,0 18px 55px #00000035}
article::before{content:"";position:absolute;left:10%;right:10%;top:0;height:1px;background:linear-gradient(90deg,transparent,#c0eaff70,transparent);pointer-events:none}
.card-head{display:flex;align-items:center;justify-content:space-between;gap:16px}.status,.tag{border:1px solid #c6e4ff22;border-radius:20px;padding:5px 12px;font-size:11px;text-transform:capitalize;background:#9bbcd010;color:#bdcfe1;white-space:nowrap;box-shadow:inset 0 1px 0 #ffffff0a}
.success{background:#5ee5b310;color:#8ee8bf;border-color:#6cdeb335}.partial{background:#e8bd5e10;color:#edcf92;border-color:#e8bd5e30}.failed{background:#f2888610;color:#ffb0ac;border-color:#f2888630}
.overview{font-size:17px;max-width:880px;color:#c7d6e7}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;background:linear-gradient(135deg,#8dcfff08,#00000012);border:1px solid #bbdfff17;padding:22px;border-radius:16px;box-shadow:inset 0 1px 0 #ffffff08}
.metrics b{display:block;font-size:23px;font-weight:600;letter-spacing:-.025em;color:#dcf3ff;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.metrics span,small{display:block;color:#92a8c0;font-size:11px;line-height:1.6;margin-top:4px}.columns{display:grid;grid-template-columns:1fr 1fr;gap:30px}
ul{padding-left:20px}li{padding:6px 0;overflow-wrap:anywhere}li::marker{color:#6f91ad}a{color:#8cd9eb;text-underline-offset:4px;text-decoration-color:#8cd9eb55;transition:color .15s}a:hover{color:#d4faff;text-decoration-color:#d4faff}a:focus-visible,summary:focus-visible{outline:2px solid #83daee;outline-offset:5px;border-radius:3px}.muted{color:#98acc1}
details{border-top:1px solid #bddfff19;padding-top:18px;margin-top:24px}summary{cursor:pointer;font-weight:500;font-size:13px;color:#b8d4e7}summary::marker{color:#78b9cd}blockquote{border-left:2px solid #77cce25c;padding:10px 18px;margin:18px 0;color:#afc3d7;background:#a0dcff04;border-radius:0 10px 10px 0}
aside{background:linear-gradient(120deg,#dbb77809,#c6a2ff05);border:1px solid #dfc1991c;padding:16px 20px;border-radius:14px;margin-top:20px;font-size:12px;color:#b8c7d9}aside b{color:#d9c9ae;font-weight:500}aside ul{margin:5px 0}footer{font-size:11px;color:#8a9db5;padding-bottom:45px}
/* Matte black water glass with soft raised and recessed surfaces. */
:root{background:#0d0d0d;color:#e5e5e5}
body{background:radial-gradient(ellipse at 10% 10%,#74747432,transparent 44%),radial-gradient(ellipse at 90% 45%,#67676728,transparent 45%),linear-gradient(140deg,#202020,#171717 60%,#1f1f1f);background-attachment:fixed}
body::before{display:block;background:linear-gradient(115deg,transparent 15%,#e4e4e406 35%,transparent 48%,#e4e4e404 75%,transparent);z-index:0;pointer-events:none}
header,main,footer{position:relative}
h1,h2{color:#f5f5f5;text-shadow:0 2px 3px #00000030}h3,.eyebrow{color:#b3b3b3}
.brand{background:linear-gradient(145deg,#eeeeee12,#bebebe05);border-color:#e3e3e322;color:#e6e6e6;backdrop-filter:blur(18px);box-shadow:5px 5px 13px #0b0b0b66,-3px -3px 10px #dfdfdf08,inset 0 1px 0 #ffffff16}
.lead{color:#b5b5b5}.runbar{border-color:#d6d6d61c;color:#acacac}.runbar b{color:#e9e9e9}
article{background:linear-gradient(125deg,#e6e6e613,#cfcfcf06 48%,#d8d8d80c);border:1px solid #dedede24;box-shadow:12px 12px 32px #08080875,-7px -7px 25px #dcdcdc07,inset 1px 1px 0 #f2f2f224,inset -1px -1px 0 #0f0f0f70;backdrop-filter:blur(26px) saturate(125%);-webkit-backdrop-filter:blur(26px) saturate(125%)}
article::before{display:block;left:6%;right:6%;background:linear-gradient(90deg,transparent,#eeeeee65,transparent)}
article::after{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;background:radial-gradient(ellipse at 0 0,#efefef07,transparent 42%);z-index:-1}
.status,.tag{background:linear-gradient(145deg,#39393990,#1f1f1f90);border-color:#d4d4d41c;color:#cfcfcf;box-shadow:3px 3px 7px #0909094a,-2px -2px 6px #ebebeb07,inset 0 1px 0 #ffffff0c}
.success{background:#3b3b3b65;color:#d8d8d8;border-color:#bdbdbd2a}.partial{background:#3b3b3b60;color:#d3d3d3;border-color:#c8c8c829}.failed{background:#34343460;color:#c8c8c8;border-color:#b0b0b029}
.overview{color:#d5d5d5}
.metrics{background:#15151540;border:1px solid #d4d4d412;box-shadow:inset 5px 5px 12px #0909096b,inset -3px -3px 10px #d9d9d909,0 1px 0 #eaeaea0b;gap:18px;border-radius:18px}
.metrics b{color:#f1f1f1;text-shadow:0 1px 2px #0005}.metrics span,small{color:#afafaf}
.columns section{min-width:0}li::marker{color:#9b9b9b}a{color:#cdcdcd;text-decoration-color:#cdcdcd4a}a:hover{color:#f6f6f6;text-decoration-color:#eeeeee}a:focus-visible,summary:focus-visible{outline-color:#d2d2d2}
.muted{color:#adadad}details{border-color:#d9d9d91a}summary{color:#d5d5d5;padding:10px 14px;border-radius:11px;background:linear-gradient(140deg,#e5e5e508,#10101018);box-shadow:4px 4px 9px #0a0a0a40,-2px -2px 7px #e5e5e505,inset 0 1px 0 #efefef0b}summary::marker{color:#b9b9b9}
blockquote{background:#14141424;border-color:#cacaca5c;color:#cbcbcb;box-shadow:inset 2px 2px 7px #08080833}
aside{background:#21212170;border-color:#d4d4d412;box-shadow:inset 3px 3px 8px #0a0a0a48,inset -2px -2px 6px #e9e9e906;color:#c6c6c6}aside b{color:#d7d7d7}footer{color:#a8a8a8}
.success,.partial,.failed{background:linear-gradient(145deg,#30303090,#19191990);color:#d0d0d0;border-color:#ffffff20}
/* Frosted monochrome glass layered over soft ambient light. */
body{background:radial-gradient(ellipse at 5% 12%,#ffffff0d,transparent 42%),radial-gradient(ellipse at 95% 50%,#ffffff09,transparent 40%),linear-gradient(135deg,#111,#090909 55%,#151515);background-attachment:fixed}
body::before{background:linear-gradient(115deg,transparent 20%,#ffffff04 40%,transparent 55%,#ffffff03 78%,transparent)}
article{background:linear-gradient(125deg,#ffffff11,#ffffff05 48%,#ffffff0a);border-color:#ffffff29;backdrop-filter:blur(36px) saturate(100%);-webkit-backdrop-filter:blur(36px) saturate(100%);box-shadow:12px 16px 36px #0008,-5px -5px 20px #ffffff04,inset 1px 1px 0 #ffffff20,inset -1px -1px 0 #0005}
article::before{left:5%;right:5%;height:1px;background:linear-gradient(90deg,transparent,#ffffff85,transparent)}
article::after{background:linear-gradient(115deg,#ffffff06,transparent 28%,transparent 70%,#ffffff02);z-index:-1}
.brand{background:linear-gradient(135deg,#ffffff14,#ffffff05);border-color:#ffffff26;backdrop-filter:blur(24px);-webkit-backdrop-filter:blur(24px)}
.metrics{background:#00000022;border-color:#ffffff12;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);box-shadow:inset 5px 5px 13px #0007,inset -2px -2px 8px #ffffff06,0 1px 0 #ffffff0c}
summary{background:linear-gradient(135deg,#ffffff09,#ffffff03);border:1px solid #ffffff0c;box-shadow:4px 5px 12px #0005,inset 0 1px 0 #ffffff0a}
aside{background:#0000001c;border-color:#ffffff12;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);box-shadow:inset 3px 3px 9px #0005,inset -2px -2px 7px #ffffff04}
/* Fluid layout with narrow viewport gutters. */
header,main,footer{max-width:none;width:100%;margin:0;padding-left:clamp(14px,1.6vw,32px);padding-right:clamp(14px,1.6vw,32px)}
header{padding-top:clamp(32px,3vw,56px);padding-bottom:20px}
main{padding-top:20px}
h1{font-size:clamp(30px,3.2vw,60px);line-height:1.18;margin:24px 0 8px;color:#f5f1e9;text-wrap:wrap}
.headline-accent{color:#d4bea0;background:linear-gradient(110deg,#eee3d1,#c4a77f);background-clip:text;-webkit-background-clip:text;-webkit-text-fill-color:transparent}
@media print{.headline-accent{background:none;-webkit-text-fill-color:#182330;color:#182330}}
.lead{max-width:none;font-size:clamp(15px,1.05vw,18px)}
article{padding:clamp(22px,2.2vw,42px);margin-bottom:24px}
h2{font-size:clamp(25px,1.9vw,36px)}
.overview{max-width:none;font-size:clamp(16px,1.15vw,21px);line-height:1.75}
article>p:not(.overview),.columns li{font-size:clamp(15px,1vw,18px);line-height:1.75}
.metrics{gap:clamp(16px,2vw,36px);padding:clamp(20px,1.7vw,32px)}
.metrics b{font-size:clamp(24px,1.8vw,34px)}
.metrics span,small{font-size:clamp(11px,.75vw,13px)}
h3{font-size:clamp(11px,.8vw,14px);margin-top:30px}
.columns{grid-template-columns:repeat(2,minmax(0,1fr));gap:clamp(24px,4vw,76px)}
.runbar{font-size:clamp(12px,.85vw,14px)}
@media(max-width:650px){header,main,footer{padding:24px 16px}header{padding-top:36px}article{padding:22px;border-radius:20px}.metrics{grid-template-columns:1fr 1fr;padding:18px;gap:20px}.columns{grid-template-columns:1fr;gap:0}.card-head{align-items:flex-start}h2{font-size:24px}.overview{font-size:16px}.runbar{gap:12px 18px}h1{font-size:39px}}
/* Carry the heading's ivory and champagne palette through all report text. */
@media screen{
:root{color:#eee3d1}
body,article,section,p,li,details,.overview{color:#eee3d1}
h1,h2,.brand,.metrics b,strong,b{color:#f5f1e9}
h3,.eyebrow,.metrics span,small,.muted,.lead,.runbar,footer,blockquote,aside,aside b,summary,.status,.tag,.success,.partial,.failed{color:#d4bea0}
a{color:#e5cda9;text-decoration-color:#e5cda980}a:hover{color:#f5f1e9;text-decoration-color:#f5f1e9}
li::marker,summary::marker{color:#d4bea0}
a:focus-visible,summary:focus-visible{outline-color:#e5cda9}
}
/* Gentle movement and responsive feedback across the report. */
html{scroll-behavior:smooth;scroll-padding-top:24px}
article,.brand,.metrics,.metrics>div,summary,.status,.tag,aside,a{transition:transform .28s ease,box-shadow .28s ease,border-color .28s ease,background-color .28s ease,color .2s ease}
.metrics>div{border-radius:10px}
a{border-radius:3px}
summary:focus-visible{border-color:#d4bea060;box-shadow:0 0 0 3px #d4bea018}
@media(hover:hover) and (pointer:fine){
article:hover{transform:translateY(-3px);border-color:#d4bea054;box-shadow:12px 20px 42px #0009,-5px -5px 20px #ffffff05,inset 1px 1px 0 #eee3d12b,inset -1px -1px 0 #0005}
.brand:hover{transform:translateY(-2px);border-color:#d4bea060;box-shadow:0 8px 22px #0006,inset 0 1px 0 #eee3d126}
.metrics:hover{border-color:#d4bea030}
.metrics>div:hover{transform:translateY(-2px);background-color:#eee3d108;box-shadow:0 0 0 8px #eee3d108}
summary:hover{transform:translateY(-1px);background-color:#d4bea00c;border-color:#d4bea040;box-shadow:0 6px 16px #0005,inset 0 1px 0 #eee3d11a;color:#f5f1e9}
.status:hover,.tag:hover{border-color:#d4bea055;background-color:#d4bea015}
aside:hover{border-color:#d4bea030}
a:hover{background-color:#d4bea012}
}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}article,.brand,.metrics,.metrics>div,summary,.status,.tag,aside,a{transition:none;transform:none}}

@media print{:root{color:#182330;background:white;color-scheme:light}body{background:none}article{background:white;box-shadow:none;backdrop-filter:none;break-inside:avoid;border-color:#ccd4dc}h1,h2,h3,.overview,.metrics b,summary,.brand{color:#182330}a{color:#185b74}.metrics,aside{background:#f3f6f8}small,.muted,.lead,.metrics span,footer,.runbar{color:#435366}}
</style></head><body><header><div class="brand">◈ LEAD ATLAS</div>
<h1>Company research, <span class="headline-accent">grounded in evidence.</span></h1>
"""
    html += (
        "</header><main>"
        + "".join(cards)
        + "</main><footer>Confidence is an evidence/completeness heuristic, not a calibrated probability. "
        "Facts reflect the cited pages at retrieval time. API costs exclude unreported usage.</footer></body></html>"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
