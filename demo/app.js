// Búsqueda de la página: la misma idea del servidor MCP, sobre los datos ya limpios de vacantes-web.json.
(function (raiz) {
  const sinTildes = (t) => (t || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const STOP = new Set("de del la las el los en y o para con por un una a al que como trabajo empleo vacante vacantes cargo puesto of the and or for with in at to job jobs role colombia".split(" "));
  const SIN = {
    ingeniero: ["engineer", "ingeniero"], ingeniera: ["engineer", "ingeniera"], desarrollador: ["developer", "engineer", "desarrollador"],
    desarrolladora: ["developer", "engineer"], programador: ["developer", "engineer"], datos: ["data", "datos"], cientifico: ["scientist"],
    cientifica: ["scientist"], analista: ["analyst", "analista"], disenador: ["designer"], disenadora: ["designer"], arquitecto: ["architect"],
    seguridad: ["security", "seguridad"], producto: ["product", "producto"], gerente: ["manager", "head"], lider: ["lead", "head"],
    pruebas: ["qa", "test", "quality"], calidad: ["qa", "quality"], nube: ["cloud"], movil: ["mobile", "ios", "android"],
    practicante: ["intern", "trainee", "practicante"], ia: ["ai", "ml", "llm"], ai: ["ai", "ml", "llm"], sr: ["senior", "sr"], jr: ["junior", "jr"],
  };
  const AREA = { backend: "backend", frontend: "frontend", fullstack: "fullstack", android: "movil", ios: "movil", mobile: "movil", movil: "movil",
    ux: "diseno", ui: "diseno", design: "diseno", devops: "devops_sre", sre: "devops_sre", cloud: "devops_sre", qa: "qa", security: "seguridad",
    data: "datos", datos: "datos", ml: "ia_ml", ia: "ia_ml", ai: "ia_ml" };
  const coincide = (texto, t) => new RegExp("(^|[^a-z0-9])" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "($|[^a-z0-9])").test(texto);

  function dias(fecha, hoy) {
    if (!fecha) return null;
    return Math.max(0, Math.round((hoy - new Date(fecha + "T12:00:00Z")) / 86400000));
  }

  function buscar(vacantes, f, hoy) {
    hoy = hoy || new Date();
    const grupos = sinTildes(f.q).split(/[\s,;/]+/).map((t) => t.replace(/[.()]/g, "")).filter((t) => t && !STOP.has(t)).map((t) => SIN[t] || [t]);
    const res = [];
    for (const v of vacantes) {
      const d = dias(v.fecha, hoy);
      if (f.area && v.area !== f.area) continue;
      if (f.nivel && v.nivel !== f.nivel) continue;
      if (f.salario && !v.salario) continue;
      if (f.dias && (d === null || d > f.dias)) continue;
      let remotoExtra = false;
      if (f.ciudad === "remoto") {
        if (v.modalidad !== "remoto" && !(v.remoto_latam && v.modalidad === "sin_dato")) continue;
      } else if (f.ciudad) {
        if (!v.ciudades.includes(f.ciudad)) {
          if (v.modalidad !== "remoto") continue;
          remotoExtra = true;
        }
      }
      let p = 0;
      const titulo = sinTildes(v.titulo), habs = v.habilidades.map(sinTildes);
      let ok = true;
      for (const alt of grupos) {
        if (alt.some((t) => coincide(titulo, t))) p += 5;
        else if (alt.some((t) => AREA[t] === v.area)) p += 2;
        else if (alt.some((t) => habs.includes(t))) p += 1.5;
        else { ok = false; break; }
      }
      if (!ok) continue;
      if (f.ciudad && f.ciudad !== "remoto" && !remotoExtra) p += 2;
      if (d !== null) p += Math.max(0, 1 - d / 60);
      res.push({ v, p, d, remotoExtra });
    }
    res.sort((a, b) => b.p - a.p || (a.d ?? 9999) - (b.d ?? 9999));
    return res;
  }

  raiz.EmpleosTech = { buscar, dias, sinTildes };
  if (typeof module !== "undefined") module.exports = raiz.EmpleosTech;
})(typeof window !== "undefined" ? window : globalThis);
