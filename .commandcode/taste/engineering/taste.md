# Engineering Taste

- Prefiere nombres de modelo/entidad en lenguaje de dominio natural (singular, en español), sin prefijos técnicos o de origen del archivo tipo `cat_`/`tbl_`: al crear el catálogo de comunidades rechazó `CatComunidades` y pidió `Comunidad`. Confidence: 0.6
- Espera que se evalúe y justifique la pertinencia técnica de una decisión de diseño (p. ej. si un campo debe ser `ForeignKey` o entero simple) antes de implementarla: pide explícitamente "determina la pertinencia de esta opción" y valora el razonamiento, no solo el resultado. Confidence: 0.55
- Los secretos (API keys, credenciales) no deben vivir en un `.env` ni en `compose.yaml`/la imagen Docker: deben quedar fuera incluso de Docker, inyectados en runtime desde el host, un archivo externo al repo o un gestor de secretos. Confidence: 0.75
- Para integraciones de correo prefiere consumir la API HTTP del proveedor (API key, p. ej. Mailgun vía Anymail) en lugar de configurar SMTP; afirmó explícitamente "tenemos que usar la API Key en vez de smtp". Confidence: 0.7
- Prefiere adaptar los datos de entrada (renombrar/mover los shapefiles) al layout exacto que ya espera el código, antes que añadir resolutores o fallbacks especiales en el código para tolerar exports con nombres distintos. Confidence: 0.6
