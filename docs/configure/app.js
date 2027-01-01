"use strict";
const API = "https://api.strem.io/api/", LINK = "https://link.stremio.com/api/v2/";
const $ = id => document.getElementById(id);
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch { return false; } },
  del(k) { try { localStorage.removeItem(k); } catch {} }
};
let key = store.get("upd.key"), rows = [], account = [], busy = false, polling = 0;

/* ---------- Stremio account ---------- */
async function api(method, body) {
  const r = await fetch(API + method, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json();
  if (d.error) { const e = new Error(d.error.message || "Stremio refused the request"); e.code = d.error.code; throw e; }
  return d.result;
}
async function readAddons() {
  const r = await api("addonCollectionGet", { type: "AddonCollectionGet", authKey: key, update: true });
  if (!r || !Array.isArray(r.addons)) throw new Error("Stremio sent no addon list");
  return r.addons;
}

/* ---------- Compare ---------- */
// Same text for the same manifest, whatever order the server lists its fields in.
function canon(v) {
  if (Array.isArray(v)) return "[" + v.map(canon).join() + "]";
  if (v && typeof v === "object")
    return "{" + Object.keys(v).sort().filter(k => v[k] !== undefined && v[k] !== null).map(k => JSON.stringify(k) + ":" + canon(v[k])).join() + "}";
  return JSON.stringify(v);
}
// Stremio's service drops or fills in some fields, so only fields that matter to the person decide "changed".
const FIELDS = ["version", "name", "description", "logo", "background", "types", "resources", "idPrefixes", "catalogs", "addonCatalogs", "behaviorHints"];
function tidy(m) {
  const o = {};
  for (const f of FIELDS) {
    let v = m[f];
    if (v === undefined || v === null || v === "" || (Array.isArray(v) && !v.length)) continue;
    if (f === "behaviorHints") { v = Object.fromEntries(Object.entries(v).filter(([, x]) => x)); if (!Object.keys(v).length) continue; }
    if (f === "catalogs" || f === "addonCatalogs") v = v.map(c => ({ type: c.type, id: c.id, name: c.name, genres: (c.extra || []).filter(e => e.name === "genre").flatMap(e => e.options || []).concat(c.extra ? [] : c.genres || []), extra: (c.extra || []).map(e => e.name).sort() }));
    o[f] = v;
  }
  return canon(o);
}
// Stremio may store a manifest slightly differently from how the server sends it. Remembering what was last
// applied stops the same addon from asking for the same update again.
const mark = m => { let h = 5381; for (const ch of canon(m)) h = (h * 33 ^ ch.charCodeAt(0)) >>> 0; return m.version + ":" + h; };
const applied = url => (store.get("upd.applied") || {})[url];
const valid = m => m && typeof m.id === "string" && typeof m.version === "string" && typeof m.name === "string" && Array.isArray(m.resources) && Array.isArray(m.types);

async function live(url) {
  for (let i = 0; i < 2; i++) {
    const c = new AbortController(), t = setTimeout(() => c.abort(), i ? 45000 : 15000); // free servers can take a while to wake up
    try {
      const r = await fetch(url, { signal: c.signal, cache: "no-store", credentials: "omit" });
      if (r.ok) return await r.json();
      if (r.status < 500) throw new Error("gone");
    } catch (e) { if (e.message === "gone") break; }
    finally { clearTimeout(t); }
  }
  return null;
}

/* ---------- Screen ---------- */
function say(head, sub) { $("head").textContent = head; $("sub").textContent = sub || ""; $("sub").hidden = !sub; }
function button(text, fn) { const b = $("main"); b.hidden = !text; b.textContent = text || ""; b.onclick = fn || null; b.disabled = false; }
const plural = n => n === 1 ? "1 addon" : n + " addons";
function stateText(r) {
  const a = "version " + r.old.version;
  return {
    wait: "Checking",
    update: r.now && r.now.version !== r.old.version ? `Update ready: ${r.old.version} to ${r.now.version}` : "Update ready: new details, same version " + r.old.version,
    current: "Up to date, " + a,
    done: "Updated, version " + (r.now || r.old).version,
    down: "Its server did not answer. Kept as it is, " + a,
    odd: "A different addon now answers at this address. Kept as it is, " + a,
    local: "Part of the Stremio app, nothing to check"
  }[r.state];
}
function draw() {
  const ul = $("list"); ul.textContent = "";
  for (const r of rows) {
    const li = document.createElement("li"); li.className = r.state;
    let pic;
    if (/^https:/.test(r.old.logo || "")) { pic = new Image(); pic.alt = ""; pic.loading = "lazy"; pic.src = r.old.logo; pic.onerror = () => { const s = document.createElement("span"); s.className = "blank"; pic.replaceWith(s); }; }
    else { pic = document.createElement("span"); pic.className = "blank"; }
    const n = document.createElement("span"); n.className = "name"; n.dir = "auto"; n.textContent = r.old.name;
    const s = document.createElement("span"); s.className = "state"; s.textContent = stateText(r);
    li.append(pic, n, s); ul.append(li);
  }
  $("undo").hidden = !(store.get("upd.backups") || []).length;
}

/* ---------- Check and update ---------- */
async function check() {
  if (busy) return; busy = true;
  $("link").hidden = true; $("tools").hidden = false; button("");
  say("Checking your addons", "This can take up to a minute if an addon's server is asleep.");
  try {
    account = await readAddons();
  } catch (e) {
    busy = false;
    if (e.code === 1) { forget(); return say("Sign in again", "Stremio ended the last session."), button("Sign in with Stremio", signIn); }
    say("Could not reach Stremio", "Check your connection and try again."); return button("Try again", check);
  }
  rows = account.map(a => ({ url: a.transportUrl, old: a.manifest, state: /^https:\/\/.*manifest\.json$/.test(a.transportUrl) ? "wait" : "local" }));
  draw();
  await Promise.all(rows.filter(r => r.state === "wait").map(async r => {
    const m = await live(r.url);
    r.now = m;
    r.state = !m ? "down" : !valid(m) ? "down" : m.id !== r.old.id ? "odd" : tidy(m) === tidy(r.old) || (m.version === r.old.version && applied(r.url) === mark(m)) ? "current" : "update";
    draw();
  }));
  busy = false; summary();
}
function summary() {
  const n = rows.filter(r => r.state === "update").length, d = rows.filter(r => r.state === "down").length, o = rows.filter(r => r.state === "odd").length;
  const rest = [d ? plural(d) + " did not answer" : "", o ? plural(o) + " changed owner or address" : ""].filter(Boolean).join(", ");
  if (n) { say(plural(n) + (n === 1 ? " needs updating" : " need updating"), rest ? rest + ". Those stay as they are." : "Everything else is up to date."); button("Update " + plural(n), update); }
  else { say(d || o ? "Nothing to update" : "All " + rows.length + " addons are up to date", rest ? rest + ". Those stay as they are." : ""); button(""); }
}
async function update() {
  if (busy) return; busy = true; $("main").disabled = true; $("main").textContent = "Updating";
  try {
    const fresh = await readAddons(); // read again so nothing changed on another device is lost
    const backups = store.get("upd.backups") || [];
    backups.unshift({ at: new Date().toISOString(), addons: fresh });
    if (!store.set("upd.backups", backups.slice(0, 5)) && !store.set("upd.backups", backups.slice(0, 1))) { saveFile(fresh); }
    const ready = new Map(rows.filter(r => r.state === "update").map(r => [r.url, r]));
    const next = fresh.map(a => ready.has(a.transportUrl) && ready.get(a.transportUrl).now.id === a.manifest.id ? { ...a, manifest: ready.get(a.transportUrl).now } : a);
    await put(next);
    const after = await readAddons(), by = new Map(after.map(a => [a.transportUrl, a]));
    const memo = store.get("upd.applied") || {};
    let ok = 0;
    for (const [u, r] of ready) { const a = by.get(u); if (a && a.manifest.version === r.now.version) { r.state = "done"; ok++; memo[u] = mark(r.now); } }
    store.set("upd.applied", memo);
    busy = false; draw();
    if (ok === ready.size) say("Updated " + plural(ok), "Restart Stremio on your TV and phone to see the changes."), button("");
    else say("Updated " + ok + " of " + ready.size, "Check again to retry the rest."), button("Check again", check);
  } catch (e) { busy = false; say("Nothing was changed", "Stremio answered: " + e.message); button("Try again", check); }
}
async function put(addons) {
  const r = await api("addonCollectionSet", { type: "AddonCollectionSet", authKey: key, addons });
  if (r && r.success === false) throw new Error("the list was not saved");
}
async function undo() {
  const b = store.get("upd.backups") || []; if (!b.length || busy) return;
  const when = new Date(b[0].at).toLocaleString();
  if (!confirm("Put your addon list back to how it was on " + when + "? Addons you added since then will be removed.")) return;
  busy = true;
  try { await put(b[0].addons); store.set("upd.backups", b.slice(1)); store.del("upd.applied"); busy = false; await check(); }
  catch (e) { busy = false; say("Could not undo", "Stremio answered: " + e.message); }
}
function saveFile(addons) {
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(addons, null, 1)], { type: "application/json" }));
  a.download = "stremio-addons-backup.json"; document.body.append(a); a.click(); a.remove();
}

