const $ = (s) => document.querySelector(s);
const esc = (t) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// Small, safe Markdown renderer (headings, bold, lists, tables, paragraphs).
function md(src) {
  const inline = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/`(.+?)`/g, "<code>$1</code>");
  const lines = src.split("\n"), out = [];
  let list = false, i = 0;
  const closeList = () => { if (list) { out.push("</ul>"); list = false; } };
  while (i < lines.length) {
    const l = lines[i];
    if (/^\s*\|.*\|\s*$/.test(l) && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1] || "")) {
      closeList();
      const cells = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));
      let html = "<table><thead><tr>" + cells(l).map((c) => `<th>${c}</th>`).join("") + "</tr></thead><tbody>";
      i += 2;
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) {
        html += "<tr>" + cells(lines[i]).map((c) => `<td>${c}</td>`).join("") + "</tr>"; i++;
      }
      out.push(html + "</tbody></table>"); continue;
    }
    const h = l.match(/^(#{1,4})\s+(.*)/);
    if (h) { closeList(); const n = Math.min(h[1].length + 1, 4); out.push(`<h${n}>${inline(h[2])}</h${n}>`); }
    else if (/^\s*[-*]\s+/.test(l)) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(l.replace(/^\s*[-*]\s+/, ""))}</li>`); }
    else if (/^\s*\d+\.\s+/.test(l)) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(l.replace(/^\s*\d+\.\s+/, ""))}</li>`); }
    else if (l.trim() === "") closeList();
    else { closeList(); out.push(`<p>${inline(l)}</p>`); }
    i++;
  }
  closeList();
  return out.join("");
}

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
}
const chips = (el, tools) => { el.innerHTML = tools.map((t) => `<span class="chip mcp">MCP · ${esc(t)}</span>`).join(""); };
let lang = localStorage.getItem("lang") || "zh-Hant";
if (!I18N[lang]) lang = "zh-Hant";
const t = (k) => I18N[lang][k];
let curTab = "deals";
const hint = () => LANG_HINT[lang];

function applyLang(next) {
  const prev = lang; lang = next; localStorage.setItem("lang", lang);
  document.documentElement.lang = lang;
  document.title = t("title");
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-q]").forEach((el) => { el.dataset.q = t(el.dataset.i18nQ); });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
  document.querySelectorAll("[data-i18n-value]").forEach((el) => {
    const old = I18N[prev][el.dataset.i18nValue];
    if (!el.value || el.value === old) el.value = t(el.dataset.i18nValue);
  });
  document.querySelectorAll(".lang").forEach((b) => b.classList.toggle("active", b.dataset.lang === lang));
  $("#hero-title").textContent = t(`hero_${curTab}_t`);
  $("#hero-sub").textContent = t(`hero_${curTab}_s`);
  $("#diff-table").innerHTML = `<thead><tr><th></th><th>Prompt Agent</th><th>Hosted Agent</th></tr></thead><tbody>` +
    t("diff").map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("") + "</tbody>";
  const logos = { "HTML5": "html5", "Azure App Service": "appservice", "Microsoft Foundry": "foundry-agent", "Model Context Protocol": "modelcontextprotocol", "Playwright": "playwright" };
  $("#arch-table").innerHTML = `<thead><tr>${t("arch_cols").map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>` +
    t("arch_rows").map((r) => {
      const key = Object.keys(logos).find((k) => r[1].startsWith(k));
      const img = key ? `<img src="assets/logos/${logos[key]}.svg" alt="">` : "";
      return `<tr><td>${esc(r[0])}</td><td class="logo-cell">${img}${esc(r[1])}</td><td>${esc(r[2])}</td></tr>`;
    }).join("") + "</tbody>";
  $("#arch-download").href = `assets/architecture-${lang}.png`;
  const fr = $("#arch-frame"), want = `arch/diagram.html?live=1&lang=${lang}`;
  if (!fr.getAttribute("src").endsWith(want)) fr.src = want;
  $("#flow-steps").innerHTML = t("flow_steps").map((x) => `<li>${esc(x)}</li>`).join("");
  fitArch();
  if (curTab === "eval") loadEval();
  if (prev !== lang) loadDeals();
}
function fitArch() {
  const w = $("#arch-wrap"); if (!w.clientWidth) return;
  const k = w.clientWidth / 1600;
  $("#arch-frame").style.transform = `scale(${k})`; w.style.height = 1040 * k + "px";
}
window.addEventListener("resize", fitArch);
document.querySelectorAll(".lang").forEach((b) => b.addEventListener("click", () => applyLang(b.dataset.lang)));

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === b));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === "panel-" + b.dataset.tab));
  curTab = b.dataset.tab;
  setTimeout(fitArch, 0);
  $("#hero-title").textContent = t(`hero_${curTab}_t`);
  $("#hero-sub").textContent = t(`hero_${curTab}_s`);
  if (b.dataset.tab === "eval") loadEval();
}));

