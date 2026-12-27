"""Standalone, offline evidence dashboards. All repository-derived text is escaped."""
from __future__ import annotations

import html
import json
from typing import Any

from . import __version__

CSS = """
:root{color-scheme:dark;--bg:#0a121e;--panel:#111d2b;--line:#26384b;--ink:#e8f1fa;--muted:#9cb0c4;--accent:#6ee7d2;--match:#8be4ad;--changed:#ffb38a;--unknown:#e9d38e}
*{box-sizing:border-box}body{margin:0;font:15px/1.58 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:var(--bg);color:var(--ink)}
a{color:var(--accent);text-underline-offset:3px}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
header{border-bottom:1px solid var(--line);background:#0e1926}.shell{max-width:1240px;margin:auto;padding:0 32px}.nav{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;min-height:76px;padding-block:14px}
.brand{display:flex;align-items:center;gap:12px;font-size:20px;font-weight:780;letter-spacing:-.6px;color:var(--ink);text-decoration:none}.mark{display:grid;grid-template-columns:repeat(3,5px);gap:4px;align-items:center;padding:10px 9px;border:1px solid #44756f;border-radius:11px;background:#14332f;min-height:38px}.mark i{display:block;width:5px;height:18px;border-radius:4px;background:#6ee7d2}.mark i:nth-child(2){height:28px}.mark i:nth-child(3){height:10px}
nav{display:flex;align-items:center;gap:18px;flex-wrap:wrap}nav a{color:var(--muted);font-size:13px;font-weight:650;text-decoration:none}nav a:hover{color:var(--accent)}
main{padding:38px 0 50px}.kicker{font:700 11px/1.4 ui-monospace,monospace;letter-spacing:1.4px;color:var(--accent);text-transform:uppercase}
h1{font-size:clamp(33px,4.3vw,56px);line-height:1.06;margin:10px 0 13px;letter-spacing:-2px;max-width:900px}h2{font-size:20px;line-height:1.3;margin:0 0 10px;letter-spacing:-.4px}h3{font-size:16px;margin:0 0 6px}
.lead{max-width:800px;font-size:16px;color:var(--muted);margin:0 0 20px}.hero{display:flex;align-items:flex-start;justify-content:space-between;gap:22px;flex-wrap:wrap}.actions{display:flex;gap:9px;align-items:center;flex-wrap:wrap}.btn,button{border:1px solid #40556a;border-radius:8px;background:#1b2c3d;color:var(--ink);font:650 13px system-ui;padding:10px 15px;cursor:pointer;text-decoration:none}.btn:hover,button:hover{background:#263e50}
.btn.primary{background:var(--accent);color:#071d19;border-color:var(--accent)}.meta{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0 25px}.meta>div{flex:1 1 270px;padding:13px 16px;background:#0d1926;border-left:3px solid #3e746f;border-radius:6px}.muted,label,small{color:var(--muted)}.meta strong{display:block;font-size:11px;letter-spacing:.6px;text-transform:uppercase;color:var(--muted);margin-bottom:5px}
code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px;overflow-wrap:anywhere}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;margin:0 0 23px}.metric{border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:17px 18px}.metric strong{display:block;font-size:34px;line-height:1.15;letter-spacing:-1.5px;font-variant-numeric:tabular-nums}.metric span{font-size:12px;color:var(--muted);font-weight:650}.metric.match strong{color:var(--match)}.metric.changed strong{color:var(--changed)}.metric.unknown strong{color:var(--unknown)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;margin:18px 0;padding:24px}.panel-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}.panel p{margin:6px 0 16px}.legend{display:flex;flex-wrap:wrap;gap:10px;margin:15px 0}.pill{display:inline-flex;gap:6px;align-items:center;white-space:nowrap;border-radius:6px;padding:4px 8px;background:#253748;color:#d7e3ef;font:700 11px/1.3 system-ui;text-transform:capitalize}.pill.match{background:#193b32;color:var(--match)}.pill.changed{background:#452f2d;color:var(--changed)}.pill.unknown{background:#423b24;color:var(--unknown)}.pill.added{background:#193b32;color:var(--match)}.pill.removed,.pill.ast_changed{background:#452f2d;color:var(--changed)}
.matrix-scroll,.table-scroll{overflow:auto;border:1px solid var(--line);border-radius:9px}.matrix{width:100%;border-collapse:collapse;font-size:13px}.matrix th{font-weight:600;text-align:left;padding:11px 12px;color:var(--muted);background:#152333;min-width:89px}.matrix td{padding:11px 12px;border-top:1px solid var(--line);vertical-align:top}.matrix th:first-child{min-width:205px}.matrix tbody tr:hover{background:#182739}.matrix .cell{text-align:center;white-space:nowrap}.matrix .cell .pill{display:inline-block;min-width:44px;text-align:center}.matrix th.cell{text-align:center}.matrix .cell code{font-size:11px}.probe-name{display:block;font-weight:700;font-size:13px;text-decoration:none;color:var(--ink)}.probe-path{display:block;color:var(--muted);font-size:11px;overflow-wrap:anywhere;margin-top:3px}
.controls{display:flex;align-items:end;gap:12px;flex-wrap:wrap;margin:15px 0 17px}.controls label{font-size:12px;font-weight:650;display:grid;gap:5px}.controls label:first-child{flex:1 1 220px}.controls input,.controls select{appearance:auto;background:#0d1926;color:var(--ink);border:1px solid #40556a;border-radius:7px;padding:10px 12px;font:14px system-ui;min-width:0}.controls select{max-width:100%}.controls output{font-size:13px;color:var(--muted);margin-left:auto}
details.record{border:1px solid var(--line);border-radius:10px;margin:10px 0;background:#0d1926}summary{cursor:pointer;padding:13px 15px;list-style:none;display:flex;align-items:center;gap:10px;flex-wrap:wrap}summary::-webkit-details-marker{display:none}summary:before{content:"+";color:var(--accent);font-weight:800}details[open]>summary:before{content:"−"}summary .name{font-weight:750;overflow-wrap:anywhere}summary .states{margin-left:auto;display:flex;gap:5px;flex-wrap:wrap}.record-body{padding:0 16px 17px}.evidence{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin:12px 0}.evidence>div{border:1px solid var(--line);padding:12px 14px;border-radius:8px;background:#101f2e;min-width:0}.evidence strong{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.5px;margin-bottom:5px}
.value{overflow-wrap:anywhere;white-space:pre-wrap;display:block;color:var(--ink)}.compact{font-size:12px}.notice{border-left:3px solid var(--unknown);background:#26251c;border-radius:8px;padding:15px 19px;margin:21px 0;color:#e9e0c3}.notice strong{color:var(--unknown)}
footer{border-top:1px solid var(--line);padding:24px 0;color:var(--muted);font-size:12px}.footer-row{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
[hidden]{display:none!important}.empty{color:var(--muted);padding:15px;text-align:center}.skip{position:absolute;left:-9999px}.skip:focus{left:12px;top:8px;background:#fff;color:#000;padding:12px;z-index:20}
@media(max-width:650px){.shell{padding-inline:15px}.nav{gap:12px;min-height:65px}.brand{font-size:18px}nav{gap:12px}nav a{font-size:12px}main{padding-top:25px}.panel{padding:15px}.cards{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.metric{padding:13px}.metric strong{font-size:29px}.evidence{grid-template-columns:minmax(0,1fr)}.meta>div{flex-basis:100%}.controls output{margin-left:0}.matrix td,.matrix th{padding:9px}.actions{width:100%}}
@media print{*{color:#111!important;background:white!important;box-shadow:none!important}.shell{max-width:none;padding:0}.controls,.actions,nav,.skip{display:none}.panel,.metric,.meta>div{border:1px solid #bbb;break-inside:avoid}.matrix-scroll,.table-scroll{overflow:visible}.record{break-inside:avoid}.matrix td,.matrix th{font-size:10px;padding:4px}.notice{border-color:#555}.cards{grid-template-columns:repeat(4,1fr)}}
"""

