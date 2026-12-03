document.addEventListener("DOMContentLoaded", () => {
    const formFiltros = document.getElementById("form-filtros-lider");
    const selUsuario = document.getElementById("filtro-auditoria-usuario");
    const inpFecha = document.getElementById("filtro-auditoria-fecha");
    const selModulo = document.getElementById("filtro-auditoria-modulo");
    const selAccion = document.getElementById("filtro-auditoria-accion");
    const btnLimpiar = document.getElementById("limpiar-filtros-lider");
    const mensajeError = document.getElementById("mensaje-panel-lider");
    const tbody = document.querySelector("#tabla-auditoria-lider tbody");
    const modal = document.getElementById("modal-detalle-actividad");
    const contenidoModal = document.getElementById("contenido-detalle-actividad");
    const btnCerrarModal = document.getElementById("cerrar-detalle-actividad");

    const kpiUsuarios = document.getElementById("kpi-usuarios");
    const kpiClientes = document.getElementById("kpi-clientes");
    const kpiReservas = document.getElementById("kpi-reservas");
    const kpiActividades = document.getElementById("kpi-actividades");

    const llenarSelect = (select, opciones, etiquetaDefault, valorActual) => {
        select.replaceChildren();
        const optBase = document.createElement("option");
        optBase.value = "";
        optBase.textContent = etiquetaDefault;
        select.appendChild(optBase);
        opciones.forEach((op) => {
            const option = document.createElement("option");
            if (typeof op === "string") {
                option.value = op;
                option.textContent = op;
            } else {
                option.value = op.valor;
                option.textContent = op.etiqueta;
            }
            if (option.value === valorActual) {
                option.selected = true;
            }
            select.appendChild(option);
        });
    };

    const abrirDetalle = (evento) => {
        contenidoModal.replaceChildren();
        const pares = [
            ["Evento", `#${evento.id_evento}`],
            ["Usuario responsable", `${evento.nombre_usuario} (${evento.usuario})`],
            ["Rol del usuario", evento.rol],
            ["Acción realizada", evento.accion_etiqueta],
            ["Módulo afectado", evento.modulo_etiqueta],
            ["ID del registro", evento.registro_id],
            ["Fecha", evento.fecha],
            ["Hora", evento.hora],
        ];
        pares.forEach(([clave, valor]) => {
            const p = document.createElement("p");
            const strong = document.createElement("strong");
            strong.textContent = `${clave}: `;
            p.appendChild(strong);
            p.appendChild(document.createTextNode(String(valor ?? "-")));
            contenidoModal.appendChild(p);
        });
        const extras = evento.detalle || {};
        const llaves = Object.keys(extras);
        if (llaves.length > 0) {
            const tituloExtras = document.createElement("p");
            const strong = document.createElement("strong");
            strong.textContent = "Información adicional:";
            tituloExtras.appendChild(strong);
            contenidoModal.appendChild(tituloExtras);
            llaves.forEach((k) => {
                const p = document.createElement("p");
                p.textContent = `• ${k}: ${extras[k]}`;
                contenidoModal.appendChild(p);
            });
        }
        if (typeof modal.showModal === "function") {
            modal.showModal();
        } else {
            modal.setAttribute("open", "open");
        }
    };

    const renderTabla = (actividades) => {
        tbody.replaceChildren();
        if (!actividades.length) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");
            td.colSpan = 8;
            td.className = "tabla-vacia";
            td.textContent = "No hay actividades registradas para los filtros indicados.";
            tr.appendChild(td);
            tbody.appendChild(tr);
            return;
        }
        actividades.forEach((ev) => {
            const tr = document.createElement("tr");
            const tdUsuario = document.createElement("td");
            tdUsuario.textContent = String(ev.usuario ?? "");
            tr.appendChild(tdUsuario);

            const tdRol = document.createElement("td");
            const badgeRol = document.createElement("span");
            badgeRol.className = "insignia-suave";
            badgeRol.textContent = String(ev.rol ?? "");
            tdRol.appendChild(badgeRol);
            tr.appendChild(tdRol);

            [
                ev.accion_etiqueta,
                ev.modulo_etiqueta,
                ev.registro_id,
                ev.fecha,
                ev.hora,
            ].forEach((texto) => {
                const td = document.createElement("td");
                td.textContent = String(texto ?? "");
                tr.appendChild(td);
            });
            const tdAccion = document.createElement("td");
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "boton-secundario boton-tabla";
            boton.textContent = "Ver detalle";
            boton.addEventListener("click", () => abrirDetalle(ev));
            tdAccion.appendChild(boton);
            tr.appendChild(tdAccion);
            tbody.appendChild(tr);
        });
    };

    const cargarPanel = async () => {
        mensajeError.hidden = true;
        const params = new URLSearchParams();
        if (selUsuario.value) params.set("usuario", selUsuario.value);
        if (inpFecha.value) params.set("fecha", inpFecha.value);
        if (selModulo.value) params.set("modulo", selModulo.value);
        if (selAccion.value) params.set("accion", selAccion.value);
        const query = params.toString() ? `?${params.toString()}` : "";
        try {
            const data = await window.mepApi(`/api/panel-lider/${query}`);
            const resumen = data.resumen || {};
            kpiUsuarios.textContent = resumen.usuarios_autorizados ?? 0;
            kpiClientes.textContent = resumen.clientes_registrados ?? 0;
            kpiReservas.textContent = resumen.reservas_registradas ?? 0;
            kpiActividades.textContent = resumen.actividades_recientes ?? 0;

            const filtros = (data.auditoria && data.auditoria.filtros_disponibles) || {};
            llenarSelect(
                selUsuario,
                filtros.usuarios || [],
                "Todos los usuarios",
                selUsuario.value
            );
            llenarSelect(
                selModulo,
                filtros.modulos || [],
                "Todos los módulos",
                selModulo.value
            );
            llenarSelect(
                selAccion,
                filtros.acciones || [],
                "Todas las acciones",
                selAccion.value
            );
            renderTabla((data.auditoria && data.auditoria.actividades) || []);
        } catch (err) {
            mensajeError.textContent = err.message || "Error al consultar actividades.";
            mensajeError.hidden = false;
        }
    };

    formFiltros?.addEventListener("submit", (e) => {
        e.preventDefault();
        cargarPanel();
    });

    btnLimpiar?.addEventListener("click", () => {
        selUsuario.value = "";
        inpFecha.value = "";
        selModulo.value = "";
        selAccion.value = "";
        cargarPanel();
    });

    btnCerrarModal?.addEventListener("click", () => {
        if (typeof modal.close === "function") {
            modal.close();
        } else {
            modal.removeAttribute("open");
        }
    });

    cargarPanel();
});
