// Lógica de la página: filtros, tarjetas y copiar la configuración.
const NIVEL = { practicante: "practicante", junior: "junior", semi_senior: "semi senior", senior: "senior", lider: "lead", gerencia: "gerencia" };
const MOD = { remoto: "remoto", hibrido: "híbrido", presencial: "presencial" };
const $ = (id) => document.getElementById(id);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const segura = (u) => /^https:\/\//.test(u || "") ? u : "#";
const de = (tabla, k) => (Object.hasOwn(tabla, k) ? tabla[k] : "");
// Quita los caracteres invisibles y de dirección de texto (RTL) que pueden desordenar o disfrazar lo que se ve.
const INVISIBLES = /[\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF]/g;
const txt = (x) => (typeof x === "string" ? x : typeof x === "number" ? String(x) : "").replace(INVISIBLES, "");
const lista = (x) => (Array.isArray(x) ? x.map(txt).filter(Boolean) : []);
// Los datos vienen de los portales de las empresas: se revisa cada vacante para que un campo raro no deje la página en blanco.
function limpiar(v) {
  if (!v || typeof v !== "object" || !txt(v.titulo)) return null;
  return { titulo: txt(v.titulo), empresa: txt(v.empresa), lugar: txt(v.lugar), url: txt(v.url), salario: txt(v.salario) || null,
    modalidad: txt(v.modalidad), nivel: txt(v.nivel), area: txt(v.area), habilidades: lista(v.habilidades), ciudades: lista(v.ciudades),
    fecha: /^\d{4}-\d{2}-\d{2}$/.test(v.fecha) ? v.fecha : null, pide_ingles: v.pide_ingles === true, remoto_latam: v.remoto_latam === true };
}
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
  if (!DATOS.vacantes.length) {
    $("lista").innerHTML = '<div class="vacio">Hoy no hay vacantes para mostrar. Vuelve mañana: los datos se actualizan cada día.</div>';
    $("mas").hidden = true; $("habil").textContent = ""; return;
  }
  if (!res.length) {
    const viejas = res.ocultas ? ` Hay ${res.ocultas} que coinciden pero llevan más de 90 días publicadas, así que no las muestro.` : "";
    $("lista").innerHTML = '<div class="vacio">No hay vacantes con esos filtros. Prueba con menos palabras o en inglés: los títulos casi siempre están en inglés.' + viejas + '</div>';
    $("mas").hidden = true; $("habil").textContent = ""; return;
  }
  $("lista").innerHTML = res.slice(0, mostrar).map(({ v, d, remotoExtra }) => {
    const lugar = v.remoto_latam ? "remoto LATAM" : v.lugar;
    const tags = [];
    if (de(MOD, v.modalidad)) tags.push(`<span class="tag${v.modalidad === "remoto" ? " r" : ""}">${de(MOD, v.modalidad)}</span>`);
    if (de(NIVEL, v.nivel)) tags.push(`<span class="tag">${de(NIVEL, v.nivel)}</span>`);
    if (v.pide_ingles) tags.push('<span class="tag">inglés</span>');
    v.habilidades.slice(0, 6).forEach((h) => tags.push(`<span class="tag">${esc(h)}</span>`));
    return `<article class="vac"><h3><a href="${esc(segura(v.url))}" target="_blank" rel="noopener noreferrer nofollow">${esc(v.titulo)}</a></h3>
      <div class="meta">${esc(v.empresa)} · ${esc(lugar)}${remotoExtra === true ? " (remota)" : ""} · ${hace(d)}</div>
      ${v.salario ? `<div class="sal">${esc(v.salario)}</div>` : ""}
      <div class="tags">${tags.join("")}</div></article>`;
  }).join("");
  $("mas").hidden = res.length <= mostrar;
  const cuenta = {};
  res.forEach((r) => r.v.habilidades.forEach((h) => (cuenta[h] = (cuenta[h] || 0) + 1)));
  const top = Object.entries(cuenta).sort((a, b) => b[1] - a[1]).slice(0, 8);
  $("habil").textContent = top.length ? "Lo más pedido en estas vacantes: " + top.map(([h, c]) => `${h} ${Math.round(100 * c / res.length)} %`).join(", ") : "";
}

fetch("vacantes-web.json").then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).then((d) => {
  if (!d || !Array.isArray(d.vacantes)) throw new Error("formato");
  DATOS = { vacantes: d.vacantes.map(limpiar).filter(Boolean) };
  const f = new Date(d.generado), cuando = isNaN(f) ? "" : ` el ${f.toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric", timeZone: "America/Bogota" })}`;
  const de_ = Number.isInteger(d.empresas) && d.empresas > 0 ? ` de los portales de ${d.empresas} empresas` : "";
  $("fecha").textContent = `Datos leídos${cuando}${de_}. Se actualizan cada día.`;
  pintar();
}).catch(() => {
  DATOS = null; $("stats").innerHTML = ""; $("mas").hidden = true; $("habil").textContent = "";
  $("lista").innerHTML = '<div class="vacio">No pude cargar las vacantes. Intenta de nuevo en un rato.</div>';
});

["q", "ciudad", "area", "nivel", "dias", "salario"].forEach((id) => $(id).addEventListener("input", () => { mostrar = 25; if (DATOS) pintar(); }));
$("mas").addEventListener("click", () => { mostrar += 25; pintar(); });
$("copiar").addEventListener("click", () => navigator.clipboard.writeText($("config").textContent).then(() => ($("copiar").textContent = "Copiado")).catch(() => ($("copiar").textContent = "Selecciona y copia")));