JS = """
(() => {
  const search = document.getElementById('search');
  const filter = document.getElementById('verdict');
  const rows = Array.from(document.querySelectorAll('[data-record]'));
  const count = document.getElementById('visible-count');
  const empty = document.getElementById('empty');
  function apply() {
    const query = search ? search.value.trim().toLowerCase() : '';
    const status = filter ? filter.value : 'all';
    let shown = 0;
    rows.forEach(row => {
      const matches = (status === 'all' || (row.dataset.status || '').split(' ').includes(status))
        && (!query || row.textContent.toLowerCase().includes(query));
      row.hidden = !matches;
      if (matches) shown++;
    });
    if(count) count.textContent = shown + ' of ' + rows.length + ' displayed';
    if(empty) empty.hidden = shown !== 0;
  }
  if(search) search.addEventListener('input', apply);
  if(filter) filter.addEventListener('change', apply);
  document.getElementById('reset')?.addEventListener('click', () => {
    if(search) search.value = ''; if(filter) filter.value = 'all'; apply();
  });
  let printState = [];
  window.addEventListener('beforeprint', () => {
    printState = Array.from(document.querySelectorAll('details[data-record]')).map(record => [record, record.open]);
    printState.forEach(([record]) => { if(!record.hidden) record.open = true; });
  });
  window.addEventListener('afterprint', () => { printState.forEach(([record, wasOpen]) => {record.open = wasOpen;}); printState = []; });
  document.getElementById('print')?.addEventListener('click', () => window.print());
  document.querySelectorAll('a[data-open]').forEach(link => link.addEventListener('click', () => {
    const id = link.getAttribute('href').slice(1);
    const detail = document.getElementById(id);
    if(detail) {
      if(search) search.value = ''; if(filter) filter.value = 'all'; apply();
      detail.open = true;
    }
  }));
  apply();
})();
"""

