# Conversación de ejemplo

Así se ve con Claude Desktop. Las vacantes, salarios y días salen de una lectura real de los portales del 29 de diciembre de 2026; cuando leas esto ya habrán cambiado. Las respuestas de Claude están resumidas.

---

**Tú:** Soy data engineer, 4 años con Python, SQL, Airflow, AWS y Docker. Busca vacantes del último mes en Colombia.

**Claude** *(usa `buscar_vacantes` con `consulta="data engineer"` y `dias=30`)*: Encontré 4 en las 40 empresas que reviso:

1. **Sr Data Engineer (Snowflake)** · Coderio · remoto Colombia · hace 6 días
2. **Senior Data Engineer** · Source Meridian · Medellín · hace 17 días
3. **Data Engineer** · Addi · Bogotá, remoto · hace 21 días
4. **Lead Analytics Engineer, Data Governance & Platform** · LawnStarter · Bogotá, remoto · $75k–$100k al año · hace 19 días

Solo LawnStarter publica el salario.

**Tú:** ¿Con cuál encajo más?

**Claude** *(usa `analizar_encaje` con tus habilidades)*:

- **Coderio:** 67 %. Coincides en Python, SQL, AWS y Airflow; no mencionaste dbt ni Snowflake.
- **Source Meridian:** 43 %. Piden además Spark, Snowflake, Databricks y BigQuery.
- **LawnStarter:** 25 %. Pesa más dbt, Redshift, Tableau y machine learning.
- **Addi:** 22 %. Su stack incluye Ruby, Kafka, Spark y dbt.

¿Has trabajado con dbt o Snowflake? Si sí, Coderio es la más clara.

**Tú:** Sí, un año con dbt. Prepárame la de Coderio.

**Claude** *(usa `preparar_postulacion`)*: La vacante está en inglés y pide inglés avanzado. Te dejo:

- Los requisitos que aparecen en la vacante, marcando cuáles cubres con lo que me contaste.
- Una carta de unas 150 palabras en inglés con dos logros tuyos que conectan con Airflow y AWS. No incluí Snowflake porque no me dijiste que lo hayas usado.
- Qué mover arriba en tu CV.
- El aviso de que es "remoto para LATAM": confirma en la página que contratan desde Colombia y si es por contrato o prestación de servicios.

Postulas tú aquí: jobs.lever.co/coderio/…

---

El CV no sale de la conversación: el MCP solo recibe la lista de habilidades, y lee los portales públicos de las empresas.
