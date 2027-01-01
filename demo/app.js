// Búsqueda de la página: la misma lógica del servidor MCP (las tablas salen de indice.py, en tablas.js),
// sobre los datos ya limpios de vacantes-web.json.
(function (raiz) {
  const T = raiz.EmpleosTablas || (typeof require !== "undefined" ? require("./tablas.js") : {});
  const sinTildes = (t) => (t || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const STOP = new Set(T.STOP), SOLO_TITULO = new Set(T.SOLO_TITULO), USD = new Set(T.USD), SALARIO = new Set(T.SALARIO);
  const RE_NIVEL = { practicante: /\bintern(ship)?\b|practicante|pasant|aprendiz|trainee/, junior: /\bjunior\b|\bjr\b|entry/,
    semi_senior: /semi ?-?senior|\bssr\b|\bmid\b|\bmiddle\b/, senior: /(^|[^-])\bsenior\b|\bsr\b/, lider: /\bstaff\b|\bprincipal\b|\blead\b|\blider\b/ };
  const RE_MODA_IA = /\(?\bai[- ](native|augmented|first|powered|enabled|focused)\b\)?/g;
  const RE = new Map();  // una expresión por palabra buscada, no una por vacante
  const coincide = (texto, t) => {
    if (!RE.has(t)) RE.set(t, new RegExp("(^|[^a-z0-9])" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "($|[^a-z0-9])"));
    return RE.get(t).test(texto);
  };

  // Tolera un error de tipeo en palabras de 5 letras o más ("pyton", "ingeniro").
  function distancia1(a, b) {
    if (a === b) return true;
    if (Math.abs(a.length - b.length) > 1) return false;
    if (a.length === b.length) {
      const d = [];
      for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) d.push(i);
      return d.length === 1 || (d.length === 2 && d[1] === d[0] + 1 && a[d[0]] === b[d[1]] && a[d[1]] === b[d[0]]);
    }
    if (a.length > b.length) [a, b] = [b, a];
    let i = 0;
    while (i < a.length && a[i] === b[i]) i++;
    return a.slice(i) === b.slice(i + 1);
  }
  const parecida = (texto, t) => t.length >= 5 && !t.includes(" ") && (texto.match(/[a-z0-9+#.]+/g) || []).some((p) => distancia1(p, t));
  const HABS = new Set(T.HABILIDADES);
  const CONOCIDAS = Object.keys(T.SIN).concat(Object.keys(T.NIVEL), Object.keys(T.MODALIDAD), T.HABILIDADES).filter((k) => k.length >= 5);
  const corregir = (t) => (t.length < 5 || T.SIN[t] || T.NIVEL[t] || T.MODALIDAD[t] || HABS.has(t)) ? t : (CONOCIDAS.find((k) => distancia1(t, k)) || t);

  function ciudadDe(t) {
    t = T.ALIAS_CIUDAD[t] || t;
    return T.CIUDADES[t] || null;
  }

  function terminos(q) {
    let texto = " " + sinTildes(q).replace(/\s+/g, " ") + " ";
    for (const [f, r] of T.FRASES) texto = texto.split(" " + f + " ").join(r);
    const grupos = [], niveles = [], modalidades = [];
    let ciudad = null, usd = false, salario = false;
    for (let t of texto.split(/[\s,;/]+/)) {
      t = t.replace(/[()]/g, "");
      if (!T.SIN[t]) t = t.replace(/^\.+|\.+$/g, "");
      if (SALARIO.has(t)) { salario = true; continue; }
      if (USD.has(t)) { usd = true; continue; }
      if (!t || STOP.has(t)) continue;
      if (T.MODALIDAD[t]) { if (!modalidades.includes(T.MODALIDAD[t])) modalidades.push(T.MODALIDAD[t]); continue; }
      const c = ciudadDe(t);
      if (c) { ciudad = c; continue; }
      t = corregir(t);
      if (T.NIVEL[t]) { if (!niveles.includes(T.NIVEL[t])) niveles.push(T.NIVEL[t]); continue; }
      if (t.length < 2) continue;
      grupos.push({ alt: T.SIN[t] || [t], soloTitulo: SOLO_TITULO.has(t) });
    }
    return { grupos, niveles, modalidades, ciudad, usd, salario };
  }
  const nivelesDelTitulo = (titulo) => Object.keys(RE_NIVEL).filter((n) => RE_NIVEL[n].test(titulo));

  function dias(fecha, hoy) {
    if (!fecha) return null;
    return Math.max(0, Math.round((hoy - new Date(fecha + "T12:00:00Z")) / 86400000));
  }

  function buscar(vacantes, f, hoy) {
    hoy = hoy || new Date();
    const q = terminos(f.q);
    const ciudad = f.ciudad || q.ciudad;
    const res = [];
    let ocultas = 0;
    for (const v of vacantes) {
      const d = dias(v.fecha, hoy);
      if (f.area && v.area !== f.area) continue;
      if (f.nivel && v.nivel !== f.nivel) continue;
      if ((f.salario || q.salario) && !v.salario) continue;
      if (q.usd && !(v.salario && v.salario.includes("USD"))) continue;
      if (f.dias && (d === null || d > f.dias)) continue;
      if (q.modalidades.length && !q.modalidades.includes(v.modalidad) && !(q.modalidades.includes("remoto") && v.remoto_latam && v.modalidad === "sin_dato")) continue;
      const titulo = sinTildes(v.titulo).replace(RE_MODA_IA, " "), habs = v.habilidades.map(sinTildes).join(" | ");
      if (!f.nivel && q.niveles.length && !q.niveles.includes(v.nivel) && !nivelesDelTitulo(titulo).some((n) => q.niveles.includes(n))) continue;
      let remotoExtra = false;
      if (ciudad === "remoto") {
        if (v.modalidad !== "remoto" && !(v.remoto_latam && v.modalidad === "sin_dato")) continue;
      } else if (ciudad) {
        if (!v.ciudades.includes(ciudad)) {
          if (v.modalidad === "remoto") remotoExtra = true;
          else if (!v.ciudades.length && !v.remoto_latam) remotoExtra = "sin_ciudad";  // el aviso dice Colombia sin nombrar ciudad
          else continue;
        }
      }
      let p = 0, ok = true;
      for (const { alt, soloTitulo } of q.grupos) {
        if (alt.some((t) => coincide(titulo, t))) p += 5;
        else if (alt.some((t) => T.AREA[t] === v.area)) p += 2;
        else if (alt.some((t) => (T.GENERICOS[t] || []).includes(v.area))) p += 1;
        else if (!soloTitulo && alt.some((t) => coincide(habs, t))) p += 1.5;
        else if (parecida(titulo, alt[0])) p += 3;
        else { ok = false; break; }
      }
      if (!ok) continue;
      if (!f.dias && d !== null && d > T.DIAS_ANTIGUA) { ocultas++; continue; }  // igual que el MCP: las de más de 90 días no salen
      if (ciudad && ciudad !== "remoto" && !remotoExtra) p += 2;
      if (d !== null) p += Math.max(0, 1 - d / 60);
      res.push({ v, p, d, remotoExtra });
    }
    res.sort((a, b) => b.p - a.p || (a.d ?? 9999) - (b.d ?? 9999));
    res.ocultas = ocultas;
    res.ciudadDeLaConsulta = !f.ciudad && q.ciudad ? q.ciudad : null;
    return res;
  }

  raiz.EmpleosTech = { buscar, dias, sinTildes, terminos };
  if (typeof module !== "undefined") module.exports = raiz.EmpleosTech;
})(typeof window !== "undefined" ? window : globalThis);
