// Original evidence, the separate training continuation and personal notes
// are kept in distinct views. A custom shift never receives demo decisions.
let reviewMode = worked ? "findings" : "playbooks";
let drillFilter = "";
let baseline = 0;
function renderReview() {
  const options = [
    ...(worked
      ? [
          ["findings", "Findings"],
          ["drill", "What-if drill"],
        ]
      : []),
    ["compare", "Compare shifts"],
    ["playbooks", "Playbooks"],
    ["notes", "My notes"],
  ];
  const sections = {
    findings: findingsPanel,
    drill: drillPanel,
    compare: comparePanel,
    playbooks: playbookPanel,
    notes: notePanel,
  };
  return (
    intro(
      "Incident review",
      `${icon("book")} ${worked ? "Worked investigation and response practice" : "Response practice and local decisions"}`,
      `<button class="btn" data-nav="cases">Back to cases ${icon("arrow")}</button>`,
    ) +
    `<section class="card review"><div class="reviewtabs" role="group" aria-label="Review sections">${options.map(([id, text]) => `<button data-review="${id}" aria-pressed="${reviewMode === id}">${text}</button>`).join("")}</div>
   <div class="reviewcontent">${sections[reviewMode]()}</div></section>`
  );
}

function findingsPanel() {
  return `<div class="reviewintro"><div class="eyebrow">Original shift · Worked assessment</div>
  <h2>Escalate the export for verification</h2>
  <p>The sign-in succeeded. We cannot tell whether MFA was completed, whether the owner approved the activity or what the export contained. The 12.8 MB response alone cannot establish data loss.</p></div>
  <div class="findinggrid">${cases
    .map((c) => {
      const n = worked[c.id];
      return `<article><div class="row">${badge(c.severity)}<span class="mono">${c.id}</span></div>
    <h3>${titles[c.rule]}</h3><strong>${esc(labels[n.action])} · ${esc(n.owner)}</strong>
    <p>${esc(n.fact)}</p><p>${esc(n.check)}</p>
    <div class="proof">${n.ids.map((id) => `<button data-field="id" data-find="${esc(id)}">${esc(id)}</button>`).join("")}</div>
    <button class="link" data-case="${c.id}">Inspect case ${icon("arrow")}</button></article>`;
    })
    .join("")}</div>
  <div class="hint">${icon("bulb", 18)}<span>This assessment leaves your personal decisions unchanged. The what-if drill uses newly written fictional records to explore a possible outcome.</span></div>`;
}

