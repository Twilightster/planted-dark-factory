"use strict";
// The dashboard reads two things from this same service: GET /summary and GET /exposures.
// Nothing is shown of the fleet until the summary has answered for the token: only ops may read it.
(function () {
  var ROWS = 50;
  var byId = function (id) { return document.getElementById(id); };
  var el = {
    form: byId("sign-in"), token: byId("token"), note: byId("note"), error: byId("error"), problem: byId("problem"),
    table: byId("table"), fleet: byId("fleet"), ecosystem: byId("ecosystem"), none: byId("none"), more: byId("more"),
    riskRead: byId("risk-read"),
    refresh: document.querySelector('[data-testid="dashboard-refresh"]'),
    rows: document.querySelector('[data-testid="exposures"]')
  };
  var FIGURES = [["summary-day", "day"], ["summary-open-exposures", "open_exposures"], ["summary-overdue", "overdue"],
                 ["summary-exploited-open", "exploited_open"], ["summary-risk", "risk"]];
  var kept = null;   // the token the fleet was opened with; Refresh and the filter read with it
  var turn = 0;      // only the answer to the latest reading is shown

  function read(path, token) {
    return fetch(path, { headers: { Authorization: "Bearer " + token }, cache: "no-store" }).then(function (r) {
      return r.json().catch(function () { return null; }).then(function (body) { return { status: r.status, body: body }; });
    });
  }

  function close(message, isToken) {
    // No part of the fleet stays on the page beside a message.
    kept = null;
    el.fleet.hidden = true;
    el.rows.replaceChildren();
    FIGURES.forEach(function (f) { document.querySelector('[data-testid="' + f[0] + '"]').textContent = ""; });
    el.table.hidden = true;
    el.more.hidden = true;
    el.none.hidden = false;
    el.none.textContent = "The open exposures appear here once the dashboard is opened.";
    el.error.hidden = !isToken;
    el.problem.hidden = isToken;
    (isToken ? el.error : el.problem).textContent = message;
    (isToken ? el.problem : el.error).textContent = "";
    el.note.textContent = "The fleet is not shown.";
  }

  function cell(row, cls, text, testid) {
    var td = document.createElement("td");
    td.className = cls;
    var holder = td;
    if (cls === "c-due" || cls === "c-state") { holder = document.createElement("span"); td.appendChild(holder); }
    holder.textContent = text;
    if (testid) { holder.setAttribute("data-testid", testid); }
    row.appendChild(td);
    return td;
  }

  function when(day, due, accepted) {
    var span = document.createElement("span");
    var left = due - day;
    if (accepted !== null && accepted !== undefined) {   // stage 4: the risk is accepted to that day, nothing is late
      span.className = "when";
      var word = document.createElement("span");   // left out on a narrow screen, so the row keeps to two lines
      word.className = "wide";
      word.textContent = "day ";
      span.append("accepted to ", word, String(accepted));
      return span;
    }
    span.className = left < 0 ? "when late" : "when";
    span.textContent = left < 0 ? (-left) + (left === -1 ? " day late" : " days late")
      : left === 0 ? "today" : "in " + left + (left === 1 ? " day" : " days");
    return span;
  }

  function show(summary, list) {
    FIGURES.forEach(function (f) { document.querySelector('[data-testid="' + f[0] + '"]').textContent = String(summary[f[1]]); });
    el.riskRead.textContent = summary.risk >= 10000 ? summary.risk.toLocaleString("en-US") + " total weight today" : "total weight today";
    var rows = list.exposures.slice(0, ROWS).map(function (e) {
      var id = "exposure-" + e.deployment_id + "/" + e.advisory_id;
      var state = e.exploited ? "exploited" : e.overdue ? "overdue" : "open";
      var tr = document.createElement("tr");
      tr.setAttribute("data-testid", id);
      cell(tr, "c-dep", e.deployment_id);
      cell(tr, "c-adv", e.advisory_id);
      cell(tr, "c-pkg", e.ecosystem + " " + e.package, id + "-package");
      cell(tr, "c-ver", e.version, id + "-version");
      cell(tr, "c-due", String(e.fix_by), id + "-due").appendChild(when(summary.day, e.fix_by, e.accepted_until));
      cell(tr, "c-state", state, id + "-state").firstChild.className = "badge " + state;
      return tr;
    });
    el.rows.replaceChildren.apply(el.rows, rows);
    var chosen = el.ecosystem.value;
    el.table.hidden = rows.length === 0;
    el.none.hidden = rows.length > 0;
    el.none.textContent = chosen ? "No open exposures in " + chosen + " packages. They appear here when a scan finds one."
      : "No open exposures. They appear here when a scan finds a vulnerable package.";
    el.more.hidden = !list.has_more;
    el.more.textContent = "These are the first " + ROWS + ". There are more" + (chosen ? " in " + chosen : "")
      + "; they move up as the ones above are fixed" + (chosen ? "." : ", and an ecosystem narrows the list.");
    el.error.hidden = true; el.error.textContent = "";
    el.problem.hidden = true; el.problem.textContent = "";
    el.fleet.hidden = false;
    el.note.textContent = "Showing day " + summary.day + ". Refresh reads the fleet again with the same token and ecosystem.";
  }

  function load(token) {
    var mine = ++turn;
    var chosen = el.ecosystem.value;
    el.form.setAttribute("aria-busy", "true");
    el.note.textContent = "Reading the fleet…";
    var summary;
    Promise.resolve().then(function () { return read("/summary", token); }).then(function (r) {
      if (r.status === 401) { throw { token: true, message: "This token is not known to the service. Enter the ops token." }; }
      if (r.status === 403) { throw { token: true, message: "This token is not the ops token. Only the ops token opens the dashboard." }; }
      if (r.status !== 200 || !r.body) { throw { message: "The service could not give the summary (status " + r.status + "). Try Refresh." }; }
      summary = r.body;
      // the empty choice sends no ecosystem parameter at all
      return read("/exposures?limit=" + ROWS + (chosen ? "&ecosystem=" + encodeURIComponent(chosen) : ""), token);
    }).then(function (r) {
      if (r.status === 401 || r.status === 403) { throw { token: true, message: "This token is no longer the ops token. Enter the ops token." }; }
      if (r.status !== 200 || !r.body) { throw { message: "The service could not give the exposures (status " + r.status + "). Try Refresh." }; }
      if (mine !== turn) { return; }
      kept = token;
      show(summary, r.body);
    }).catch(function (problem) {
      if (mine !== turn) { return; }
      if (problem && problem.message && !(problem instanceof Error)) { close(problem.message, problem.token === true); }
      else { close("The service did not answer. Check that it is running, then try again.", false); }
    }).then(function () { if (mine === turn) { el.form.removeAttribute("aria-busy"); } });
  }

  el.form.addEventListener("submit", function (event) {
    event.preventDefault();
    var token = el.token.value.trim();
    if (!token) { turn++; close("Enter the ops token first.", true); return; }
    if (!/^[ -~]+$/.test(token)) {   // a text no request can carry is no token of the service
      turn++; close("This token is not known to the service. Enter the ops token.", true); return;
    }
    load(token);
  });
  el.refresh.addEventListener("click", function () {
    if (kept === null) { el.note.textContent = "Nothing to refresh yet. Enter the ops token and choose Open."; return; }
    load(kept);
  });
  el.ecosystem.addEventListener("change", function () { if (kept !== null) { load(kept); } });
})();