REPO = "https://github.com/mohammed-shanooj/genomeflux"
LABELS = {"match": "Match", "changed": "Changed", "unknown": "Unknown",
          "added": "Added", "removed": "Removed", "ast_changed": "AST changed"}


def esc(value: Any) -> str:
    # A Git filename may contain undecodable bytes represented by surrogates.
    return html.escape(str(value).encode("utf-8", "backslashreplace").decode("utf-8"), quote=True)


def json_value(value: Any) -> str:
    return esc(json.dumps(value, ensure_ascii=True, separators=(", ", ": "), allow_nan=False))


def pill(status: str) -> str:
    css = status if status in LABELS else ""
    return f'<span class="pill {css}">{esc(LABELS.get(status, status))}</span>'


def code(value: Any) -> str:
    return f'<code>{esc(value if value is not None else "—")}</code>'


def metric(value: int, label: str, status: str = "") -> str:
    return f'<div class="metric {status}"><strong>{value}</strong><span>{esc(label)}</span></div>'


def meta(label: str, value: str) -> str:
    return f'<div><strong>{esc(label)}</strong>{code(value)}</div>'


def outcome(obs: dict[str, Any]) -> str:
    item = obs["outcome"]
    if item["status"] == "returned":
        body = f'Return <code class="value">{json_value(item["value"])}</code>'
        body += f'<small>Typed value: <code>{json_value(item["typed_value"])}</code></small>'
    elif item["status"] == "raised":
        body = f'Raises {code(item["exception"])}'
    else:
        body = f'{esc(item["status"])} · {esc(item.get("detail", ""))}'
    if item.get("fingerprint"):
        body += f'<br><small>SHA-256: {code(item["fingerprint"])}</small>'
    if obs.get("blob"):
        body += f'<br><small>Git blob: {code(obs["blob"])}</small>'
    return body


