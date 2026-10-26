const gate = document.querySelector("#gate");
const upload = document.querySelector("#upload");
const statusPanel = document.querySelector("#status");
const report = document.querySelector("#report");
const logout = document.querySelector("#logout");

let rating = 0;
let pollTimer = 0;
let activeJob = null;
let authenticated = false;
let viewingExample = false;

function show(section) {
  for (const node of [gate, upload, statusPanel, report]) {
    node.hidden = node !== section;
  }
  logout.hidden = !authenticated || section === gate;
}

function workerBase() {
  return String(window.COACHME_WORKER || "").replace(/\/$/, "");
}

async function api(path, options) {
  const base = workerBase();
  const response = await fetch(base + path, {
    ...(options || {}),
    credentials: base ? "include" : "same-origin",
    headers: { ...(options && options.headers) },
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || "Something went wrong.");
  }
  return payload;
}

function setQuota(remaining, limit) {
  const noun = remaining === 1 ? "analysis" : "analyses";
  document.querySelector("#quota").textContent = `${remaining} of ${limit} ${noun} left today.`;
  document.querySelector("#analyze").disabled = remaining < 1;
}

document.querySelector("#invite-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = document.querySelector("#invite-error");
  error.textContent = "";
  try {
    const me = await api("/api/invite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: document.querySelector("#code").value }),
    });
    authenticated = true;
    setQuota(me.remaining, me.limit);
    await restore();
  } catch (err) {
    error.textContent = err.message;
  }
});

for (const button of document.querySelectorAll(".see-example")) {
  button.addEventListener("click", async () => {
    try {
      renderReport(await api("/api/example"));
    } catch (err) {
      const visible = gate.hidden ? document.querySelector("#upload-error") : document.querySelector("#invite-error");
      visible.textContent = err.message;
    }
  });
}

logout.addEventListener("click", async () => {
  await api("/api/logout", { method: "POST" });
  window.clearInterval(pollTimer);
  authenticated = false;
  viewingExample = false;
  show(gate);
});

document.querySelector("#upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = document.querySelector("#upload-error");
  error.textContent = "";
  const file = document.querySelector("#clip").files[0];
  if (!file) {
    error.textContent = "Choose a clip to upload.";
    return;
  }
  if (file.size > 50 * 1024 * 1024) {
    error.textContent = "That clip is over 50 MB.";
    return;
  }
  const body = new FormData(event.target);
  document.querySelector("#analyze").disabled = true;
  try {
    const job = await api("/api/analyze", { method: "POST", body });
    activeJob = job.id;
    renderJob(job);
  } catch (err) {
    error.textContent = err.message;
    document.querySelector("#analyze").disabled = false;
  }
});

function renderJob(job) {
  if (!job) {
    show(upload);
    return;
  }
  if (job.status === "done" && job.report) {
    window.clearInterval(pollTimer);
    renderReport(job);
    return;
  }
  show(statusPanel);
  document.querySelector("#status-title").textContent = job.filename || "Your clip";
  const error = document.querySelector("#status-error");
  error.textContent = job.status === "error" ? job.error || "The analysis failed." : "";
  const order = ["indexing", "embedding", "coaching", "coachcheck"];
  const current = order.indexOf(job.stage);
  for (const item of document.querySelectorAll("#stages li")) {
    const index = order.indexOf(item.dataset.stage);
    item.classList.toggle("active", item.dataset.stage === job.stage);
    item.classList.toggle("done", current > index);
  }
  if (job.status === "queued" || job.status === "running") {
    poll(job.id);
  }
}

function poll(jobId) {
  window.clearInterval(pollTimer);
  pollTimer = window.setInterval(async () => {
    try {
      const job = await api(`/api/jobs/${jobId}`);
      renderJob(job);
    } catch (err) {
      document.querySelector("#status-error").textContent = err.message;
      window.clearInterval(pollTimer);
    }
  }, 2000);
}

function noteList(node, notes) {
  node.replaceChildren();
  if (!notes || !notes.length) {
    const empty = document.createElement("li");
    empty.textContent = "Nothing listed.";
    node.append(empty);
    return;
  }
  for (const note of notes) {
    const item = document.createElement("li");
    if (note.timestamp) {
      const time = document.createElement("span");
      time.className = "time";
      time.textContent = note.timestamp;
      item.append(time);
    }
    item.append(document.createTextNode(note.text || ""));
    node.append(item);
  }
}