function drillPanel() {
  const { links, scope, mfa, manifest, action } = tabletop;
  const list = links.filter(
    (e) => !drillFilter || e.request === drillFilter || "Session " + e.session === drillFilter,
  );
  return `<div class="reviewintro"><div class="eyebrow amber">Fictional continuation · Additional scenario</div>
   <h2>What if the owner disputed the export?</h2><p>${esc(scope)}</p></div>
   <div class="findinggrid followup">
   <article><h3>Sign-in verification</h3><strong>${esc(mfa.result)} · ${esc(mfa.request)}</strong>
   <p>${esc(mfa.owner)} A completed challenge alone does not prove that the owner intended the export.</p></article>
   <article><h3>Export manifest</h3><strong>${esc(manifest.name)} · ${count(manifest.rows)} rows · ${mb(manifest.bytes)}</strong>
   <p>Fields include ${manifest.columns.map(esc).join(", ")}. ${esc(manifest.approval)}.</p></article></div>
   <div class="row drilltitle"><h3>Follow a session or request</h3><button class="link" data-drill="">Show all ${links.length} records</button></div>
   <div class="filtersmall">${["Session A", "Session B", ...new Set(links.map((r) => r.request))].map((v) => `<button data-drill="${esc(v)}" aria-pressed="${drillFilter === v}">${esc(v)}</button>`).join("")}</div>
   <div class="tablewrap"><table><thead><tr><th>UTC</th><th>Event</th><th>Device / session</th><th>Request</th><th>Service</th><th>Fictional record</th></tr></thead>
   <tbody>${list
     .map(
       (
         e,
       ) => `<tr><td>${t(byId.get(e.id).ts)}</td><td>${esc(e.id)}</td><td>${esc(e.device)} / ${esc(e.session)}</td>
    <td>${esc(e.request)}</td><td>${esc(e.service)}</td><td class="longcell">${esc(e.note)}</td></tr>`,
     )
     .join("")}</tbody></table></div>
    <div class="hint">${icon("shield", 18)}<span>${esc(action)}</span></div>`;
}
function playbookPanel() {
  const steps = {
    verify: "Preserve and verify",
    escalate: "Escalation criteria",
    contain: "Simulated containment",
    recover: "Rollback and recovery",
    close: "Closure criteria",
  };
  return `<div class="reviewintro"><div class="eyebrow">Tabletop response only</div>
   <h2>Response playbooks</h2><p>Each action is a rehearsal. No instructions are sent to an account or service.</p></div>
   <div class="days">${playbooks
     .map(
       (b, i) => `<details ${!i ? "open" : ""}>
    <summary><span class="dayno">0${i + 1}</span><strong>${esc(b.title)}</strong><span></span>${icon("down")}</summary>
    <div class="daybody"><h3>Decision owner and contacts</h3><p>${esc(b.lead)}</p>${Object.entries(
      steps,
    )
      .map(([k, v]) => `<h3>${v}</h3><p>${esc(b[k])}</p>`)
      .join("")}</div></details>`,
     )
     .join("")}</div>`;
}
function comparePanel() {
  const r = shiftMetrics[baseline],
    current = shiftMetrics.at(-1);
  return `<div class="reviewintro"><div class="eyebrow">Independent training shifts</div>
    <h2>Compare the loaded shift with a reference</h2>
    <p>Counts cover each full file. Different time spans and workloads can change totals. The comparison uses no answer labels.</p></div>
    <div class="filtersmall">${shiftMetrics
      .slice(0, -1)
      .map(
        (v, i) =>
          `<button data-baseline="${i}" aria-pressed="${i === baseline}">${esc(v.day)}</button>`,
      )
      .join("")}</div>
    <div class="tablewrap"><table class="metrics"><thead><tr><th>Measure</th><th>${esc(r.day)} reference</th><th>${esc(current.day)} loaded</th><th>Change</th></tr></thead>
    <tbody>${Object.keys(r.stats)
      .map((k) => {
        const a = r.stats[k],
          b = current.stats[k];
        return `<tr><td>${esc(k)}</td><td>${count(a)}</td><td>${count(b)}</td><td>${b > a ? "+" : ""}${count(b - a)}</td></tr>`;
      })
      .join("")}</tbody></table></div>`;
}
function notePanel() {
  const decided = cases.filter((c) => notes[c.id]);
  return `<div class="reviewintro"><div class="eyebrow">Exercise ${version}</div><h2>${decided.length} of ${cases.length} decisions recorded</h2>
   <p>Your notes are separate from the sample findings. A backup includes notes and next checks. The redacted file contains only case IDs and decisions.</p></div>
   <div class="buttons noteactions">
     <button class="btn" data-transfer="backup">${icon("export")}Back up notes</button>
     <button class="btn" data-transfer="redact">${icon("shield")}Redacted summary</button>
     <button class="btn" data-transfer="load">Restore backup</button>
     <input id="restore-file" type="file" accept=".json,application/json" hidden>
     <button class="btn" data-transfer="clear" ${!decided.length ? "disabled" : ""}>Clear this exercise</button>
   </div>
   <p class="muted">Restore adds missing decisions only. Keep a backup before clearing the browser. Files already downloaded are unaffected.</p>
   ${
     decided.length
       ? `<div class="findinggrid">${decided
           .map(
             (c) => `<article><strong>${labels[notes[c.id].action]} · ${c.id}</strong>
    <h3>${titles[c.rule]}</h3><p>${esc(notes[c.id].fact)}</p><p>${esc(notes[c.id].check)}</p><button class="link" data-case="${c.id}">Open case ${icon("arrow")}</button></article>`,
           )
           .join("")}</div>`
       : '<button class="btn" data-nav="cases">Review a case</button>'
   }`;
}
function refreshReview() {
  workspace.innerHTML = renderReview();
}
function snapshot(redact) {
  const out = Object.create(null);
  for (const c of cases) {
    const n = notes[c.id];
    if (!n) continue;
    out[c.id] = redact
      ? n.action
      : { action: n.action, fact: n.fact, check: n.check, saved: n.saved };
  }
  return redact ? { decisions: out } : { version, notes: out };
}
function transfer(action) {
  if (action === "load") return $("#restore-file").click();
  if (action === "clear") {
    showDialog(
      "Clear this exercise?",
      `<p>This removes the decisions saved for this shift in this browser. You can restore them only from a backup.</p>
     <div class="actions"><button class="btn" data-act="dismiss">Cancel</button><button class="btn" data-transfer="confirmed">Clear my notes</button></div>`,
    );
    return;
  }
  if (action === "confirmed") {
    try {
      localStorage.removeItem(noteKey);
    } catch {
      if (persistent) {
        toast("Browser storage is unavailable.");
        return;
      }
    }
    notes = Object.create(null);
    filter = "all";
    dialog.close();
    refreshReview();
    toast("Notes cleared for this shift.");
    return;
  }
  const redact = action === "redact";
  const file = new Blob([JSON.stringify(snapshot(redact), null, 2) + "\n"], {
    type: "application/json",
  });
  if (file.size > 4194304 && !redact) {
    toast("Backup exceeds the 4 MiB transfer limit.");
    return;
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(file);
  a.download = `Nightwatch-${redact ? "summary" : "notes"}-${version}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
async function restoreBackup(file) {
  if (!file) return;
  try {
    if (file.size > 4194304) throw Error();
    const b = JSON.parse(await file.text());
    if (
      !b ||
      b.version !== version ||
      Object.keys(b).sort().join(",") !== "notes,version" ||
      !b.notes ||
      typeof b.notes !== "object" ||
      Array.isArray(b.notes)
    )
      throw Error();
    const ids = new Set(cases.map((c) => c.id));
    const additions = Object.create(null);
    for (const [id, n] of Object.entries(b.notes)) {
      if (
        !ids.has(id) ||
        !n ||
        Object.keys(n).sort().join(",") !== "action,check,fact,saved" ||
        typeof n.action !== "string" ||
        !Object.hasOwn(labels, n.action) ||
        ![n.fact, n.check].every((v) => typeof v === "string" && v.trim() && v.length <= 800) ||
        typeof n.saved !== "string" ||
        new Date(n.saved).toISOString() !== n.saved
      )
        throw Error();
      if (!notes[id]) additions[id] = n;
    }
    Object.assign(notes, additions);
    saveNotes();
    if (view === "review") refreshReview();
    else render();
    toast(`${Object.keys(additions).length} decisions restored. Existing decisions preserved.`);
  } catch {
    toast("Choose a valid backup for this exercise.");
  }
}
document.addEventListener("click", (e) => {
  const d = e.target.closest("button")?.dataset;
  if (!d) return;
  if (d.review) {
    reviewMode = d.review;
    refreshReview();
  }
  if (d.drill !== undefined) {
    drillFilter = d.drill;
    refreshReview();
  }
  if (d.baseline !== undefined) {
    baseline = Number(d.baseline);
    refreshReview();
  }
  if (d.transfer) transfer(d.transfer);
});
document.addEventListener("change", (e) => {
  if (e.target.id === "restore-file") restoreBackup(e.target.files[0]);
});