def probe_input(probe: dict[str, Any]) -> str:
    return (
        f'<div class="probe-path">{esc(probe["path"])} · {esc(probe["function"])}</div>'
        f'<p class="compact muted">Input: <code>{json_value({"args": probe["args"], "kwargs": probe["kwargs"]})}</code></p>'
    )


def controls(total: int, verdicts: bool = True) -> str:
    choice = ('<label>Verdict<select id="verdict"><option value="all">All verdicts</option>'
              '<option value="changed">Changed</option><option value="unknown">Unknown</option>'
              '<option value="match">Match</option></select></label>') if verdicts else ""
    return ('<div class="controls"><label>Search evidence<input id="search" type="search" '
            'placeholder="Probe, symbol, commit or result"></label>' + choice +
            '<button id="reset" type="button">Reset</button>'
            f'<output id="visible-count" aria-live="polite">{total} of {total} displayed</output></div>')


def record(index: int, name: str, statuses: list[str], body: str, opened: bool = False) -> str:
    return (f'<details class="record" id="probe-{index}" data-record data-status="{esc(" ".join(statuses))}"'
            f'{" open" if opened else ""}><summary><span class="name">{esc(name)}</span>'
            f'<span class="states">{"".join(pill(s) for s in statuses)}</span></summary>'
            f'<div class="record-body">{body}</div></details>')


def genome_panel(left: dict[str, Any], right: dict[str, Any], suite: str) -> str:
    return ('<section class="panel"><h2>Behavioral fingerprints</h2>'
            f'<p class="muted compact">Probe suite SHA-256: {code(suite)}</p><div class="evidence">' +
            ''.join(f'<div><strong>{label} · {g["known"]}/{g["total"]} known</strong>'
                    f'{code(g["fingerprint"] or "Incomplete — no fingerprint")}</div>'
                    for label, g in (("Baseline", left), ("Target", right))) + '</div></section>')


def render_compare(data: dict[str, Any]) -> str:
    summary = data["summary"]
    cards = '<div class="cards">' + metric(sum(summary.values()), "Probes") + ''.join(
        metric(summary[s], LABELS[s], s) for s in ("match", "changed", "unknown")) + '</div>'
    rows = []
    ordered = sorted(enumerate(data["cases"]), key=lambda pair: {"changed":0,"unknown":1,"match":2}[pair[1]["relation"]])
    for index, case in ordered:
        p = case["probe"]
        body = probe_input(p) + '<div class="evidence">' + ''.join(
            f'<div><strong>{label}</strong>{outcome(case[key])}</div>'
            for label, key in (("Baseline", "before"), ("Target", "after"))) + '</div>'
        rows.append(record(index, p["id"], [case["relation"]], body, opened=case["relation"] != "match"))
    structure = data["structure"]
    static = '<section class="panel"><h2>Structural changes</h2>'
    if structure is None:
        static += '<p class="muted">Skipped by request.</p>'
    else:
        static += f'<p class="muted">{structure["matched"]} matching AST fingerprints. Structural evidence is distinct from probe behavior.</p>'
        static += '<div class="table-scroll"><table class="matrix"><thead><tr><th>Symbol</th><th>Status</th><th>Before / after</th></tr></thead><tbody>'
        for item in structure["changes"]:
            static += f'<tr><td>{code(item["symbol"])}</td><td>{pill(item["status"])}</td><td>{code(item["before"])}<br>{code(item["after"])}</td></tr>'
        static += '</tbody></table></div>' if structure["changes"] else '</tbody></table></div><p>No observed structural changes.</p>'
        if structure["skipped_paths"]:
            static += '<p class="muted">Static analysis unavailable: ' + ', '.join(code(p) for p in structure["skipped_paths"]) + '</p>'
    static += '</section>'
    return (cards + '<section class="panel"><div class="panel-head"><h2>Probe comparison</h2>'
            '<span class="muted compact">Expand any probe for evidence</span></div>'
            + controls(len(rows)) + ''.join(rows) + '<p class="empty" id="empty" hidden>No matching probes.</p></section>'
            + genome_panel(data["baseline_genome"], data["target_genome"], data["probe_suite_fingerprint"]) + static)


