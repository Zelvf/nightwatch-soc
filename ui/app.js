"use strict";

const $ = (selector) => document.querySelector(selector);
const {
  events,
  cases,
  days,
  version,
  sources,
  traces,
  reference_count,
  worked,
  tabletop,
  playbooks,
  shiftMetrics,
  thresholds,
} = JSON.parse($("#shift").textContent);
const byId = new Map(events.map((e) => [e.id, e]));
const caseOf = new Map(cases.flatMap((c) => c.evidence.map((id) => [id, c])));
const noteKey = "nightwatch.notes.v1." + version;
const titles = {
  login_export: "Large export after sign-in",
  login_success: "Sign-in after repeated failures",
  login_burst: "Repeated sign-in failures",
  large_export: "Unusual export size",
  webhook_rejections: "Webhook rejections",
};
const services = { console: "Admin console", webhook: "Webhook", api: "API" };
const reasons = {
  login_burst: "Five or more rejected console logins in five minutes for the same account and IP.",
  login_success:
    "A successful sign-in within five minutes of a qualifying burst of rejected logins from the same account and IP.",
  login_export:
    "At least five failures in five minutes, a successful sign-in within five minutes of the burst, then a successful export of at least 5 MB within ten minutes. All share an account and IP.",
  large_export: "A successful console export of at least 5 MB outside a flagged sign-in sequence.",
  webhook_rejections:
    "At least ten webhook requests from one IP returned HTTP 401 or 403 within two minutes.",
};
if (thresholds) {
  const { login_count: login, webhook_count: web, export_bytes: bytes } = thresholds;
  const size = (bytes / 1000000).toLocaleString("en-US", { maximumFractionDigits: 6 });
  reasons.login_burst = reasons.login_burst.replace("Five", String(login));
  reasons.login_export = reasons.login_export
    .replace("five failures", login + " failures")
    .replace("5 MB", size + " MB");
  reasons.large_export = reasons.large_export.replace("5 MB", size + " MB");
  reasons.webhook_rejections = reasons.webhook_rejections.replace("ten", String(web));
}
const hints = {
  login_export:
    "Compare the addresses used by this account around the successful sign-in. What evidence would confirm that the export was authorized?",
  login_success:
    "Check where this account was active before and after the success. What would distinguish a legitimate retry from unauthorized use?",
  login_burst: "Look for a later successful sign-in. What else could explain these rejections?",
  large_export:
    "Compare this response with the account’s other exports. Where would you check whether a large job was scheduled?",
  webhook_rejections:
    "Look for successful requests on either side of the rejections. What change could explain a temporary interruption?",
};
const labels = { escalate: "Escalate", hold: "Investigate further", close: "Close as expected" };
const paths = {
  queue:
    '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  logs: '<path d="M8 5h13M8 12h13M8 19h13M3 5h.4M3 12h.4M3 19h.4" stroke-width="2.2"/>',
  map: '<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15"/>',
  flask: '<path d="M9 3h6M10 3v6L4 19a1.5 1.5 0 0 0 1.5 2h13a1.5 1.5 0 0 0 1.5-2L14 9V3M8 13h8"/>',
  help: '<circle cx="12" cy="12" r="9.4"/><path d="M9.5 9a2.6 2.6 0 0 1 5.2 0c0 2.1-2.7 2.4-2.7 4.2m0 3.1v.15"/>',
  export: '<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
  calendar: '<rect x="3.5" y="5" width="17" height="16" rx="2"/><path d="M8 3v4m8-4v4M4 10h16"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  book: '<path d="M12 6C9 4 6 4 2 5v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  activity: '<path d="M2 12h5l3-9 4 18 3-9h5"/>',
  user: '<circle cx="12" cy="7.3" r="3.7"/><path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/>',
  globe:
    '<circle cx="12" cy="12" r="9.2"/><ellipse cx="12" cy="12" rx="4" ry="9.2"/><path d="M3 12h18"/>',
  server:
    '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><path d="M7 7h.4M7 17h.4"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.7"/><path d="m16 16 5 5"/>',
  edit: '<path d="m4 15 12-12 5 5L9 20l-6 1zM14 5l5 5"/>',
  link: '<path d="M10 6H4v14h14v-6M12 12l9-9M14 3h7v7"/>',
  shield: '<path d="M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM9 12l2 2 4-4"/>',
  bulb: '<path d="M9 17h6m-5 4h4M9 17c0-3-4-4-4-8a7 7 0 1 1 14 0c0 4-4 5-4 8"/>',
};
const icon = (name, size = 16) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${paths[name]}</svg>`;
const esc = (v) =>
  String(v).replace(
    /[&<>"']/g,
    (x) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[x],
  );
const cap = (v) => v[0].toUpperCase() + v.slice(1);
const count = (n) => n.toLocaleString("en-US");
const ymd = (ts) => ts.slice(0, 10);
const day = (ts) =>
  new Date(ts).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const singleDay = ymd(events[0].ts) === ymd(events.at(-1).ts);
const t = (ts) => (singleDay ? ts.slice(11, 19) : ts.slice(0, 19).replace("T", " "));
const duration = (sec) => (sec < 60 ? `${sec}s` : `${Math.floor(sec / 60)}m ${sec % 60}s`);
const mb = (n) => (n / 1000000).toLocaleString("en-US", { maximumFractionDigits: 3 }) + " MB";
const summaryTime = singleDay
  ? `${day(events[0].ts)} &nbsp; · &nbsp; ${t(events[0].ts).slice(0, 5)} – ${t(events.at(-1).ts).slice(0, 5)} UTC`
  : `${day(events[0].ts)} – ${day(events.at(-1).ts)} UTC`;
const evidence = (c) => c.evidence.map((id) => byId.get(id));
const related = (e, c) => e.source === c.source || (c.actor !== null && e.actor === c.actor);
const badge = (s) => `<span class="badge ${s}"><b></b>${cap(s)}</span>`;
const workspace = $("#workspace");
const dialog = $("#dialog");

let notes = Object.create(null),
  persistent = false;
try {
  const loaded = JSON.parse(localStorage.getItem(noteKey) || "{}");
  for (const c of cases) {
    const n = loaded?.[c.id];
    if (
      n &&
      Object.hasOwn(labels, n.action) &&
      typeof n.action === "string" &&
      typeof n.fact === "string" &&
      typeof n.check === "string" &&
      n.fact.length <= 800 &&
      n.check.length <= 800 &&
      typeof n.saved === "string" &&
      /^\d{4}-\d\d-\d\dT[\d:.]+Z$/.test(n.saved)
    ) {
      notes[c.id] = n;
    }
  }
  localStorage.setItem(noteKey, JSON.stringify(notes));
  persistent = true;
} catch {}
function storageStatus() {
  $("#storage").textContent = persistent
    ? "Decisions saved in this browser"
    : "Session only · Export your report before closing";
}
function saveNotes() {
  try {
    localStorage.setItem(noteKey, JSON.stringify(notes));
    persistent = true;
  } catch {
    persistent = false;
  }
  storageStatus();
}
storageStatus();
document
  .querySelectorAll("i[data-icon]")
  .forEach((el) => (el.outerHTML = icon(el.dataset.icon, el.dataset.icon === "help" ? 20 : 16)));

let view = "cases",
  selected = cases[0],
  filter = "all",
  sub = "timeline";
const resetLog = () => ({
  query: "",
  service: "",
  mode: "all",
  c: null,
  range: null,
  pivot: null,
  page: 0,
});
let log = resetLog();
const pageSize = 25;
let toastTimer;
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast").classList.remove("visible"), 3500);
}

function intro(title, subtitle, buttons) {
  return `<div class="intro"><div><h1>${title}</h1><div class="meta">${subtitle}</div></div><div class="buttons">${buttons}</div></div>`;
}
const exportButton = `<button class="btn" data-act="export">${icon("export")}Export report</button>`;
const briefButton = `<button class="btn" data-act="brief">${icon("book")}Shift brief</button>`;

// Each histogram column represents one contiguous, inclusive-start time window.
const minute = 60000;
const first = Math.floor(Date.parse(events[0].ts) / minute) * minute;
const last = Math.floor(Date.parse(events.at(-1).ts) / minute) * minute;
const step = Math.max(1, Math.ceil(((last - first) / minute + 1) / 60)) * minute;
const bins = Array.from({ length: Math.floor((last - first) / step) + 1 }, (_, i) => ({
  start: first + i * step,
  critical: 0,
  high: 0,
  medium: 0,
  other: 0,
  n: 0,
}));
for (const e of events) {
  const bin = bins[Math.floor((Date.parse(e.ts) - first) / step)];
  bin[caseOf.get(e.id)?.severity || "other"]++;
  bin.n++;
}
const binLabel = (stamp) => {
  const s = new Date(stamp).toISOString();
  return singleDay && last + step <= Date.parse(ymd(events[0].ts) + "T23:59:59Z")
    ? s.slice(11, 16)
    : s.slice(5, 16).replace("T", " ");
};
const binDesc = (b) =>
  `${binLabel(b.start)}${step > minute ? " – " + binLabel(b.start + step) : ""} UTC · ${b.n} event${b.n === 1 ? "" : "s"} · ${b.n - b.other} flagged`;
function chart() {
  const peak = Math.max(...bins.map((b) => b.n));
  const colors = ["other", "medium", "high", "critical"];
  const tickCount = Math.min(singleDay ? 6 : 3, bins.length);
  const ticks = Array.from(
    { length: tickCount + 1 },
    (_, i) => `<span>${binLabel(first + step * Math.round((i * bins.length) / tickCount))}</span>`,
  ).join("");
  return `<section class="card chart" aria-label="Event volume">
    <div class="row charthead"><div class="line">${icon("activity", 18)}<strong>Event volume</strong><span class="total">${count(events.length)} event${events.length === 1 ? "" : "s"}</span></div>
    <div class="legend">${colors.map((k) => `<span class="${k}"><b></b>${k === "other" ? "Unflagged" : cap(k)}</span>`).join("")}</div></div>
    <div class="bars" role="group" aria-label="Inspect events by time">
    ${bins
      .map((b, i) => {
        let h = 0;
        const stack = colors
          .map((k) => {
            h += b[k];
            return b[k]
              ? `<rect class="${k}" x="0" y="${peak - h}" width="10" height="${b[k]}"></rect>`
              : "";
          })
          .join("");
        return `<button data-bin="${i}" ${!b.n ? "disabled" : ""} aria-label="${binDesc(b)}" tabindex="${i === 0 ? 0 : -1}">
      <svg aria-hidden="true" width="100%" height="100%" viewBox="0 0 10 ${peak}" preserveAspectRatio="none">${stack}</svg>
      <span class="tooltip ${i < bins.length * 0.2 ? "left" : i >= bins.length * 0.8 ? "right" : ""}">${binDesc(b)}</span></button>`;
      })
      .join("")}</div><div class="axis">${ticks}</div>
  </section>`;
}

function caseGroups(c) {
  const groups = [];
  for (const e of evidence(c)) {
    const key = e.action + "-" + (e.status < 300 ? "ok" : "fail");
    if (groups.at(-1)?.key !== key) groups.push({ key, rows: [] });
    groups.at(-1).rows.push(e);
  }
  return groups.map((g) => {
    const n = g.rows.length,
      e = g.rows[0],
      end = g.rows.at(-1);
    const text = {
      "login-fail": `${n} failed sign-in${n === 1 ? "" : "s"}`,
      "login-ok": "Successful sign-in",
      "export-ok": `${mb(g.rows.reduce((sum, x) => sum + x.bytes, 0))} exported`,
      "webhook-fail": `${n} webhook rejection${n === 1 ? "" : "s"}`,
    }[g.key];
    const status = [...new Set(g.rows.map((x) => x.status))].join(", ");
    const elapsed = duration((Date.parse(end.ts) - Date.parse(e.ts)) / 1000);
    return {
      ...g,
      text,
      time: t(e.ts),
      range: n === 1 ? t(e.ts) : `${t(e.ts)} – ${t(end.ts)}`,
      elapsed,
      status,
    };
  });
}
function synopsis(c) {
  const rows = evidence(c),
    n = rows.length;
  const at = rows.findIndex((e) => e.action === "login" && e.status < 300);
  const login = rows[at],
    exp = rows[at + 1];
  switch (c.rule) {
    case "login_export": {
      const sec = (Date.parse(exp.ts) - Date.parse(login.ts)) / 1000;
      return `After ${at} failed attempts, the account signed in successfully. ${sec === 0 ? "In the same second" : sec === 1 ? "One second later" : sec < 60 ? sec + " seconds later" : duration(sec) + " later"}, it exported ${mb(exp.bytes)} from the same IP.${at + 2 < n ? " Further exports followed." : ""}`;
    }
    case "login_success":
      return `A successful sign-in followed ${at} failed attempts from the same address.`;
    case "login_burst":
      return `The console rejected ${n} sign-in attempts for this account from one IP. No successful sign-in was linked to this burst.`;
    case "webhook_rejections":
      return `The service rejected ${n} callbacks from the same address. Compare the requests immediately before and after this sequence.`;
    case "large_export":
      return `The console returned ${mb(rows[0].bytes)} for one export. No flagged sign-in sequence was linked to this request.`;
  }
}

function queue() {
  const reviewed = Object.keys(notes).length;
  const list = cases.filter(
    (c) => filter === "all" || (filter === "reviewed") === Boolean(notes[c.id]),
  );
  if (!list.includes(selected)) selected = list[0];
  return `<aside class="card queue">
    <div class="row"><h2>Case queue <span>${list.length}</span></h2>
    <div class="select"><select aria-label="Filter case queue" id="queue-filter">${[
      ["all", "All cases"],
      ["pending", "Pending"],
      ["reviewed", "Reviewed"],
    ]
      .map(([v, l]) => `<option value="${v}" ${filter === v ? "selected" : ""}>${l}</option>`)
      .join("")}</select>${icon("down", 14)}</div></div>
    <div class="case-list">
    ${
      list
        .map(
          (
            c,
          ) => `<button class="case ${c === selected ? "selected" : ""}" data-case="${c.id}" aria-pressed="${c === selected}">
      <div class="row">${badge(c.severity)}<span class="line mono">${notes[c.id] ? icon("check") : ""}${t(c.start)}</span></div>
      <strong>${titles[c.rule]}</strong>
      <div class="line subtext">${c.actor ? icon("user", 14) + esc(c.actor) + "<span>·</span>" : ""}${esc(c.source)}</div></button>`,
        )
        .join("") || '<p class="empty">No cases in this view.</p>'
    }
    </div>
    <div class="progress">${icon("check", 15)}${reviewed} of ${cases.length} reviewed <progress value="${reviewed}" max="${cases.length || 1}"></progress></div>
  </aside>`;
}
function caseTimeline(c) {
  const groups = caseGroups(c);
  return `<div class="timeline">
  ${groups
    .map(
      (g) => `<details class="moment">
    <summary><span class="time">${g.time}</span><span class="node ${g.key}"></span>
      <strong>${g.text}</strong>
      <span class="moment-meta">${g.rows.length > 1 ? g.elapsed + " &nbsp;·&nbsp; " : ""}HTTP ${g.status}</span>${icon("down", 15)}
    </summary>
    <div class="records">${g.rows.map((e) => `<div><span>${e.id}</span><span>${t(e.ts)}</span><span>HTTP ${e.status}</span><span>${count(e.bytes)} B</span></div>`).join("")}</div></details>`,
    )
    .join("")}</div>
    <div class="hint">${icon("bulb", 19)}<span>${hints[c.rule]}</span></div>`;
}
function ipFinding(c, info) {
  if (!info.prior_count)
    return "No earlier successful console activity for this account in the loaded logs.";
  const n = info.prior_count;
  const found = info.prior_sources.find((s) => s.source === c.source);
  return `${c.source} appears in ${found?.count || 0} of ${count(n)} earlier successful console ${n === 1 ? "event" : "events"} for ${c.actor}.`;
}

function ipPanel(c) {
  const info = compareSources(events, c);
  const title = !info.prior_count
    ? "No earlier history"
    : info.seen_before
      ? "Seen earlier"
      : "New in this shift";
  const earlier = info.prior_sources
    .map(
      (s) => `<div class="address">
     <button data-field="source" data-find="${s.source}" title="See all events for this address">${s.source} ${icon("link", 13)}</button>
     <span>${count(s.count)} ${s.count === 1 ? "event" : "events"}</span>
     <span>Last seen ${t(s.last)} UTC</span></div>`,
    )
    .join("");
  const other = info.other_during
    .map((id) => {
      const e = byId.get(id);
      return `<div class="address">
      <button data-field="id" data-find="${esc(id)}" title="Inspect this event">${esc(id)} ${icon("link", 13)}</button>
      <span>${cap(e.action)} · ${e.source}</span><span>${t(e.ts)} UTC</span></div>`;
    })
    .join("");
  return `<div class="comparison">
   <h3>${icon("globe", 16)}${title}</h3>
   <p>${esc(ipFinding(c, info))}</p>
   ${earlier ? `<div class="addresslist">${earlier}</div>` : ""}
   <h4>Other IP activity during this case</h4>
   ${other ? `<div class="addresslist">${other}</div>` : "<p>No successful console activity from another address in this time window.</p>"}
   <div class="hint">${icon("bulb", 18)}<span>This comparison covers the loaded logs only. Check device and session records before attributing activity to a person.</span></div>
   </div>`;
}

function appendIpContext(report, c) {
  const info = compareSources(events, c);
  if (!info) return;
  report.push(
    "",
    "Account context  /  successful console events in this shift",
    ipFinding(c, info),
  );
  const limit = 10;
  for (const row of info.prior_sources.slice(0, limit)) {
    report.push(
      `Earlier IP ${row.source}  ·  ${row.count} event(s)  ·  ${row.first} to ${row.last}`,
    );
  }
  if (info.prior_sources.length > limit) report.push("Showing 10 most frequent earlier addresses.");
  for (const [label, ids] of [
    ["Earlier activity", info.prior_ids],
    ["Other IP activity during this case", info.other_during],
  ]) {
    report.push(`${label} (${ids.length})`);
    for (const id of ids.slice(0, limit)) {
      const e = byId.get(id);
      report.push(`  ${e.ts}  ${e.id}  ${e.source}  ${e.action}  ${e.status}`);
    }
    if (ids.length > limit)
      report.push("  Showing the first 10. See the event log for all records.");
  }
}

const traceLabels = {
  sign_ins: "Sign-ins from different IPs",
  closest: "Closest activity across IPs",
  export: "Sign-in to first flagged export",
};
const refLabels = { same: "Match", different: "Different", unknown: "Unknown" };

function eventLink(id) {
  const e = byId.get(id);
  return `<button class="eventref" data-field="id" data-find="${esc(id)}" title="Inspect ${esc(id)}">${esc(id)} ${icon("link", 12)}</button><span>${t(e.ts)} · ${cap(e.action)} · ${e.source}</span>`;
}
function scopeFinding(c, source) {
  const others = source.accounts.filter((a) => a.actor !== c.actor);
  const withSuccess = others.filter((a) => a.successes > 0).length;
  const note =
    others.length === 0
      ? "No other named account appears for this IP."
      : `${withSuccess} of ${others.length} other named accounts recorded successful activity.`;
  return note + (source.unnamed ? ` ${count(source.unnamed)} events lack an account label.` : "");
}
function tracePanel(c) {
  const pairs = traces[c.id] || [];
  const source = sources[c.source];
  const identity = pairs
    .map(
      (pair) => `<details class="pair" ${pair.kind === "closest" ? "open" : ""}>
    <summary><span>${traceLabels[pair.kind]} <small>${duration(pair.seconds)}</small></span><span>${refLabels[pair.device]}</span><span>${refLabels[pair.session]}</span>${icon("down", 14)}</summary>
    <div class="pairlinks">${eventLink(pair.left)}${eventLink(pair.right)}</div></details>`,
    )
    .join("");
  const actorRows = source.accounts
    .map(
      (a) => `<div class="activityrow"><strong>${esc(a.actor)}</strong>
    <span>${a.rejections}</span><span>${a.logins}</span><span>${a.views}</span><span>${a.exports}</span><span>${a.events}</span></div>`,
    )
    .join("");
  return `<div class="comparison trace">
    <h3>${icon("user", 16)}Device and session checks</h3>
    <p>${!pairs.length ? "No eligible event pair for this account in the case window." : reference_count === 0 ? "These logs have no device or session references. Timing alone cannot establish a match." : "Each result compares only the references on that pair. Unknown means at least one reference is missing."}</p>
    ${pairs.length ? `<div class="pairlist"><div class="pairhead"><span>Event pair</span><span>Device</span><span>Session</span></div>${identity}</div>` : ""}
    <div class="row scopehead"><h3>${icon("globe", 16)}Accounts on ${c.source}</h3>
    <button class="link" data-field="source" data-find="${c.source}">See ${count(source.total)} event${source.total === 1 ? "" : "s"} ${icon("arrow", 14)}</button></div>
    <p>${scopeFinding(c, source)}</p>
    <div class="accountrows"><div class="activityrow"><span>Account</span><span>Rejected</span><span>Sign-ins</span><span>Views</span><span>Exports</span><span>Total</span></div>${actorRows}</div>
    <p class="tracefoot">Full shift · All services · Rejected counts denied sign-ins. Sign-ins, views and exports count successful responses. Totals include all outcomes.</p>
  </div>`;
}

function appendTrace(report, c) {
  const pairs = traces[c.id] || [];
  report.push("", "Device and session checks");
  if (!pairs.length) report.push("No eligible pair.");
  if (!reference_count) report.push("No device or session references are available.");
  for (const pair of pairs) {
    report.push(
      `${traceLabels[pair.kind]}  /  ${duration(pair.seconds)}  /  Device ${refLabels[pair.device]}  /  Session ${refLabels[pair.session]}`,
    );
    for (const id of [pair.left, pair.right]) {
      const e = byId.get(id);
      report.push(`  ${id}  ${e.ts}  ${e.source}  ${e.action}`);
    }
  }
  const source = sources[c.source];
  report.push(
    "",
    `Full shift  /  ${c.source}  /  ${source.total} events across all services`,
    scopeFinding(c, source),
  );
  for (const a of source.accounts.slice(0, 20)) {
    report.push(
      `  ${a.actor}  /  ${a.events} total  /  ${a.rejections} rejected sign-ins  /  ${a.successes} successful actions including ${a.logins} sign-ins, ${a.views} views, ${a.exports} exports`,
    );
  }
  if (source.accounts.length > 20)
    report.push("Showing the first 20 accounts. See Trace access for the complete list.");
}

function detail(c) {
  if (!c)
    return `<section class="card empty"><h2>${cases.length ? "No matching cases" : "No alerts detected"}</h2><p>${cases.length ? "Change the queue filter to see your cases." : "No rules matched the loaded exercise."}</p><button data-nav="log" class="btn">Browse events ${icon("arrow")}</button></section>`;
  const note = notes[c.id];
  return `<article class="card detail" id="detail">
    <div class="row">
      <div class="line caseid">${badge(c.severity)}<span class="mono">${c.id}</span></div>
      <button class="btn primary" data-act="decision">${note ? "Edit decision" : "Record decision"}${icon(note ? "edit" : "arrow")}</button>
    </div>
    <h2>${titles[c.rule]}</h2>
    <p class="synopsis">${synopsis(c)}</p>
    <div class="facts">
      ${c.actor ? `<button data-field="actor" data-find="${esc(c.actor)}" title="Find this account in the event log">${icon("user")}<span>Account</span>${esc(c.actor)}</button>` : ""}
      <button data-field="source" data-find="${esc(c.source)}" title="Find this source in the event log">${icon("globe")}<span>Source IP</span>${esc(c.source)}</button>
      <div>${icon("server")}<span>Service</span>${services[c.service]}</div>
    </div>
    ${note ? `<div class="notebox"><div class="line">${icon("check")}Decision recorded · ${labels[note.action]}</div><p>${esc(note.fact)}</p><p><b>Next check</b> &nbsp; ${esc(note.check)}</p></div>` : ""}
    <div class="row subtabs"><div class="line" role="group" aria-label="Case details">
      <button data-sub="timeline" aria-pressed="${sub === "timeline"}">Timeline</button>
      ${c.service === "console" && c.actor ? `<button data-sub="ips" aria-pressed="${sub === "ips"}">Compare IPs</button><button data-sub="trace" aria-pressed="${sub === "trace"}">Trace access</button>` : ""}
      <button data-sub="rule" aria-pressed="${sub === "rule"}">Detection rule</button>
      </div><button class="link" data-act="related">Related events ${icon("link", 14)}</button>
    </div>
    ${sub === "timeline" ? caseTimeline(c) : sub === "ips" && c.actor ? ipPanel(c) : sub === "trace" && c.actor ? tracePanel(c) : `<div class="rule"><h3>Why this was flagged</h3><p>${reasons[c.rule]}</p><p>Severity sets review priority. The rule cannot verify identity, permission or intent.</p><button class="link" data-act="evidence">Inspect ${c.evidence.length} matching event${c.evidence.length === 1 ? "" : "s"} ${icon("arrow")}</button></div>`}
  </article>`;
}
function casesView() {
  return (
    intro("Incident review", `${icon("calendar", 15)} ${summaryTime}`, briefButton + exportButton) +
    chart() +
    `<div class="grid">${queue()}${detail(selected)}</div>`
  );
}
function relatedLabel(c) {
  return c.actor ? `Account ${esc(c.actor)} or IP ${c.source}` : `IP ${c.source}`;
}
function logView() {
  return (
    intro(
      "Event log",
      `${icon("calendar", 15)} ${summaryTime}`,
      `<button class="btn" data-nav="cases">Back to cases ${icon("arrow")}</button>`,
    ) +
    `<section class="card explorer">
    ${log.c || log.range || log.pivot ? `<div class="scope">${log.pivot ? (log.pivot.field === "actor" ? "Account " : log.pivot.field === "id" ? "Event " : "Source IP ") + esc(log.pivot.value) : log.range ? binDesc(log.range) : log.mode === "evidence" ? `Evidence for ${log.c.id}` : relatedLabel(log.c)}<button class="link" data-act="clear">Clear filters ${icon("close", 14)}</button></div>` : ""}
    <div class="filters">
      <label class="search">${icon("search", 18)}<input id="search" autocomplete="off" placeholder="Search by account, IP, event ID or status" aria-label="Search events" type="search" value="${esc(log.query)}"></label>
      <div class="select"><select id="service" aria-label="Filter by service"><option value="">All services</option>${Object.keys(
        services,
      )
        .map(
          (k) =>
            `<option value="${k}" ${log.service === k ? "selected" : ""}>${services[k]}</option>`,
        )
        .join("")}</select>${icon("down", 15)}</div>
      <button class="link" data-act="clear">Reset</button>
    </div>
    <div id="results"></div></section>`
  );
}
function results() {
  const q = log.query.trim().toLowerCase();
  const filtered = events.filter((e) => {
    if (log.service && e.service !== log.service) return false;
    if (log.pivot && e[log.pivot.field] !== log.pivot.value) return false;
    if (
      log.range &&
      (Date.parse(e.ts) < log.range.start || Date.parse(e.ts) >= log.range.start + step)
    )
      return false;
    if (log.c && !(log.mode === "evidence" ? caseOf.get(e.id) === log.c : related(e, log.c)))
      return false;
    return !q || Object.values(e).join(" ").toLowerCase().includes(q);
  });
  const start = log.page * pageSize,
    rows = filtered.slice(start, start + pageSize);
  $("#results").innerHTML =
    `<div class="row resultinfo"><span aria-live="polite">${rows.length ? `${start + 1}–${start + rows.length} of ` : ""}${count(filtered.length)} event${filtered.length === 1 ? "" : "s"}</span>
     <div class="line"><button data-act="prev" ${!start ? "disabled" : ""}>Previous</button><button data-act="next" ${start + pageSize >= filtered.length ? "disabled" : ""}>Next ${icon("right", 14)}</button></div></div>
     <div class="tablewrap">${
       !rows.length
         ? '<p class="empty">No matching rows. Try a shorter search or reset the filters.</p>'
         : `<table><thead><tr>${["Time (UTC)", "Event ID", "Service", "Account", "Source IP", "Action", "HTTP", "Bytes", "Case"].map((s) => `<th>${s}</th>`).join("")}</tr></thead>
     <tbody>${rows
       .map((e) => {
         const c = caseOf.get(e.id);
         return `<tr><td>${t(e.ts)}</td><td>${esc(e.id)}</td><td>${services[e.service]}</td><td>${esc(e.actor || "—")}</td><td>${e.source}</td><td>${cap(e.action)}</td><td class="${e.status >= 400 ? "rejected" : ""}">${e.status}</td><td>${count(e.bytes)}</td><td>${c ? `<button data-case="${c.id}" aria-label="Open ${c.severity} case ${c.id}">${badge(c.severity)}${icon("right", 13)}</button>` : "—"}</td></tr>`;
       })
       .join("")}</tbody></table>`
     }</div>`;
}
function planView() {
  return (
    intro(
      "Project plan",
      `${icon("map")} 10 working days &nbsp; · &nbsp; ${days.reduce((a, d) => a + d.hours, 0)} estimated hours for one professional`,
      `<button class="btn primary" data-nav="cases">Open cases ${icon("arrow")}</button>`,
    ) +
    `<div class="planbody"><section class="card days">
 ${days
   .map(
     (d, i) => `<details ${i === 0 ? "open" : ""}>
  <summary><span class="dayno">Day ${String(i + 1).padStart(2, "0")}</span><strong>${esc(d.title)}</strong><span class="hours">${d.hours} h</span>${icon("down")}</summary>
  <div class="daybody"><h3>Analyst task</h3><p>${esc(d.lead)}</p><h3>Implementation scope</h3><p>${esc(d.build)}</p><h3>Acceptance criteria</h3><p>${esc(d.done)}</p></div>
 </details>`,
   )
   .join("")}</section>
 <aside class="card goal"><div class="line">${icon("shield", 20)}<h2>Our goal</h2></div><p>Build an offline tool that turns application logs into cases another analyst can review and explain.</p>
 <h3>Week one</h3><p>Collect trustworthy evidence and tune the rules against known examples.</p>
 <h3>Week two</h3><p>Investigate cases, rehearse responses and test the system on an unseen shift.</p>
 <h3>Delivered</h3><p>The release includes replay, seven reference shifts, response playbooks and a separately scored blind exercise. Open Review for the tools available on this shift.</p>
 <button class="btn" data-act="brief">${icon("book")}Read the brief</button></aside></div>`
  );
}

function showDialog(title, body) {
  dialog.innerHTML = `<div class="row"><h2 id="dialog-title">${title}</h2><button class="help" data-act="dismiss" aria-label="Close dialog">${icon("close", 22)}</button></div>${body}`;
  dialog.showModal();
}
function brief() {
  showDialog(
    "Shift brief",
    `<p>You’re on duty for a fictional web service. Three logs cover the admin console, API and incoming webhook requests. Everything here is simulated.</p>
   <ol>
     <li><b>Start with the highest priority case.</b> Expand each timeline entry to see the original event IDs, response sizes and times.</li>
     <li><b>Look beyond the alert.</b> Choose Compare IPs on a console case to see which addresses appeared earlier. Use Trace access to compare specific events and see every account associated with the flagged address. Open Related events to review the original rows.</li>
     <li><b>Make a call.</b> Decide whether to escalate, investigate further or close. Cite an event and name the next check that would help you decide.</li>
   </ol>
   <p class="muted">Use invented details only. Decisions stay in this browser when storage is available. The report downloads as text. Nothing is sent to a service or another person.</p>
   <button class="btn primary" data-act="begin">Open first case ${icon("arrow")}</button>`,
  );
}
function decide(c) {
  const n = notes[c.id];
  showDialog(
    n ? "Edit decision" : "Record decision",
    `<p class="case-summary">${badge(c.severity)} ${titles[c.rule]}</p>
  <form id="decision-form">
    <fieldset><legend>What would you do?</legend>
    ${Object.entries(labels)
      .map(
        ([key, label]) =>
          `<label class="option"><input type="radio" name="action" value="${key}" ${n?.action === key ? "checked" : ""} required>${label}</label>`,
      )
      .join("")}</fieldset>
    <label>Which event supports your decision?<textarea name="fact" required maxlength="800" rows="3" placeholder="Cite an event ID or time and explain why it matters.">${esc(n?.fact || "")}</textarea></label>
    <label>What would you verify next?<textarea name="check" required maxlength="800" rows="2" placeholder="What information could change your decision?">${esc(n?.check || "")}</textarea></label>
    <div class="muted">Simulation only. No real accounts or messages are affected.</div>
    <div class="actions"><button type="button" class="btn" data-act="dismiss">Cancel</button><button class="btn primary" type="submit">${icon("check")}Save decision</button></div>
  </form>`,
  );
}
function exportReport() {
  const report = [
    "NIGHTWATCH  /  SIMULATED INCIDENT REVIEW",
    `Exercise ${version}`,
    `${events[0].ts} to ${events.at(-1).ts}`,
    `${events.length} events. ${Object.keys(notes).length} of ${cases.length} cases reviewed.`,
    "Priorities are assigned by training rules. No live actions were taken.",
  ];
  for (const c of cases) {
    const n = notes[c.id];
    report.push(
      "",
      "-".repeat(64),
      `${c.id}   ${c.severity.toUpperCase()}   ${titles[c.rule]}`,
      `${services[c.service]}   ${c.actor || "No account recorded"}   ${c.source}`,
      synopsis(c),
      "Rule: " + reasons[c.rule],
      "",
    );
    if (n)
      report.push(
        `Decision: ${labels[n.action]} (recorded ${n.saved})`,
        "Reason: " + n.fact.replace(/\n/g, "\n  "),
        "Next check: " + n.check.replace(/\n/g, "\n  "),
      );
    else report.push("Decision pending");
    report.push(
      "",
      "Matched evidence  /  timestamp · ID · service · account · source · action · HTTP · bytes",
    );
    for (const e of evidence(c))
      report.push(
        [e.ts, e.id, e.service, e.actor || "—", e.source, e.action, e.status, e.bytes].join("  "),
      );
    if (n) {
      appendIpContext(report, c);
      if (c.actor && c.service === "console") appendTrace(report, c);
    }
  }
  const url = URL.createObjectURL(
    new Blob([report.join("\n") + "\n"], { type: "text/plain;charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "Nightwatch-" + ymd(events[0].ts) + ".txt";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
function render(scroll = false) {
  document.querySelectorAll("nav button").forEach((el) => {
    if (view === el.dataset.nav) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  });
  workspace.innerHTML =
    view === "cases"
      ? casesView()
      : view === "log"
        ? logView()
        : view === "review"
          ? renderReview()
          : planView();
  if (view === "log") results();
  if (scroll) window.scrollTo(0, 0);
}
function goLog(opts) {
  view = "log";
  log = { ...resetLog(), ...opts };
  render(true);
}
function openCase(c) {
  if (view !== "cases" || !c) filter = "all";
  const wasCases = view === "cases";
  view = "cases";
  selected = c;
  sub = "timeline";
  render(!wasCases);
  if (c) $(".case.selected")?.focus({ preventScroll: true });
  if (innerWidth < 821) $("#detail")?.scrollIntoView({ block: "start" });
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled) return;
  const d = b.dataset;
  if (d.nav) {
    view = d.nav;
    render(true);
    return;
  }
  if (d.case) {
    if (view === "review") filter = "all";
    openCase(cases.find((c) => c.id === d.case));
    return;
  }
  if (d.sub) {
    sub = d.sub;
    $("#detail").outerHTML = detail(selected);
    $(`[data-sub="${sub}"]`).focus({ preventScroll: true });
    return;
  }
  if (d.find) {
    goLog({ pivot: { field: d.field, value: d.find } });
    return;
  }
  if (d.bin !== undefined) {
    goLog({ range: bins[Number(d.bin)] });
    return;
  }
  switch (d.act) {
    case "brief":
      brief();
      break;
    case "dismiss":
      dialog.close();
      break;
    case "begin":
      dialog.close();
      filter = "all";
      openCase(cases[0]);
      break;
    case "decision":
      decide(selected);
      break;
    case "export":
      exportReport();
      break;
    case "related":
      goLog({ mode: "related", c: selected });
      break;
    case "evidence":
      goLog({ mode: "evidence", c: selected });
      break;
    case "clear":
      goLog({});
      break;
    case "next":
      log.page++;
      results();
      break;
    case "prev":
      log.page--;
      results();
      break;
  }
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  if (e.target.id !== "decision-form") return;
  const data = new FormData(e.target);
  for (const name of ["fact", "check"]) {
    if (!data.get(name).trim()) {
      const field = e.target.elements[name];
      field.setCustomValidity("Enter a short note.");
      field.reportValidity();
      return;
    }
  }
  notes[selected.id] = {
    action: data.get("action"),
    fact: data.get("fact").trim(),
    check: data.get("check").trim(),
    saved: new Date().toISOString(),
  };
  saveNotes();
  dialog.close();
  if (filter === "pending") filter = "all";
  render();
  toast(
    persistent
      ? "Decision saved in this browser"
      : "Saved for this session. Export before closing.",
  );
});
document.addEventListener("input", (e) => {
  if (e.target.matches("textarea")) e.target.setCustomValidity("");
  if (e.target.id === "search") {
    log.query = e.target.value;
    log.page = 0;
    results();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "service") {
    log.service = e.target.value;
    log.page = 0;
    results();
  }
  if (e.target.id === "queue-filter") {
    filter = e.target.value;
    sub = "timeline";
    render();
    $("#queue-filter").focus({ preventScroll: true });
  }
});
document.addEventListener("keydown", (e) => {
  if (!e.target.matches("[data-bin]") || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
  e.preventDefault();
  const dir = e.key === "ArrowLeft" ? -1 : 1;
  let i = Number(e.target.dataset.bin) + dir;
  while (bins[i] && !bins[i].n) i += dir;
  if (bins[i]) {
    e.target.tabIndex = -1;
    const b = $(`[data-bin="${i}"]`);
    b.tabIndex = 0;
    b.focus();
  }
});
render();
