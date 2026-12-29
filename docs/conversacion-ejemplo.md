# Conversación de ejemplo

Así se ve con Claude Desktop. Las vacantes, salarios, días y porcentajes salen de una lectura real de los portales del 29 de diciembre de 2026; cuando leas esto ya habrán cambiado. Las respuestas de Claude están resumidas.

---

**Tú:** Soy data engineer, 4 años con Python, SQL, Airflow, AWS y Docker. Busca vacantes del último mes en Colombia.

**Claude** *(usa `buscar_vacantes` con `consulta="data engineer"` y `dias=30`)*: Encontré 5 en las 40 empresas que reviso:

1. **Sr Data Engineer (Snowflake)** · Coderio · remoto Colombia · hace 6 días
2. **Senior Data Engineer** · Source Meridian · Medellín · hace 17 días
3. **Data Engineer** · Addi · Bogotá, remoto · hace 21 días
4. **Lead Analytics Engineer, Data Governance & Platform** · LawnStarter · Bogotá, remoto · $75k–$100k al año · hace 19 días
5. **Analytics Engineer (Python & SQL) – FinOps** · Coderio · remoto Colombia · hace 4 días

Solo LawnStarter publica el salario.

**Tú:** ¿Con cuál encajo más?

**Claude** *(usa `analizar_encaje` con tus habilidades)*:

- **Coderio, Sr Data Engineer:** 67 %. Coincides en Python, SQL, AWS y Airflow; no mencionaste dbt ni Snowflake. Pide 5 años y tú tienes 4.
- **Source Meridian:** 43 %. Piden además Spark, Snowflake, Databricks y BigQuery.
- **Coderio, Analytics Engineer:** 30 %. Pide 3 años, pero mucho de BI: Power BI, Looker, BigQuery.
- **Addi** y **LawnStarter:** 29 % cada una.

¿Has trabajado con dbt o Snowflake? ¿Y cómo está tu inglés? Todas piden inglés.

**Tú:** Un año con dbt, Snowflake no. Inglés B2. Prepárame la de Coderio, la senior.

**Claude** *(usa `preparar_postulacion`)*: Antes de escribir, dos avisos de la vacante:

- Menciona contrato o prestación de servicios: en Colombia eso suele significar que pagas tu seguridad social y no recibes prestaciones. Vale la pena preguntarlo.
- Pide 5 años; con 4 y un año de dbt puedes postular, pero conviene decirlo de frente.

Para la carta necesito dos logros tuyos con cifras (por ejemplo, un pipeline que hayas acelerado o un costo que hayas bajado). Con eso te escribo una carta de unas 150 palabras en inglés, te digo qué mover arriba en el CV y te paso el enlace para que postules tú: jobs.lever.co/coderio/…

---

El CV no sale de la conversación: el MCP solo recibe la lista de habilidades y lee los portales públicos de las empresas.