function renderReport(job) {
  const data = job.report;
  viewingExample = Boolean(job.example);
  show(report);
  document.querySelector("#report-kicker").textContent = viewingExample ? "Example" : "Your clip";
  document.querySelector("#example-note").hidden = !viewingExample;
  document.querySelector("#feedback-panel").hidden = viewingExample;
  document.querySelector("#another").textContent = viewingExample
    ? (authenticated ? "Upload your own clip" : "Back")
    : "Analyze another clip";
  document.querySelector("#report-name").textContent = data.athlete_filename || job.filename || "Your clip";
  document.querySelector("#report-focus").textContent = `Focus · ${data.focus_label || data.focus || job.focus}`;
  document.querySelector("#similarity").textContent = `${Number(data.average_similarity).toFixed(1)}%`;
  const technique = data.technique_score == null ? "—" : `${data.technique_score}/10`;
  document.querySelector("#technique").textContent = technique;

  const refs = document.querySelector("#references");
  refs.replaceChildren();
  for (const ref of data.references || []) {
    const item = document.createElement("li");
    const row = document.createElement("div");
    row.className = "ref-row";
    const name = document.createElement("span");
    name.textContent = ref.filename;
    const score = document.createElement("strong");
    score.textContent = `${Number(ref.similarity_pct).toFixed(1)}%`;
    row.append(name, score);
    const bar = document.createElement("div");
    bar.className = "bar";
    const fill = document.createElement("span");
    const width = Math.max(0, Math.min(100, Number(ref.similarity_pct) || 0));
    fill.style.width = `${width}%`;
    bar.append(fill);
    item.append(row, bar);
    refs.append(item);
  }

  noteList(document.querySelector("#strengths"), data.strengths);
  noteList(document.querySelector("#fixes"), data.fixes);

  const drills = document.querySelector("#drills");
  drills.replaceChildren();
  for (const drill of data.drills || []) {
    const item = document.createElement("li");
    item.textContent = drill;
    drills.append(item);
  }
  if (!data.drills || !data.drills.length) {
    const item = document.createElement("li");
    item.textContent = "No drills listed.";
    drills.append(item);
  }

  const check = data.coachcheck || {};
  const grounding = check.grounding_score == null ? "—" : `${check.grounding_score}%`;
  document.querySelector("#grounding").textContent = grounding;
  const flagged = check.hallucinations_flagged || 0;
  const total = (check.claims || []).length;
  document.querySelector("#grounding-note").textContent = total
    ? `${total - flagged} of ${total} claims grounded`
    : "No claims to check.";

  const claims = document.querySelector("#claims");
  claims.replaceChildren();
  for (const claim of check.claims || []) {
    const item = document.createElement("li");
    const stamp = document.createElement("span");
    stamp.className = claim.is_grounded ? "stamp good" : "stamp bad";
    stamp.textContent = claim.is_grounded ? "Grounded" : "Correction";
    item.append(stamp);
    if (claim.timestamp) {
      const time = document.createElement("span");
      time.className = "time";
      time.textContent = claim.timestamp;
      item.append(time);
    }
    item.append(document.createTextNode(claim.original_claim || ""));
    if (!claim.is_grounded && claim.verification_response) {
      const correction = document.createElement("div");
      correction.textContent = claim.verification_response;
      item.append(correction);
    }
    claims.append(item);
  }
  if (!(check.claims || []).length) {
    const item = document.createElement("li");
    item.textContent = "CoachCheck did not extract any claims.";
    claims.append(item);
  }

  document.querySelector("#feedback-note").textContent = "";
  rating = 0;
  for (const button of document.querySelectorAll("#ratings button")) {
    button.classList.remove("selected");
  }
  activeJob = job.id;
}

for (const button of document.querySelectorAll("#ratings button")) {
  button.addEventListener("click", () => {
    rating = Number(button.dataset.rating);
    for (const other of document.querySelectorAll("#ratings button")) {
      other.classList.toggle("selected", other === button);
    }
  });
}

document.querySelector("#feedback-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const note = document.querySelector("#feedback-note");
  note.textContent = "";
  if (!rating) {
    note.textContent = "Pick a rating from 1 to 5.";
    return;
  }
  try {
    await api(`/api/jobs/${activeJob}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        rating,
        comment: document.querySelector("#comment").value,
      }),
    });
    note.textContent = "Saved with this report.";
  } catch (err) {
    note.textContent = err.message;
  }
});

document.querySelector("#another").addEventListener("click", async () => {
  const wasExample = viewingExample;
  viewingExample = false;
  if (wasExample && !authenticated) {
    show(gate);
    return;
  }
  document.querySelector("#upload-form").reset();
  document.querySelector("#upload-error").textContent = "";
  const me = await api("/api/me");
  authenticated = Boolean(me.authenticated);
  setQuota(me.remaining, me.limit);
  show(upload);
});

async function restore() {
  const base = workerBase();
  const health = await fetch(base + "/health", {
    credentials: base ? "include" : "same-origin",
  }).then((response) => response.json());
  if (!health.ready) {
    document.querySelector("#upload-error").textContent = "The boxing reference library is not indexed on this server yet.";
    document.querySelector("#analyze").disabled = true;
  }
  const current = await api("/api/jobs/current");
  if (current.job && (current.job.status === "running" || current.job.status === "queued" || current.job.status === "done")) {
    renderJob(current.job);
    return;
  }
  show(upload);
}

api("/api/me")
  .then((me) => {
    authenticated = Boolean(me.authenticated);
    if (!authenticated) {
      show(gate);
      return;
    }
    setQuota(me.remaining, me.limit);
    return restore();
  })
  .catch(() => show(gate));
