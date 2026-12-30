// Lógica de la página: filtros, tarjetas y copiar la configuración.
const NIVEL = { practicante: "practicante", junior: "junior", semi_senior: "semi senior", senior: "senior", lider: "lead", gerencia: "gerencia" };
const MOD = { remoto: "remoto", hibrido: "híbrido", presencial: "presencial" };
const $ = (id) => document.getElementById(id);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const segura = (u) => /^https:\/\//.test(u || "") ? u : "#";
let DATOS = null, mostrar = 25;

function hace(d) { return d === null ? "" : d === 0 ? "hoy" : d === 1 ? "hace 1 día" : `hace ${d} días`; }

function pintar() {
  const f = { q: $("q").value, ciudad: $("ciudad").value, area: $("area").value, nivel: $("nivel").value,
              dias: +$("dias").value || 0, salario: $("salario").checked };
  const res = EmpleosTech.buscar(DATOS.vacantes, f);
  const remotas = res.filter((r) => r.v.modalidad === "remoto").length;
  const conSal = res.filter((r) => r.v.salario).length;
  const emp = new Set(res.map((r) => r.v.empresa)).size;
  $("stats").innerHTML = [
    [res.length, "vacantes"], [emp, "empresas"], [res.length ? Math.round(100 * remotas / res.length) + " %" : "—", "remotas"],
    [res.length ? Math.round(100 * conSal / res.length) + " %" : "—", "publican salario"],
  ].map(([n, t]) => `<div class="stat"><b>${n}</b><small>${t}</small></div>`).join("");
  if (!res.length) {
    $("lista").innerHTML = '<div class="vacio">No hay vacantes con esos filtros. Prueba con menos palabras o en inglés: los títulos casi siempre están en inglés.</div>';
    $("mas").hidden = true; $("habil").textContent = ""; return;
  }
  $("lista").innerHTML = res.slice(0, mostrar).map(({ v, d, remotoExtra }) => {
    const lugar = v.remoto_latam ? "remoto LATAM" : v.lugar;
    const tags = [];
    if (v.modalidad && MOD[v.modalidad]) tags.push(`<span class="tag${v.modalidad === "remoto" ? " r" : ""}">${MOD[v.modalidad]}</span>`);
    if (NIVEL[v.nivel]) tags.push(`<span class="tag">${NIVEL[v.nivel]}</span>`);
    if (v.pide_ingles) tags.push('<span class="tag">inglés</span>');
    v.habilidades.slice(0, 6).forEach((h) => tags.push(`<span class="tag">${esc(h)}</span>`));
    return `<article class="vac"><h3><a href="${esc(segura(v.url))}" target="_blank" rel="noopener noreferrer nofollow">${esc(v.titulo)}</a></h3>
      <div class="meta">${esc(v.empresa)} · ${esc(lugar)}${remotoExtra ? " (remota)" : ""} · ${hace(d)}</div>
      ${v.salario ? `<div class="sal">${esc(v.salario)}</div>` : ""}
      <div class="tags">${tags.join("")}</div></article>`;
  }).join("");
  $("mas").hidden = res.length <= mostrar;
  const cuenta = {};
  res.forEach((r) => r.v.habilidades.forEach((h) => (cuenta[h] = (cuenta[h] || 0) + 1)));
  const top = Object.entries(cuenta).sort((a, b) => b[1] - a[1]).slice(0, 8);
  $("habil").textContent = top.length ? "Lo más pedido en estas vacantes: " + top.map(([h, c]) => `${h} ${Math.round(100 * c / res.length)} %`).join(", ") : "";
}

fetch("vacantes-web.json").then((r) => r.json()).then((d) => {
  DATOS = d;
  const f = new Date(d.generado);
  $("fecha").textContent = `Datos leídos el ${f.toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" })} de los portales de ${d.empresas} empresas. Se actualizan cada día.`;
  pintar();
}).catch(() => { $("lista").innerHTML = '<div class="vacio">No pude cargar las vacantes. Intenta de nuevo en un rato.</div>'; });

["q", "ciudad", "area", "nivel", "dias", "salario"].forEach((id) => $(id).addEventListener("input", () => { mostrar = 25; if (DATOS) pintar(); }));
$("mas").addEventListener("click", () => { mostrar += 25; pintar(); });
$("copiar").addEventListener("click", () => navigator.clipboard.writeText($("config").textContent).then(() => ($("copiar").textContent = "Copiado")).catch(() => ($("copiar").textContent = "Selecciona y copia")));
