/* Risk Assessment – consolidated report builder (preview, CSV export, print). */
(function () {
  "use strict";
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  // Date ranges come from the server (built from today's date and the data): {key, label, start, end}.
  // start/end are "YYYY-MM-DD" ("" = open-ended; end is not included), so plain text comparison works.
  const range = (p, ctx) => ctx.ranges.find(x => x.key === p.range) || ctx.ranges[0];
  const inRange = (d, rg) => (!rg.start || d >= rg.start) && (!rg.end || d < rg.end);
  const TYPES = {
    summary: { name: "Incident summary", head: "Illustrative municipal comparison" },
    risk: { name: "Risk by municipality", head: "Incidents and risk level by municipality" },
    type: { name: "Incidents by type", head: "Incidents by type" },
    trend: { name: "Monthly trend", head: "Incidents per month" },
  };
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function filter(records, p, ctx) {
    const rg = range(p, ctx);
    return records.filter(r => inRange(r.d, rg) && (p.muni === "all" || r.m === p.muni));
  }

  function build(records, p, ctx) {
    const rows0 = filter(records, p, ctx), counts = new Map();
    const key = { summary: r => r.m, risk: r => r.m, type: r => r.ty, trend: r => r.d.slice(0, 7) }[p.type];   // trend: "YYYY-MM"
    rows0.forEach(r => counts.set(key(r), (counts.get(key(r)) || 0) + 1));
    const monthLabel = k => `${MONTHS[+k.slice(5, 7) - 1]} ${k.slice(0, 4)}`;
    let rows = [...counts].map(([k, v]) => p.type === "trend" ? { sort: k, label: monthLabel(k), value: v } : { label: k, value: v });
    rows.sort(p.type === "trend" ? (a, b) => a.sort.localeCompare(b.sort) : (a, b) => b.value - a.value || a.label.localeCompare(b.label));
    if (p.type === "risk") rows.forEach(r => { r.risk = ctx.riskOf[r.label]; r.action = ctx.actionOf[r.label]; });
    return {
      title: TYPES[p.type].name, head: TYPES[p.type].head,
      subtitle: `${range(p, ctx).label}. Filter: ${p.muni === "all" ? "All municipalities" : p.muni}. Academic feasibility study.`,
      total: rows0.length, municipalities: new Set(rows0.map(r => r.m)).size,
      open: rows0.filter(r => r.s === "Open").length, rows, records: rows0,
    };
  }

  const cell = v => { v = String(v); return /[",\r\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  function toCSV(rep, p, generated, ctx) {
    const lines = ["Bureau of Fire Protection - Camarines Sur", "DEMONSTRATION DATA - NOT OFFICIAL BFP RECORDS",
      `Report type,${cell(rep.title)}`, `Date range,${cell(range(p, ctx).label)}`,
      `Municipality,${cell(p.muni === "all" ? "All municipalities" : p.muni)}`, `Records,${rep.total}`,
      `Generated,${generated}`, "", "ID,Date,Time,Municipality,Incident type,Severity,Status"];
    rep.records.forEach(r => lines.push([r.id, r.d, r.t, r.m, r.ty, r.r, r.s].map(cell).join(",")));
    return lines.join("\r\n");
  }

  function init() {
    const $ = id => document.getElementById(id), ctx = JSON.parse($("risk-data").textContent);
    const read = () => ({ type: $("rType").value, range: $("rRange").value, muni: $("rMuni").value });
    const COLORS = { High: "#B94352", Medium: "#A87614", Low: "#2D7D4F" };
    function render() {
      const p = read(), rep = build(ctx.records, p, ctx), max = Math.max(1, ...rep.rows.map(r => r.value));
      $("rTitle").textContent = rep.title; $("rSub").textContent = rep.subtitle; $("rHead").textContent = rep.head;
      $("kTotal").textContent = rep.total; $("kMunis").textContent = rep.municipalities; $("kOpen").textContent = rep.open;
      $("rRows").innerHTML = rep.rows.map(r => {
        const lvl = r.risk ? r.risk.split(" ")[0] : "";
        return `<div class="cmp-row ${r.risk ? "has-risk" : ""}"><span>${esc(r.label)}</span>
          <div class="cmp-track"><i style="width:${Math.round(r.value / max * 100)}%;background:${lvl ? COLORS[lvl] : "#2F4A7A"}"></i></div>
          <b>${r.value} incidents</b>${r.risk ? `<em><span class="pill pill-${lvl.toLowerCase()}">${esc(r.risk)}</span> ${esc(r.action)}</em>` : ""}</div>`;
      }).join("") || '<p class="empty">No records match these parameters.</p>';
      $("rExport").disabled = rep.total === 0;
    }
    ["rType", "rRange", "rMuni"].forEach(id => $(id).addEventListener("change", render));
    $("rPrint").addEventListener("click", () => window.print());
    $("rExport").addEventListener("click", () => {
      const p = read(), rep = build(ctx.records, p, ctx);
      const blob = new Blob(["\ufeff" + toCSV(rep, p, new Date().toISOString().slice(0, 10), ctx)], { type: "text/csv;charset=utf-8" });
      const a = document.createElement("a"), slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, "-");
      a.href = URL.createObjectURL(blob); a.download = `bfp-camsur-${slug(rep.title)}-${p.range}.csv`;
      document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
    render();
  }

  if (typeof document !== "undefined" && document.getElementById("risk-data")) init();
  if (typeof module !== "undefined") module.exports = { build, toCSV, filter, inRange };
})();
