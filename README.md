# 💼 Empleos Tech Colombia · MCP

**Pregúntale a Claude por vacantes tech en Colombia. Busca en los portales de empleo de las propias empresas, te dice cuáles encajan con lo que sabes y te ayuda a preparar la postulación. Tú postulas.**

*Ask Claude about tech jobs in Colombia. It searches companies' own job boards, tells you which ones fit your skills and helps you prepare the application. You apply. English below.*

![Demo](demo/demo.gif)

> ⚠️ Proyecto abierto y **no oficial**. No tiene relación con las empresas de la lista ni con Greenhouse, Lever, Ashby o Workable; sus nombres se usan solo para decir de dónde salen las vacantes. Las vacantes se leen de las páginas públicas de empleo de cada empresa, cambian a diario y la última palabra la tiene siempre el enlace oficial. Este MCP **nunca postula por ti** y tu CV no sale de tu conversación.

**[Ver las vacantes de hoy en el navegador](https://empleos.isnosai.com)** sin instalar nada · **[Ver una conversación de ejemplo](docs/conversacion-ejemplo.md)**

---

## Español

### Qué hace

```
Tú:     Soy data engineer, 4 años con Python, SQL, Airflow, AWS y Docker.
        Busca vacantes del último mes en Colombia.
Claude: Encontré 5 en las 40 empresas que reviso. Las que mejor encajan:
        1. Sr Data Engineer (Snowflake) · Coderio — remoto Colombia — hace 6 días
        2. Senior Data Engineer · Source Meridian — Medellín — hace 17 días
        3. Lead Analytics Engineer · LawnStarter — Bogotá, remoto
           $75k–$100k al año — hace 19 días
        En Coderio coincides en 4 de 6 habilidades; no mencionaste dbt ni
        Snowflake, y piden 5 años. ¿Cómo está tu inglés?
Tú:     B2. Prepárame la de Coderio.
Claude: Ojo: menciona contrato por prestación de servicios. Dame dos logros
        con cifras y te escribo la carta en inglés; postulas tú en el enlace.
```

*Datos reales del 29 de diciembre de 2026; cambian a diario.*

- **Fuentes limpias:** lee las APIs públicas que cada empresa usa para su propia página de empleos (Greenhouse, Lever, Ashby y Workable). No raspa LinkedIn, Computrabajo ni otros agregadores.
- **Hecho para Colombia:** reconoce Bogotá, Medellín, Cali, Barranquilla, Bucaramanga y otras ciudades, separa lo que es para Colombia de lo que es remoto para LATAM, y descarta las vacantes de otros países aunque la empresa liste su oficina de Bogotá.
- **Filtros que importan:** ciudad, remoto o híbrido, área (datos, IA, backend, frontend, móvil, DevOps, QA, seguridad, producto, diseño), nivel, habilidades, días desde la publicación y si publican salario.
- **Salario cuando lo hay:** lo toma del portal o del texto de la vacante ("$5,000 - $9,500 USD al mes"), y no confunde rondas de inversión con sueldos.
- **Encaje con tus habilidades:** compara tu lista con lo que menciona cada vacante y te dice qué coincide y qué no aparece.
- **Postulación sin inventar:** requisitos, preguntas del formulario cuando el portal las publica, idioma, avisos (si es por prestación de servicios, si es remoto LATAM sin decir Colombia, si lleva meses publicada) y una guía para que Claude escriba la carta con lo que tú le contaste.
- **Mercado de hoy:** cuántas vacantes hay por área, ciudad, modalidad y empresa, y qué habilidades se piden más.

### Herramientas

| Herramienta | Para qué |
|---|---|
| `buscar_vacantes` | Busca por palabras, ciudad, modalidad, área, nivel, empresa, habilidades, días y salario. Junta las vacantes repetidas (la versión "Colombia" y la "LATAM") y oculta las de más de 90 días. |
| `ver_vacante` | Descripción completa en texto plano, salario, años de experiencia, habilidades y enlaces. |
| `analizar_encaje` | Tu lista de habilidades contra hasta 10 vacantes. |
| `preparar_postulacion` | Requisitos, preguntas del formulario, avisos y una guía para la carta y el CV. No envía nada. |
| `comparar_vacantes` | De 2 a 10 vacantes lado a lado. |
| `resumen_mercado` | Conteos por área, nivel, modalidad, ciudad y empresa, y habilidades más pedidas. |
| `listar_empresas` | Las empresas de la lista, su portal y las que no se pueden leer. |
| `actualizar_vacantes` | Vuelve a leer los portales sin caché. |

También trae el prompt `buscar_trabajo` (aparece como comando en Claude Desktop) y el recurso `empleos-tech://empresas`.

### Instalación

Necesitas Python 3.10 o más reciente y [uv](https://docs.astral.sh/uv/), que se instala una sola vez (su página explica cómo en macOS, Windows y Linux). Después `uvx` descarga lo demás solo.

**Claude Desktop:** abre *Configuración → Desarrollador → Editar configuración* y agrega:

```json
{
  "mcpServers": {
    "empleos-tech": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/isnosai/mcp-empleos-tech", "isnos-mcp-empleos-tech"]
    }
  }
}
```

Si ya tienes otros servidores en `mcpServers`, agrega solo el bloque `"empleos-tech"` dentro del que ya existe.

Si Claude Desktop no lo arranca (pasa cuando no encuentra `uvx`), cambia `"uvx"` por la ruta completa: en macOS y Linux te la da `which uvx` (por ejemplo `/Users/tu-usuario/.local/bin/uvx`) y en Windows, `where uvx`.

Reinicia Claude Desktop y pregunta: *"Busca vacantes de data engineer en Medellín o remotas, del último mes"*. La primera búsqueda tarda unos 20 a 30 segundos porque lee los 40 portales; las siguientes salen de la caché.

**Claude Code:**

```bash
claude mcp add empleos-tech -- uvx --from git+https://github.com/isnosai/mcp-empleos-tech isnos-mcp-empleos-tech
```

**Cursor, VS Code u otros clientes MCP:** usa el mismo comando `uvx` con los mismos argumentos.

**Probarlo en la terminal, sin cliente MCP:**

```bash
uvx --from git+https://github.com/isnosai/mcp-empleos-tech empleos-tech-demo buscar "data engineer" --ciudad bogota
uvx --from git+https://github.com/isnosai/mcp-empleos-tech empleos-tech-demo mercado
```

### Privacidad

- El servidor corre en tu computador. Solo hace lecturas (GET) a las páginas públicas de empleo de las empresas de la lista, con un User-Agent que dice qué es este proyecto y sin ningún dato tuyo. Como en cualquier visita a una página, esos portales ven la dirección IP de tu conexión.
- Tu CV y tus habilidades se quedan en tu conversación con Claude: a `analizar_encaje` y `preparar_postulacion` solo les llega una lista de habilidades, y no la envían a ningún lado.
- No hay cuentas, ni llaves, ni telemetría.

### Cómo lee los portales

- Respeta `robots.txt`, espera entre llamadas al mismo portal, no reintenta en bucle y guarda en caché 6 horas (`~/.cache/isnos-mcp-empleos-tech`). Si un portal falla, usa la última copia y lo avisa.
- Al arrancar empieza a leer los portales en segundo plano para que la primera búsqueda no espere tanto.
- SmartRecruiters queda fuera: su API de vacantes pide credenciales y su `robots.txt` no permite leerla.
- La documentación de Greenhouse, Lever, Ashby y Workable describe estas APIs para que cada empresa muestre sus vacantes, y no habla de terceros que las lean. Por eso el proyecto enlaza siempre a la vacante oficial, no republica descripciones y quita a cualquier empresa que lo pida.

### La página web

[empleos.isnosai.com](https://empleos.isnosai.com) muestra las vacantes del día sin instalar nada. Una acción de GitHub (`.github/workflows/vivo.yml`) lee los portales una vez al día a las 6 a. m. de Bogotá, guarda una instantánea en la rama `datos` y publica la página con GitHub Pages. La página y la instantánea llevan el título, la empresa, la ubicación, la modalidad, el salario si la empresa lo publica, las habilidades detectadas y el enlace; no llevan las descripciones.

### Las empresas

La lista está en [`src/empleos_tech/data/empresas.json`](src/empleos_tech/data/empresas.json): empresas con vacantes tech en Colombia o remotas para LATAM, curada a mano y con la fecha en que se verificó cada portal. Que una empresa esté en la lista no significa que recomendemos trabajar ahí.

- **¿Falta tu empresa?** Si usa Greenhouse, Lever, Ashby o Workable, abre un issue o un pull request con su nombre y la dirección de su portal.
- **¿Tu empresa quiere salir?** Abre un issue y se quita sin preguntas.
- Puedes agregar empresas solo para ti con `EMPLEOS_TECH_EMPRESAS_EXTRA=/ruta/mis-empresas.json` (mismo formato).

### Variables de entorno

| Variable | Para qué |
|---|---|
| `EMPLEOS_TECH_TTL_HORAS` | Horas de caché (6 por defecto). |
| `EMPLEOS_TECH_CACHE` | Carpeta de la caché en disco. |
| `EMPLEOS_TECH_EMPRESAS` | Archivo que reemplaza la lista de empresas incluida. |
| `EMPLEOS_TECH_PRECARGA=0` | No leer los portales al arrancar. |
| `EMPLEOS_TECH_EMPRESAS_EXTRA` | Archivo con empresas adicionales. |
| `EMPLEOS_TECH_INSTANTANEA` | Leer una instantánea (archivo o `https://`) en vez de los portales, por ejemplo la que genera `empleos-tech-demo exportar`. |

### Contribuir

Se buscan empresas con portal en Greenhouse, Lever, Ashby o Workable, ciudades y títulos que el clasificador no entienda, y lectores para otros portales con API pública. Corre las pruebas con `pip install -e . pytest anyio && pytest`. Probado con el SDK oficial de MCP para Python 1.30 y 2.3 (ver `.github/workflows/tests.yml`).

---

## English

**Empleos Tech Colombia** is an open-source [Model Context Protocol](https://modelcontextprotocol.io) server that finds tech jobs in Colombia (and remote-from-LATAM roles open to Colombians) by reading the public job-board APIs that a curated list of companies use for their own careers pages: Greenhouse, Lever, Ashby and Workable. It never scrapes LinkedIn or job aggregators, and it never applies on your behalf.

- **Search:** keywords (English or Spanish), city (Bogotá, Medellín, Cali, Barranquilla and more), remote/hybrid, area, seniority, skills, posting age and published salary. Duplicate postings (the "Colombia" and "LATAM" copies) are merged and listings older than 90 days are hidden by default.
- **Fit and apply:** compares a skills list (extracted by Claude from your CV, which stays in the conversation) with each posting, and gathers requirements, application-form questions (where the board publishes them) and warnings so Claude can draft a cover letter without inventing anything.
- **Market snapshot:** counts by area, city, work mode and company, plus the most requested skills.

**Install in Claude Desktop** with the JSON config above (`uvx --from git+https://github.com/isnosai/mcp-empleos-tech isnos-mcp-empleos-tech`). Python 3.10+ and [uv](https://docs.astral.sh/uv/) installed once. The first search takes 20 to 30 seconds while it reads the 40 boards. Tested with the official MCP Python SDK 1.30 and 2.3.

**How it reads boards:** GET-only requests to public endpoints, robots.txt honoured, per-host spacing, 6-hour disk cache with stale fallback, no retry loops, no personal data in requests. SmartRecruiters is excluded because its posting API requires credentials. Companies can ask to be removed by opening an issue.

**Disclaimer:** unofficial; not affiliated with the listed companies or their applicant-tracking vendors, whose names are used only to describe the data source. Always confirm details on the official posting.

Built by [Isnos AI](https://isnosai.com) · MIT License
