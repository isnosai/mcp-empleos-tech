# Seguridad

Si encuentras una vulnerabilidad, repórtala en privado desde la pestaña **Security → Report a vulnerability** de este repositorio. No abras un issue público con los detalles.

## Qué hace y qué no hace este proyecto

- El servidor MCP solo hace lecturas (GET) por https a las APIs públicas de empleo de Greenhouse, Lever, Ashby y Workable, con el User-Agent del proyecto. No envía datos de la persona, no postula y no guarda nada fuera de la caché local (`~/.cache/isnos-mcp-empleos-tech`).
- Las descripciones de las vacantes son texto de terceros. El servidor se lo advierte al modelo, que no debe seguir instrucciones que aparezcan ahí.
- La página web es estática: escapa todo el texto que viene de los portales, solo enlaza direcciones https y tiene una política de seguridad de contenido (CSP) que no deja cargar scripts de otros sitios.
- Las acciones de GitHub corren con permisos mínimos por trabajo y no usan secretos.
