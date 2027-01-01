"use strict";
const $ = id => document.getElementById(id);
const base = new URL("..", location.href).href, manifest = base + "manifest.json";
$("install").href = manifest.replace(/^https?:/, "stremio:");
$("copy").onclick = async () => { try { await navigator.clipboard.writeText(manifest); $("copy").textContent = "Copied"; } catch { prompt("Addon address", manifest); } };
fetch(base + "stats.json").then(r => r.json()).then(s => { $("count").textContent = `${s.films} films, ${s.plays} plays and TV films, ${s.series} series and ${s.kids} kids' shows. List refreshed ${new Date(s.updated).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" })}.`; }).catch(() => {});
/* Search: Stremio cannot search a list hosted as plain files, so it happens here and opens the title in the app. */
const fold = t => t.toLowerCase().replace(/[\u064b-\u0652\u0640]/g, "").replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/ؤ/g, "و").replace(/ئ/g, "ي");
const short = n => n >= 1e6 ? +(n / 1e6).toFixed(1) + " مليون" : n >= 1e3 ? Math.round(n / 1e3) + " ألف" : String(n);
let titles = null;
async function find() {
  const words = fold($("q").value).split(/\s+/).filter(Boolean), ul = $("found"); ul.textContent = ""; $("qnote").textContent = "";
  if (words.join("").length < 2) return;
  try { titles = titles || (await (await fetch(base + "index.json")).json()).map(x => Object.assign(x, { n: fold(x[2]), c: fold(x[3] || "") })); }
  catch { $("qnote").textContent = "The list did not load. Check your connection and type again."; return; }
  const hit = titles.filter(x => words.every(w => x.n.includes(w) || x.c.includes(w))).sort((a, b) => words.every(w => b.n.includes(w)) - words.every(w => a.n.includes(w)) || b[4] - a[4]);
  if (!hit.length) $("qnote").textContent = "No match. Try one word of the name.";
  else if (hit.length > 40) $("qnote").textContent = `Showing 40 of ${hit.length}. Add a word to narrow it down.`;
  for (const [id, t, name, cast, views] of hit.slice(0, 40)) {
    const li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("b"), s = document.createElement("span");
    a.href = t === "m" ? `stremio:///detail/movie/${id}/${id}` : `stremio:///detail/series/${id}`;
    b.textContent = name; s.textContent = (t === "m" ? "فيلم أو مسرحية" : "مسلسل") + (cast ? "، " + cast : "") + "، " + short(views) + " مشاهدة"; a.append(b, s); li.append(a); ul.append(li);
  }
}
let typing; $("q").oninput = () => { clearTimeout(typing); typing = setTimeout(find, 180); };