async function loadDeals(refresh = false) {
  const out = $("#deals-out"), btn = $("#deals-refresh");
  out.innerHTML = `<div class="loading">${t("loading_deals")}</div>`;
  btn.disabled = true;
  try {
    const d = await api(`/api/deals?lang=${lang}` + (refresh ? "&refresh=true" : ""));
    out.innerHTML = md(d.answer);
    chips($("#deals-tools"), d.tools || []);
    $("#deals-meta").textContent = `${d.date} · ${d.cached ? t("cached") : t("fresh")}`;
    out.dataset.state = "done";
  } catch (e) { out.innerHTML = `<div class="err">${t("load_fail")}${esc(e.message)}</div>`; out.dataset.state = "error"; }
  btn.disabled = false;
}
$("#deals-refresh").addEventListener("click", () => loadDeals(true));

$("#prompt-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = $("#prompt-out"), btn = e.target.querySelector("button");
  out.dataset.state = "loading"; btn.disabled = true;
  out.innerHTML = `<div class="loading">${t("thinking")}</div>`; $("#prompt-tools").innerHTML = "";
  try {
    const d = await api("/api/prompt-agent", { input: $("#prompt-input").value + hint() });
    out.innerHTML = md(d.answer); chips($("#prompt-tools"), d.tools || []);
    window.__lastPrompt = d; out.dataset.state = "done";
  } catch (err) { out.innerHTML = `<div class="err">${esc(err.message)}</div>`; out.dataset.state = "error"; }
  btn.disabled = false;
});

document.querySelectorAll("#city-chips button").forEach((b) => b.addEventListener("click", () => { $("#hosted-input").value = b.dataset.q; }));

$("#hosted-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = $("#hosted-out"), flow = $("#hosted-flow"), btn = e.target.querySelector("button");
  out.dataset.state = "loading"; btn.disabled = true; flow.innerHTML = "";
  out.innerHTML = `<div class="loading">${t("loading_hosted")}</div>`;
  try {
    const d = await api("/api/hosted-agent", { input: $("#hosted-input").value + hint() });
    flow.innerHTML = (d.trace || []).filter((x) => ["start", "tool"].includes(x.kind)).map((x) =>
      `<div class="step ${x.kind}"><b>${esc(x.agent)}</b><span>${x.kind === "tool" ? "🔧 " + esc(x.name) : I18N[lang].start}</span></div>`).join("");
    out.innerHTML = md(d.answer);
    window.__lastHosted = d; out.dataset.state = "done";
  } catch (err) { out.innerHTML = `<div class="err">${esc(err.message)}</div>`; out.dataset.state = "error"; }
  btn.disabled = false;
});

async function loadEval() {
  const el = $("#eval-out");
  const d = await api("/api/eval-results");
  const names = { prompt_agent: "Prompt Agent", hosted_agent: "Hosted Agent" };
  el.innerHTML = Object.entries(names).map(([k, label]) => {
    const s = d[k];
    if (!s) return `<div class="eval-card"><h4>${label}</h4><p class="muted">${t("eval_none")} <code>python evals/run_eval.py</code></p></div>`;
    return `<div class="eval-card" data-agent="${k}"><h4>${label}</h4>
      <div class="metric"><span>${t("eval_cases")}</span><b>${s.cases}</b></div>
      ${Object.entries(s.metrics).map(([m, v]) => `<div class="metric"><span>${esc(m)}</span><b>${typeof v === "number" ? v.toFixed(2) : esc(String(v))}</b></div>`).join("")}
      ${s.foundry_url ? `<p><a href="${esc(s.foundry_url)}" target="_blank" rel="noopener">${t("eval_open")}</a></p>` : ""}</div>`;
  }).join("");
}

applyLang(lang);
loadDeals();
