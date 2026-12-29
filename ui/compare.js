"use strict";

// The builder sorts events by (timestamp, ID). Compute one case at a time so
// an export-heavy shift doesn't duplicate every earlier row in every alert.
function compareSources(events, incident) {
  if (incident.service !== "console" || !incident.actor) return null;
  const prior = new Map();
  const prior_ids = [],
    other_during = [];
  for (const event of events) {
    if (event.ts > incident.end) break;
    if (
      event.service !== "console" ||
      event.actor !== incident.actor ||
      event.status < 200 ||
      event.status >= 300
    )
      continue;
    if (event.ts < incident.start) {
      prior_ids.push(event.id);
      const source = event.source;
      const row = prior.get(source) || { source, count: 0, first: event.ts };
      row.count++;
      row.last = event.ts;
      prior.set(source, row);
    } else if (event.source !== incident.source) {
      other_during.push(event.id);
    }
  }
  return {
    prior_count: prior_ids.length,
    prior_sources: [...prior.values()].sort(
      (a, b) => b.count - a.count || (a.source < b.source ? -1 : a.source > b.source ? 1 : 0),
    ),
    seen_before: prior.has(incident.source),
    other_during,
    prior_ids,
  };
}

if (typeof module !== "undefined") module.exports = { compareSources };