def render_timeline(data: dict[str, Any], demo: bool) -> str:
    summ = data["summary"]
    cards = '<div class="cards">' + metric(summ["commits"], "Commits examined") + metric(summ["probes"], "Probes") + metric(summ["probes_with_changes"], "Probes with changes", "changed") + metric(summ["unknown_observations"], "Unknown observations", "unknown") + '</div>'
    commits = [g["commit"] for g in data["genomes"]]
    heads = ''.join(f'<th scope="col" class="cell" title="{esc(c)}">{f"v{i+1}" if demo else i+1}<br><code>{esc(c[:8])}</code></th>' for i,c in enumerate(commits))
    matrix = '<section class="panel"><div class="panel-head"><h2>Behavior across commits</h2><span class="muted compact">Oldest → newest · compared with baseline</span></div>'
    matrix += '<div class="legend">' + ''.join(pill(s) for s in ("match", "changed", "unknown")) + '</div><div class="matrix-scroll"><table class="matrix"><thead><tr><th scope="col">Probe</th>'+heads+'</tr></thead><tbody>'
    rows = []
    for idx, track in enumerate(data["tracks"]):
        p = track["probe"]
        obs = track["observations"]
        statuses = [s for s in ("changed", "unknown", "match") if any(o["relation"] == s for o in obs)]
        matrix += f'<tr><th scope="row"><a data-open class="probe-name" href="#probe-{idx}">{esc(p["id"])}</a><span class="probe-path">{esc(p["function"])}</span></th>'
        for o in obs:
            matrix += f'<td class="cell">{pill(o["relation"])}</td>'
        matrix += '</tr>'
        body = probe_input(p) + '<div class="evidence">'
        body += meta("First observed change", track["first_observed_change"] or "Not observed")
        body += meta("First observed restoration", track["first_observed_restoration"] or "Not observed")
        body += meta("Uncertainty before change or end", "Yes" if track["unknown_before_change_or_end"] else "No") + '</div>'
        body += '<div class="table-scroll"><table class="matrix"><thead><tr><th>Commit</th><th>Baseline verdict</th><th>Previous transition</th><th>Observation</th></tr></thead><tbody>'
        for o in obs:
            body += f'<tr><td>{code(o["commit"])}</td><td>{pill(o["relation"])}</td><td>{pill(o["transition_from_previous"])}</td><td>{outcome(o)}</td></tr>'
        body += '</tbody></table></div>'
        rows.append(record(idx, p["id"], statuses, body, opened="changed" in statuses))
    matrix += '</tbody></table></div></section>'
    fingerprints = '<section class="panel"><h2>Fingerprint history</h2><p class="compact muted">Probe suite SHA-256: '+code(data["probe_suite_fingerprint"])+'</p><div class="table-scroll"><table class="matrix"><thead><tr><th>Commit</th><th>Known probes</th><th>Genome SHA-256</th></tr></thead><tbody>'
    for g in data["genomes"]:
        fingerprints += f'<tr><td>{code(g["commit"])}</td><td>{g["known"]}/{g["total"]}</td><td>{code(g["fingerprint"] or "Incomplete")}</td></tr>'
    fingerprints += '</tbody></table></div></section>'
    return cards+matrix+'<section class="panel"><h2>Investigate evidence</h2>'+controls(len(rows))+''.join(rows)+'<p id="empty" class="empty" hidden>No matching probes.</p></section>'+fingerprints