/* ---------- Sign in with a code: the password is only ever typed at Stremio ---------- */
async function signIn() {
  button("");
  try {
    const d = await (await fetch(LINK + "create?type=Create")).json(), r = d.result;
    if (!r || !r.success || !/^https:\/\/link\.stremio\.com\//.test(r.link)) throw new Error();
    $("code").textContent = r.code; $("open").href = r.link; $("link").hidden = false;
    $("linknote").textContent = "Waiting for your approval.";
    say("Approve the code in Stremio", "");
    poll(r.code, ++polling, Date.now() + 5 * 60000);
  } catch { say("Could not get a sign-in code", "Check your connection and try again."); button("Try again", signIn); }
}
async function poll(code, me, until) {
  while (me === polling && Date.now() < until) {
    await new Promise(r => setTimeout(r, 2500));
    try {
      const d = await (await fetch(LINK + "read?type=Read&code=" + encodeURIComponent(code), { cache: "no-store" })).json();
      if (me !== polling) return;
      if (d.result && d.result.success && d.result.authKey) { key = d.result.authKey; store.set("upd.key", key); return check(); }
    } catch {}
  }
  if (me === polling) { $("link").hidden = true; say("The code expired", "Get a new one to sign in."); button("Get a new code", signIn); }
}
function forget() { key = null; store.del("upd.key"); rows = []; draw(); $("tools").hidden = true; }
async function signOut() {
  const k = key; forget(); say("Signed out", "Your backups stay in this browser."); button("Sign in with Stremio", signIn);
  try { await api("logout", { type: "Logout", authKey: k }); } catch {}
}

/* ---------- Start ---------- */
const base = new URL("..", location.href).href, manifest = base + "manifest.json";
$("install").href = manifest.replace(/^https?:/, "stremio:");
$("copy").onclick = async () => { try { await navigator.clipboard.writeText(manifest); $("copy").textContent = "Copied"; } catch { prompt("Addon address", manifest); } };
fetch(base + "stats.json").then(r => r.json()).then(s => { $("count").textContent = `${s.films} films, ${s.plays} plays and TV films, ${s.series} series and ${s.kids} kids' shows. List refreshed ${new Date(s.updated).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" })}.`; }).catch(() => {});
/* Search: Stremio cannot search a list hosted as plain files, so it happens here and opens the title in the app. */
const fold = t => t.toLowerCase().replace(/[\u064b-\u0652\u0640]/g, "").replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/ؤ/g, "و").replace(/ئ/g, "ي");
let titles = null;
async function find() {
  const words = fold($("q").value).split(/\s+/).filter(Boolean), ul = $("found"); ul.textContent = ""; $("qnote").textContent = "";
  if (words.join("").length < 2) return;
  try { titles = titles || (await (await fetch(base + "index.json")).json()).map(x => [...x, fold(x[2]), fold(x[3] || "")]); }
  catch { $("qnote").textContent = "The list did not load. Check your connection and type again."; return; }
  const hit = titles.filter(x => words.every(w => x[4].includes(w) || x[5].includes(w))).sort((a, b) => words.every(w => b[4].includes(w)) - words.every(w => a[4].includes(w)));
  if (!hit.length) $("qnote").textContent = "No match. Try one word of the name.";
  else if (hit.length > 40) $("qnote").textContent = `Showing 40 of ${hit.length}. Add a word to narrow it down.`;
  for (const [id, t, name, cast] of hit.slice(0, 40)) {
    const li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("b"), s = document.createElement("span");
    a.href = t === "m" ? `stremio:///detail/movie/${id}/${id}` : `stremio:///detail/series/${id}`;
    b.textContent = name; s.textContent = (t === "m" ? "فيلم أو مسرحية" : "مسلسل") + (cast ? "، " + cast : ""); a.append(b, s); li.append(a); ul.append(li);
  }
}
let typing; $("q").oninput = () => { clearTimeout(typing); typing = setTimeout(find, 180); };
$("recheck").onclick = check; $("undo").onclick = undo; $("out").onclick = signOut;
$("save").onclick = () => saveFile(account);
if (key) check(); else button("Sign in with Stremio", signIn);
