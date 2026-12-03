"use strict";
const $ = (id) => document.getElementById(id);
const node = (tag, value, cls) => {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = value;
  if (cls) element.className = cls;
  return element;
};
const show = (value) =>
  typeof value === "string" ? value : JSON.stringify(value, null, 2);
function definitionList(target, entries) {
  target.replaceChildren();
  for (const [label, value] of entries) {
    target.append(
      node("dt", label),
      node(
        "dd",
        Array.isArray(value)
          ? value.join(", ") || "None"
          : (show(value) ?? "Unavailable"),
      ),
    );
  }
}
async function request(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw Error(show(data.detail || response.statusText));
  return data;
}
let busy = false;
async function action(fn) {
  if (busy) return;
  busy = true;
  document.body.setAttribute("aria-busy", "true");
  $("notice").textContent = "";
  try {
    await fn();
  } catch (error) {
    $("notice").textContent = error.message;
  } finally {
    busy = false;
    document.body.removeAttribute("aria-busy");
  }
}
const labels = {
  hash: "SHA-256 checksum",
  signature: "Developer signature",
  sigstore: "Signature + transparency",
};
function badge(status) {
  const word = String(status || "Unavailable");
  const kind = /^(pass|passed|verified|valid)$/i.test(word)
    ? "pass"
    : /^(fail|failed|invalid|rejected)$/i.test(word)
      ? "fail"
      : "";
  return node("span", word.toUpperCase(), "badge " + kind);
}
function checkCard(id, result) {
  const card = node("article", undefined, "check");
  card.append(
    badge(result?.status),
    node("h3", labels[id]),
    node("p", result?.detail || "No verification result available."),
  );
  if (result?.evidence && Object.keys(result.evidence).length) {
    const details = node("details");
    details.append(
      node("summary", "Technical evidence"),
      node("pre", show(result.evidence)),
    );
    card.append(details);
  }
  return card;
}
let currentReport;
function render(state) {
  if (!state.report?.results)
    throw Error("The verifier returned an incomplete report.");
  const report = state.report;
  currentReport = report;
  $("scenario").value = state.scenario;
  $("scenarioTitle").textContent = report.title;
  $("scenarioDesc").textContent = report.description;
  $("release").textContent =
    (report.artifact_name || "Release") + " · " + report.version;
  $("checks").replaceChildren(
    ...Object.keys(labels).map((id) => checkCard(id, report.results[id])),
  );
  const policy = report.results.freshness;
  $("policy").replaceChildren(
    node("strong", "Freshness policy  "),
    badge(policy?.status),
    node("p", policy?.detail),
  );
  definitionList($("attackReport"), [
    [
      "Initial state",
      report.initial_state ||
        "Clean developer release and its published verification metadata.",
    ],
    ["Objective", report.objective],
    ["Modified", report.modified],
    ...(state.scenario === "clean" ? [] : [["Observed outcome", Object.entries(labels).map(([id, label]) => {
      const status = report.results[id].status;
      const outcome = {pass: "accepted the served bytes", fail: "rejected the served bytes"}[status] || "could not determine authenticity";
      return label + " " + outcome;
    }).join(". ") + "."]]),
    ["Trust assumption", report.assumption],
    ["Defense", report.defense],
  ]);
  definitionList($("raw"), [
    ["Original artifact", report.original_name],
    ["Original SHA-256", report.original_hash],
    ["Downloaded SHA-256", report.downloaded_hash],
    ["Published SHA-256", report.published_hash],
    ["Pinned key fingerprint", report.trusted_key],
    ["Advertised key fingerprint", report.advertised_key],
  ]);
  $("downloads").replaceChildren();
  for (const [key, label] of Object.entries({
    artifact: "Artifact",
    checksum: "Checksum",
    signature: "Signature",
    key: "Public key",
    bundle: "Bundle",
  })) {
    if (Array.isArray(state.artifacts) && !state.artifacts.includes(key))
      continue;
    if (
      state.artifacts &&
      !Array.isArray(state.artifacts) &&
      !state.artifacts[key]
    )
      continue;
    const anchor = node("a", label);
    anchor.href = "/download/" + key;
    anchor.download = "";
    $("downloads").append(anchor);
  }
  $("history").replaceChildren();
  const entries = state.history || [];
  if (!entries.length)
    $("history").append(node("p", "No recorded events yet."));
  for (const record of entries) {
    const block = node("article", undefined, "timeline");
    const title =
      [record.date || record.timestamp, record.action, record.scenario]
        .filter(Boolean)
        .join(" · ") || "Verification event";
    const details = node("details");
    details.append(node("summary", title), node("pre", show(record)));
    block.append(details);
    $("history").append(block);
  }
}
const post = (path) => request(path, { method: "POST" });
async function scenario(id) {
  const before = currentReport;
  render(await post("/api/scenarios/" + id));
  if (before) {
    $("beforeAfter").hidden = false;
    const list = node("dl");
    definitionList(
      list,
      Object.entries(labels).map(([key, label]) => [
        label,
        before.results[key].status + " → " + currentReport.results[key].status,
      ]),
    );
    $("delta").replaceChildren(
      node("h3", before.title + " → " + currentReport.title),
      list,
    );
  }
}
$("apply").onclick = () =>
  action(async () => {
    stopGuide();
    await scenario($("scenario").value);
  });
