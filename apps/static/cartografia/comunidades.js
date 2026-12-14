(function () {
  "use strict";

  const SIN_COMUNIDAD = 999;

  function colorComunidad(id) {
    if (id === SIN_COMUNIDAD) return "#8a8f94";
    const tono = (Math.abs(id) * 137.508) % 360;
    return "hsl(" + tono.toFixed(1) + " 52% 50%)";
  }

  function formato(valor) {
    return new Intl.NumberFormat("es-MX").format(valor || 0);
  }

  function estiloManzana(feature) {
    const props = feature.properties;
    const id = props.id_comunidad;
    const sinComunidad = props.sin_comunidad || id === SIN_COMUNIDAD;

    return {
      color: sinComunidad ? "#5f6368" : colorComunidad(id),
      weight: sinComunidad ? 2 : 1.5,
      opacity: 0.95,
      fillColor: colorComunidad(id),
      fillOpacity: sinComunidad ? 0.22 : 0.55,
      dashArray: sinComunidad ? "6 4" : (props.tipo_eleccion === 2 ? "2 3" : null),
    };
  }

  function filaPopup(etiqueta, valor) {
    const fila = document.createElement("div");
    fila.className = "flex justify-between gap-4 py-0.5";
    const nombre = document.createElement("span");
    nombre.className = "text-base-content/60";
    nombre.textContent = etiqueta;
    const contenido = document.createElement("strong");
    contenido.textContent = valor;
    fila.append(nombre, contenido);
    return fila;
  }

  function popupManzana(props) {
    const contenedor = document.createElement("div");
    contenedor.className = "min-w-56 text-sm";

    const titulo = document.createElement("div");
    titulo.className = "font-bold text-base text-base-content";
    titulo.textContent = props.comunidad;
    contenedor.append(titulo);

    const tipo = document.createElement("div");
    tipo.className = "text-xs text-base-content/60 mb-1";
    tipo.textContent = props.tipo_display;
    contenedor.append(tipo);

    contenedor.append(
      filaPopup("Sección", String(props.seccion).padStart(4, "0")),
      filaPopup("Localidad", props.localidad),
      filaPopup("Manzana", props.manzana),
      filaPopup("Padrón", formato(props.padron)),
      filaPopup("Lista nominal", formato(props.lista_nominal))
    );

    if (props.url_comunidad) {
      const enlace = document.createElement("a");
      enlace.href = props.url_comunidad;
      enlace.className = "link link-primary text-xs mt-2 inline-block";
      enlace.textContent = "Ver expediente de la comunidad";
      contenedor.append(enlace);
    }

    return contenedor;
  }

  function popupLocalidad(props) {
    const contenedor = document.createElement("div");
    contenedor.className = "min-w-56 text-sm";

    const titulo = document.createElement("div");
    titulo.className = "font-bold text-base text-base-content";
    titulo.textContent = props.comunidad;
    contenedor.append(titulo);

    const tipo = document.createElement("div");
    tipo.className = "text-xs text-base-content/60 mb-1";
    tipo.textContent = props.tipo_display;
    contenedor.append(tipo);

    contenedor.append(
      filaPopup("Sección", String(props.seccion).padStart(4, "0")),
      filaPopup("Localidad", `${props.localidad} ${props.nombre}`),
      filaPopup("Padrón", formato(props.padron)),
      filaPopup("Lista nominal", formato(props.lista_nominal))
    );

    if (props.url_comunidad) {
      const enlace = document.createElement("a");
      enlace.href = props.url_comunidad;
      enlace.className = "link link-primary text-xs mt-2 inline-block";
      enlace.textContent = "Ver expediente de la comunidad";
      contenedor.append(enlace);
    }

    return contenedor;
  }

  function crearLeyenda(map, comunidades) {
    const control = L.control({ position: "bottomright" });

    control.onAdd = function () {
      const caja = L.DomUtil.create("div", "leaflet-bar");
      caja.style.cssText =
        "background:rgba(255,255,255,.96);padding:.6rem .7rem;max-height:19rem;overflow:auto;min-width:13rem;";
      L.DomEvent.disableClickPropagation(caja);
      L.DomEvent.disableScrollPropagation(caja);

      const titulo = document.createElement("div");
      titulo.className = "text-xs font-bold uppercase tracking-wide mb-1";
      titulo.textContent = "Comunidades";
      caja.append(titulo);

      comunidades.forEach(function (comunidad) {
        const fila = document.createElement("div");
        fila.className = "flex items-center gap-2 py-0.5";

        const muestra = document.createElement("span");
        muestra.style.cssText =
          "display:inline-block;width:14px;height:14px;border-radius:3px;border:1px solid rgba(0,0,0,.35);flex:0 0 auto;";
        muestra.style.background = colorComunidad(comunidad.id_comunidad);
        if (comunidad.es_sin_comunidad) {
          muestra.style.borderStyle = "dashed";
        } else if (comunidad.tipo_eleccion === 2) {
          muestra.style.borderStyle = "dotted";
        }

        const texto = document.createElement("span");
        texto.className = "text-xs leading-tight";
        texto.textContent =
          comunidad.id_comunidad +
          " · " +
          comunidad.nombre +
          " (" +
          comunidad.tipo_display +
          ")";

        fila.append(muestra, texto);
        caja.append(fila);
      });

      return caja;
    };

    control.addTo(map);
    return control;
  }

  function capaManzanas(datos) {
    return L.geoJSON(datos, {
      style: estiloManzana,
      onEachFeature: function (feature, layer) {
        layer.bindPopup(function () {
          return popupManzana(feature.properties);
        });
        layer.bindTooltip(feature.properties.comunidad, {
          sticky: true,
          className: "text-xs",
        });
      },
    });
  }

  function capaLocalidades(datos) {
    return L.geoJSON(datos, {
      pointToLayer: function (feature, latlng) {
        return L.circleMarker(latlng, {
          radius: 5,
          weight: 2,
          color: "#ffffff",
          fillColor: colorComunidad(feature.properties.id_comunidad),
          fillOpacity: 1,
        });
      },
      onEachFeature: function (feature, layer) {
        layer.bindPopup(function () {
          return popupLocalidad(feature.properties);
        });
        layer.bindTooltip(feature.properties.nombre, {
          direction: "top",
          className: "text-xs",
        });
      },
    });
  }

  function mostrarAviso(caja, texto) {
    if (!caja) return;
    const aviso = document.createElement("div");
    aviso.className = "alert alert-warning text-xs py-2 mt-3";
    aviso.textContent = texto;
    caja.append(aviso);
  }

  function mountSeccion(config) {
    const { map, overlay, url, autoEnable, resumenId } = config;
    const manzanas = L.layerGroup().addTo(overlay);
    const localidades = L.layerGroup().addTo(overlay);
    let leyenda = null;

    fetch(url, { credentials: "same-origin" })
      .then(function (respuesta) {
        if (!respuesta.ok) throw new Error("No fue posible consultar comunidades.");
        return respuesta.json();
      })
      .then(function (datos) {
        capaManzanas(datos.manzanas).addTo(manzanas);
        capaLocalidades(datos.localidades).addTo(localidades);

        if (datos.resumen && datos.resumen.comunidades) {
          leyenda = crearLeyenda(map, datos.resumen.comunidades);
        }

        if (datos.avisos && datos.avisos.sin_geometria) {
          mostrarAviso(
            document.getElementById(resumenId),
            datos.avisos.sin_geometria +
              " unidad(es) sin geometría no se muestran en el mapa."
          );
        }

        if (autoEnable) {
          overlay.addTo(map);
          const resumen = document.getElementById(resumenId);
          if (resumen) resumen.scrollIntoView({ behavior: "smooth" });
        }
      })
      .catch(function (error) {
        mostrarAviso(
          document.getElementById(resumenId),
          error.message || "No fue posible cargar la capa de comunidades."
        );
      });

    return {
      capas: { manzanas, localidades },
      get leyenda() {
        return leyenda;
      },
    };
  }

  function mountComunidad(config) {
    const { map, url, overlays } = config;
    const capaManzanasComunidad = L.layerGroup();
    const capaLocalidadesComunidad = L.layerGroup();
    const capaSecciones = L.layerGroup();
    const capaMunicipios = L.layerGroup();
    const capaVecinas = L.layerGroup();
    const capaLimiteLocalidad = L.layerGroup();

    overlays["Manzanas de la comunidad"] = capaManzanasComunidad;
    overlays["Localidades"] = capaLocalidadesComunidad;
    overlays["Secciones"] = capaSecciones;
    overlays["Municipios"] = capaMunicipios;
    overlays["Manzanas vecinas"] = capaVecinas;
    overlays["Límite de localidad"] = capaLimiteLocalidad;

    fetch(url, { credentials: "same-origin" })
      .then(function (respuesta) {
        if (!respuesta.ok) throw new Error("No fue posible consultar la comunidad.");
        return respuesta.json();
      })
      .then(function (datos) {
        const manzanas = capaManzanas(datos.manzanas);
        capaManzanasComunidad.addLayer(manzanas);
        capaLocalidadesComunidad.addLayer(capaLocalidades(datos.localidades));

        L.geoJSON(datos.secciones, {
          style: {
            color: "#454248",
            weight: 2,
            fill: false,
            dashArray: "6 4",
          },
          interactive: false,
        }).addTo(capaSecciones);

        L.geoJSON(datos.municipios_geojson, {
          style: {
            color: "#c5a989",
            weight: 1.5,
            fill: false,
            opacity: 0.8,
          },
          interactive: false,
        }).addTo(capaMunicipios);

        if (
          datos.limites_localidad &&
          datos.limites_localidad.features.length
        ) {
          L.geoJSON(datos.limites_localidad, {
            style: {
              color: "#f97316",
              weight: 4,
              dashArray: "10 6",
              fillOpacity: 0,
              opacity: 0.95,
            },
            onEachFeature: function (feature, layer) {
              const props = feature.properties;
              const clave =
                props.clave ||
                props.municipio + "." + props.localidad;
              layer.bindPopup(
                "Límite de localidad " +
                  clave +
                  (props.nombre ? "<br>" + props.nombre : "")
              );
            },
          }).addTo(capaLimiteLocalidad);

          capaLimiteLocalidad.addTo(map);
        }

        capaManzanasComunidad.addTo(map);
        capaLocalidadesComunidad.addTo(map);
        capaSecciones.addTo(map);
        capaMunicipios.addTo(map);

        const limites = manzanas.getBounds();
        if (limites.isValid()) {
          map.fitBounds(limites, { padding: [20, 20] });
        }

        if (datos.avisos && datos.avisos.sin_geometria) {
          const aviso = document.getElementById("comunidad-avisos");
          if (aviso) {
            aviso.textContent =
              datos.avisos.sin_geometria +
              " unidad(es) sin geometría no se muestran en el mapa.";
            aviso.hidden = false;
          }
        }
      })
      .catch(function (error) {
        const aviso = document.getElementById("comunidad-avisos");
        if (aviso) {
          aviso.textContent =
            error.message || "No fue posible cargar la comunidad.";
          aviso.hidden = false;
        }
      });

    return {
      capas: {
        manzanas: capaManzanasComunidad,
        localidades: capaLocalidadesComunidad,
        secciones: capaSecciones,
        municipios: capaMunicipios,
        vecinas: capaVecinas,
        limite_localidad: capaLimiteLocalidad,
      },
      cargarVecinas: function () {
        if (capaVecinas.getLayers().length) return;
        const vecinasUrl = url.replace(/\/datos\/?$/, "/vecinas/");
        fetch(vecinasUrl, { credentials: "same-origin" })
          .then(function (respuesta) {
            if (!respuesta.ok) throw new Error("No fue posible consultar vecinas.");
            return respuesta.json();
          })
          .then(function (datos) {
            L.geoJSON(datos.manzanas, {
              style: {
                color: "#9ca3af",
                weight: 1,
                fillColor: "#d1d5db",
                fillOpacity: 0.25,
                dashArray: "3 3",
              },
              interactive: false,
            }).addTo(capaVecinas);
            capaVecinas.addTo(map);
          })
          .catch(function () {
            const aviso = document.getElementById("comunidad-avisos");
            if (aviso) {
              aviso.textContent =
                "No fue posible cargar las manzanas vecinas.";
              aviso.hidden = false;
            }
          });
      },
    };
  }

  window.Comunidades = {
    mountSeccion: mountSeccion,
    mountComunidad: mountComunidad,
    colorComunidad: colorComunidad,
  };
})();