def render_scan(data: dict[str, Any]) -> str:
    cards = '<div class="cards">'+metric(data["files"],"Python files")+metric(len(data["symbols"]),"Indexed symbols")+metric(len(data["skipped"]),"Skipped files","unknown")+'</div>'
    rows = []
    for s in data["symbols"]:
        rows.append(f'<tr data-record><td>{code(s["symbol"])}<span class="probe-path">Line {s["line"]}</span></td><td>{code(s["fingerprint"])}</td><td>{code(", ".join(s["direct_calls"]) or "—")}</td></tr>')
    skipped = ''
    if data["skipped"]:
        skipped = '<section class="panel"><h2>Skipped files</h2>' + ''.join(f'<p>{code(s["path"])} — {esc(s["reason"])}</p>' for s in data["skipped"]) + '</section>'
    return cards+'<section class="panel"><h2>Structural inventory</h2>'+controls(len(rows),False)+'<div class="table-scroll"><table class="matrix"><thead><tr><th>Symbol</th><th>AST SHA-256</th><th>Direct call sites</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div><p id="empty" class="empty" hidden>No matching symbols.</p></section>'+skipped


def html_report(data: dict[str, Any], *, demo: bool = False) -> str:
    """Render report-v1 data without external resources or injecting executable input."""
    command = data["command"]
    titles = {"scan": ("Structural inventory", "Explore normalized Python AST fingerprints and direct call sites."),
              "compare": ("Compare code behavior", "Find concrete changes using identical reproducible input probes."),
              "timeline": ("Trace behavior through time", "Follow a fixed set of inputs across Git commits and see when behavior changes or returns.")}
    title, lead = titles[command]
    nav = f'<a href="{REPO}">GitHub</a><a href="{REPO}/blob/main/docs/cli.md">CLI reference</a>'
    if demo:
        nav = '<a href="index.html">Timeline</a><a href="demo-compare.html">Compare</a><a href="demo-scan.html">Scan</a>'+nav
        lead = "Interactive example generated from GenomeFlux’s synthetic five-commit shipping-rule history. "+lead
    page_meta = meta("Git commit",data["commit"]) if command=="scan" else meta("Baseline commit",data["baseline"])+meta("Target commit",data["target"])
    body = {"compare": lambda: render_compare(data), "timeline": lambda: render_timeline(data, demo), "scan": lambda: render_scan(data)}[command]()
    caveat = "Structural hashes describe syntax, not behavior." if command=="scan" else "Matches apply only to supplied probes within the supported model. Unknown observations are gaps in evidence, not passes. Reports contain input values and outcomes: review before sharing."
    demo_link = f'<a class="btn primary" href="{REPO}#quick-start">Get started</a>' if demo else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="description" content="GenomeFlux offline evidence report — {esc(title)}">
<title>GenomeFlux · {esc(title)}</title><style>{CSS}</style></head>
<body><a class="skip" href="#main">Skip to content</a><header><div class="shell nav"><a class="brand" href="{REPO}"><span class="mark" aria-hidden="true"><i></i><i></i><i></i></span>GenomeFlux</a><nav aria-label="Project navigation">{nav}</nav></div></header>
<div class="shell"><main id="main"><div class="hero"><div><div class="kicker">{'Interactive demo / ' if demo else 'Evidence report / '}{esc(command)} · v{esc(__version__)}</div><h1>{esc(title)}</h1><p class="lead">{esc(lead)}</p></div><div class="actions">{demo_link}<button id="print" type="button">Print / PDF</button></div></div>
<div class="meta">{page_meta}</div>{body}<div class="notice"><strong>Interpretation</strong><br>{esc(caveat)}</div></main></div>
<footer><div class="shell footer-row"><span>GenomeFlux v{esc(__version__)} · Manifest Studios LTZ · MIT</span><span>{esc(data["schema"])} · Offline report · <a href="{REPO}/blob/main/SECURITY.md">Security</a></span></div></footer><script>{JS}</script></body></html>"""