$("verify").onclick = () =>
  action(async () => {
    render(await post("/api/verify"));
    $("notice").textContent = "Verification complete.";
  });
$("reset").onclick = () =>
  action(async () => {
    render(await post("/api/reset"));
    stopGuide();
    $("beforeAfter").hidden = true;
    $("upload").reset();
    $("uploadResults").replaceChildren();
    $("consent").checked = false;
    $("sign").disabled = true;
    $("liveDetail").textContent = "";
    $("notice").textContent = "Original release restored.";
  });
$("upload").onsubmit = (e) => {
  e.preventDefault();
  action(async () => {
    const result = await request("/api/upload", {
      method: "POST",
      body: new FormData($("upload")),
    });
    $("uploadResults").replaceChildren(
      node("h3", "Uploaded file results"),
      ...Object.keys(labels).map((id) => checkCard(id, result.results[id])),
    );
  });
};
$("consent").onchange = () => {
  $("sign").disabled = !$("consent").checked;
};
$("sign").onclick = () =>
  action(async () => {
    if (!$("consent").checked) return;
    $("liveDetail").textContent =
      "Requesting live signing. Complete any authentication prompt on this computer.";
    try {
      const result = await post("/api/live-sign");
      $("liveDetail").textContent = show(result.detail || result);
      if (result.evidence)
        $("liveDetail").append(node("pre", show(result.evidence)));
      if (result.bundle) {
        const link = node("a", "Save signing bundle");
        link.href = URL.createObjectURL(
          new Blob([show(result.bundle)], { type: "application/json" }),
        );
        link.download = "live-release.sigstore.json";
        $("liveDetail").append(link);
      }
    } catch (error) {
      $("liveDetail").textContent = error.message;
    }
  });
const guideSteps = [
  [
    "clean",
    "Start with the original release",
    "Inspect the three verdicts. Each answers a different question about these exact bytes.",
  ],
  [
    "artifact",
    "Detect changed bytes",
    "Compare the downloaded digest with the checksum that remained on the server.",
  ],
  [
    "checksum",
    "Trust a checksum from a compromised server",
    "The server now publishes the digest of the replacement. Compare the checksum and signature verdicts.",
  ],
  [
    "signature",
    "Try the attacker’s signature",
    "The replacement has a real signature from a different key. Inspect the independently pinned fingerprint.",
  ],
  [
    "key",
    "Advertise a different public key",
    "Compare the published and pinned fingerprints. The verifier uses the independently registered developer key.",
  ],
  [
    "replay",
    "Replay a genuine older release",
    "Compare signature and inclusion evidence with the freshness verdict. Look at which version was served.",
  ],
  [
    "compromise",
    "Sign through a compromised key",
    "Inspect which checks accept the replacement. The local Ed25519 key and the CI signing identity are separate credentials.",
  ],
  [
    "tree",
    "Reconstruct a root",
    "Select a leaf, inspect the siblings, then change the entry and compare the reconstructed and checkpoint roots.",
  ],
];
let step = -1;
function stopGuide() {
  step = -1;
  $("guide").hidden = true;
  $("guideBtn").textContent = "Start guided demo →";
}
async function nextGuide() {
  const next = step + 1,
    [id, title, body] = guideSteps[next];
  if (id === "tree") {
    location.hash = "tree";
    stopGuide();
    return;
  }
  await scenario(id);
  step = next;
  $("guide").hidden = false;
  $("guideStep").textContent =
    "GUIDED DEMO · " + (step + 1) + " / " + guideSteps.length;
  $("guideTitle").textContent = title;
  $("guideBody").textContent = body;
  $("guideBtn").textContent = "Restart walkthrough";
}
$("guideBtn").onclick = () =>
  action(async () => {
    step = -1;
    await nextGuide();
  });
