# Workflow Taste

- Antes de implementar un desarrollo grande exige arrancar en **modo planificación**: propuesta técnica presentada con el mecanismo de revisión y **esperar su aprobación explícita** antes de modificar código ("Inicia en modo de planificación… Espera mi aprobación antes de iniciar las modificaciones"). Confidence: 0.7
- No quiere que se ejecuten `commit`, `push`, `merge`, `rebase` ni se abran PRs: el trabajo debe quedar en el árbol de trabajo local para su inspección ("sin realizar commits", "dejando los cambios disponibles para mi inspección local"). Confidence: 0.7
- Quiere que los reportes que generan los comandos de datos se escriban como archivo en `docs/`, con timestamp en el nombre (`..._YYYY-MM-DD_YYYYMMDD-HHMMSS.txt`), en lugar de solo imprimirse en consola: "que genere el reporte de docs, que el reporte tenga timestamp". Confidence: 0.6
- Prefiere un entorno de desarrollo basado únicamente en Docker (`docker compose run/exec`) en lugar de un virtualenv local: pidió "borra el entorno virtual de python y Dockeriza sherpa" y desde entonces todo se ejecuta dentro de contenedores. Confidence: 0.6