$("guideNext").onclick = () => action(nextGuide);
$("guideStop").onclick = stopGuide;
function navigate() {
  const name = location.hash.slice(1);
  const page = ["tree", "activity", "reference"].includes(name) ? name : "lab";
  document
    .querySelectorAll(".page")
    .forEach((section) => (section.hidden = section.id !== page));
  document.querySelectorAll("nav a").forEach((anchor) => {
    if (anchor.dataset.page === page)
      anchor.setAttribute("aria-current", "page");
    else anchor.removeAttribute("aria-current");
  });
  if (page === "tree")
    drawTree().catch((error) => ($("treeVerdict").textContent = error.message));
}
window.addEventListener("hashchange", navigate);
const entries = ["Release A", "Release B", "Release C", "Release D"];
let selected = 0,
  treeRevision = 0;
const hex = (bytes) =>
  Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
async function digest(prefix, ...parts) {
  const bytes = new Uint8Array(1 + parts.reduce((n, p) => n + p.length, 0));
  bytes[0] = prefix;
  let offset = 1;
  for (const part of parts) {
    bytes.set(part, offset);
    offset += part.length;
  }
  return new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
}
const leafHash = (label) => digest(0, new TextEncoder().encode(label));
async function drawTree() {
  const revision = ++treeRevision,
    index = selected;
  const leaves = await Promise.all(entries.map(leafHash));
  const parents = await Promise.all([
    digest(1, leaves[0], leaves[1]),
    digest(1, leaves[2], leaves[3]),
  ]);
  const root = await digest(1, ...parents);
  const leaf = await leafHash(
    entries[index] + ($("tamper").checked ? " (changed)" : ""),
  );
  const group = Math.floor(index / 2);
  const sibling = leaves[index ^ 1],
    aunt = parents[group ^ 1];
  const partial =
    index % 2 ? await digest(1, sibling, leaf) : await digest(1, leaf, sibling);
  const reconstructed = group
    ? await digest(1, aunt, partial)
    : await digest(1, partial, aunt);
  if (revision !== treeRevision) return;
  const map = $("treeMap");
  map.replaceChildren();
  for (const [level, hashes] of [
    [2, [root]],
    [1, parents],
    [0, leaves],
  ]) {
    const row = node("div", undefined, "treeRow");
    hashes.forEach((hash, i) => {
      const title =
        level === 2 ? "Root" : level === 1 ? "Parent " + (i + 1) : entries[i];
      const siblingNode =
        level === 1 ? i === (group ^ 1) : level === 0 && i === (index ^ 1);
      const item = node(
        level === 0 ? "button" : "div",
        title,
        "node " +
          (siblingNode
            ? "sibling"
            : level === 2 ||
                (level === 1 && i === group) ||
                (level === 0 && i === index)
              ? "selected"
              : ""),
      );
      item.append(node("code", hex(hash).slice(0, 8) + "…"));
      if (level === 0) {
        item.setAttribute("aria-pressed", String(i === index));
        item.onclick = () => {
          selected = i;
          drawTree().catch(
            (error) => ($("treeVerdict").textContent = error.message),
          );
        };
      }
      row.append(item);
    });
    map.append(row);
  }
  const equal = hex(reconstructed) === hex(root);
  $("treeVerdict").replaceChildren(
    badge(equal ? "pass" : "fail"),
    node(
      "p",
      equal
        ? "The reconstructed root matches the original tree root."
        : "Changing the selected entry produces a different root with the same sibling hashes.",
    ),
  );
  const list = node("dl");
  definitionList(list, [
    ["Selected leaf", hex(leaf)],
    ["Sibling " + (index % 2 ? "on left" : "on right"), hex(sibling)],
    ["Rebuilt parent", hex(partial)],
    ["Parent sibling " + (group ? "on left" : "on right"), hex(aunt)],
    ["Rebuilt root", hex(reconstructed)],
    ["Original root", hex(root)],
  ]);
  $("proof").replaceChildren(
    node(
      "p",
      "Leaf = SHA-256(0x00 ∥ UTF-8 entry). Parent = SHA-256(0x01 ∥ left hash ∥ right hash). The ∥ symbol means concatenate the bytes.",
    ),
    list,
  );
}
$("tamper").onchange = () =>
  drawTree().catch((error) => ($("treeVerdict").textContent = error.message));
navigate();
action(async () => render(await request("/api/state")));
