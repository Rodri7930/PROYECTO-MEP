document.addEventListener("DOMContentLoaded", async () => {
    const CLAVE = "mep_paquetes_demo";

    function obtenerPaquetes() {
        try {
            return JSON.parse(sessionStorage.getItem(CLAVE) || "[]");
        } catch {
            return [];
        }
    }

    function guardarPaquetes(paquetes) {
        sessionStorage.setItem(CLAVE, JSON.stringify(paquetes));
    }

    async function cargarPaquetesServidor() {
        try {
            const respuesta = await fetch("/api/paquetes/", {
                credentials: "same-origin"
            });
            if (!respuesta.ok) {
                throw new Error(`Error HTTP ${respuesta.status}`);
            }
            const datos = await respuesta.json();
            if (!Array.isArray(datos.paquetes)) {
                throw new Error("La API devolvió un formato inválido.");
            }
            // SQLite es la fuente de verdad. Los borradores antiguos no guardados
            // no deben aparecer como reservas persistidas.
            guardarPaquetes(datos.paquetes);
        } catch (error) {
            console.warn("No se pudieron cargar paquetes de SQLite:", error);
        }
    }

    async function guardarEnServidor(paquete, origen = null) {
        const csrf = document.querySelector(
            '#form-nuevo-paquete [name="csrfmiddlewaretoken"], ' +
            '#form-personalizar-paquete [name="csrfmiddlewaretoken"]'
        )?.value;
        if (!csrf) {
            throw new Error("Falta el token CSRF del formulario.");
        }
        const respuesta = await fetch("/api/paquetes/", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrf
            },
            body: JSON.stringify({ paquete, origen })
        });
        const datos = await respuesta.json().catch(() => ({}));
        if (!respuesta.ok) {
            throw new Error(datos.error || `Error HTTP ${respuesta.status}`);
        }
        return datos;
    }

    function sustituirIdOriginal(paquetes, anterior, nuevo) {
        if (anterior === nuevo) {
            return;
        }
        paquetes.forEach((item) => {
            if (item.id === anterior) {
                item.id = nuevo;
            }
            if (item.paquete_original_id === anterior) {
                item.paquete_original_id = nuevo;
            }
        });
    }

    await cargarPaquetesServidor();


    // MODO EDICIÓN: IDENTIFICAR EL PAQUETE

    const parametrosEdicion = new URLSearchParams(window.location.search);
    const idEdicion = parametrosEdicion.get("editar");

    const paqueteEdicion = idEdicion
        ? obtenerPaquetes().find((paquete) => paquete.id === idEdicion)
        : null;

        // Evitar editar un paquete inexistente.
    if (idEdicion && !paqueteEdicion) {
        const formularioActivo = document.querySelector(
            "#form-nuevo-paquete, #form-personalizar-paquete"
        );

        if (formularioActivo) {
            const mensaje = document.createElement("p");
            mensaje.className = "errores-campo";
            mensaje.setAttribute("role", "alert");
            mensaje.textContent =
                "El paquete que intentas editar no existe o ya no está disponible.";

            formularioActivo.before(mensaje);

            formularioActivo.hidden = true;
        }
    }

    function cargarDatosEdicion(formulario, paquete) {
        if (!formulario || !paquete) {
            return;
        }

        const campos = {
            destino: paquete.destino,
            duracion: paquete.duracion,
            pasajeros: paquete.pasajeros,
            costo_objetivo: paquete.costo_objetivo,
            cliente_referencia: paquete.cliente_referencia,
            contacto_cliente: paquete.contacto_cliente,
            cambio_solicitado: paquete.cambio_solicitado
        };

        Object.entries(campos).forEach(([nombre, valor]) => {
            const campo = formulario.elements.namedItem(nombre);

            if (campo && valor !== undefined && valor !== null) {
                campo.value = valor;
            }
        });

        // Nombre del paquete
        const campoNombre = formulario.elements.namedItem("nombre");

        if (campoNombre) {
            if (campoNombre.tagName === "SELECT") {
                campoNombre.value =
                    paquete.paquete_original_id || paquete.id;
            } else {
                campoNombre.value = paquete.nombre;
            }
        }

        const botonRegistrar = formulario.querySelector(
            'button[type="submit"]'
        );

        if (botonRegistrar) {
            botonRegistrar.textContent = "Guardar cambios";
        }
    }

    // CARGAR PAQUETES EN PERSONALIZAR

    const formularioPersonalizar = document.getElementById(
        "form-personalizar-paquete"
    );


if (formularioPersonalizar) {
    const selector = formularioPersonalizar.querySelector('[name="nombre"]');

    const campoCliente = formularioPersonalizar.querySelector(
        '[name="cliente_referencia"]'
    );
    const campoContacto = formularioPersonalizar.querySelector(
        '[name="contacto_cliente"]'
    );
    const campoCambio = formularioPersonalizar.querySelector(
        '[name="cambio_solicitado"]'
    );
    const campoDestino = formularioPersonalizar.querySelector(
        '[name="destino"]'
    );
    const campoDuracion = formularioPersonalizar.querySelector(
        '[name="duracion"]'
    );
    const campoPasajeros = formularioPersonalizar.querySelector(
        '[name="pasajeros"]'
    );
    const campoCosto = formularioPersonalizar.querySelector(
        '[name="costo_objetivo"]'
    );

    const paquetes = obtenerPaquetes();

    // Mostrar únicamente paquetes originales como punto de partida.
    if (selector) {
        selector.replaceChildren();

        const opcionInicial = document.createElement("option");
        opcionInicial.value = "";
        opcionInicial.textContent = "Selecciona un paquete guardado";
        selector.appendChild(opcionInicial);

        paquetes
            .filter((paquete) => paquete.tipo !== "Personalizado")
            .forEach((paquete) => {
                const opcion = document.createElement("option");
                opcion.value = paquete.id;
                opcion.textContent = paquete.nombre;
                selector.appendChild(opcion);
            });

        // Autocompletar los datos al seleccionar un paquete.
        selector.addEventListener("change", () => {
            const paqueteSeleccionado = paquetes.find(
                (paquete) => paquete.id === selector.value
            );

            if (!paqueteSeleccionado) {
                return;
            }

            campoDestino.value = paqueteSeleccionado.destino || "";
            campoDuracion.value = paqueteSeleccionado.duracion || 1;
            campoPasajeros.value = paqueteSeleccionado.pasajeros || 1;
            campoCosto.value = paqueteSeleccionado.costo_objetivo ?? "";
        });

        // Cargar datos cuando editamos un paquete personalizado.
        if (paqueteEdicion && paqueteEdicion.tipo === "Personalizado") {
            cargarDatosEdicion(formularioPersonalizar, paqueteEdicion);
        }
    }

    // Guardar la versión personalizada.
    formularioPersonalizar.addEventListener("submit", async (evento) => {
        evento.preventDefault();

        if (!formularioPersonalizar.reportValidity()) {
            return;
        }

        const paqueteOriginal = paquetes.find(
            (paquete) => paquete.id === selector.value
        );

        if (!paqueteOriginal) {
            await window.mepAviso("Debes seleccionar un paquete registrado.", "error");
            return;
        }

        const cliente = campoCliente.value.trim();
        const cambio = campoCambio.value.trim();
        const contacto = campoContacto.value.trim();

        if (!cliente || !cambio || !contacto) {
            await window.mepAviso("Completa todos los campos requeridos.", "error");
            return;
        }

        // Validar el formato del contacto.
        const contactoValido = /^\+?[\d\s()-]{9,20}$/.test(contacto);
        const cantidadDigitos = contacto.replace(/\D/g, "").length;

        if (!contactoValido || cantidadDigitos < 9) {
            await window.mepAviso("Ingresa un WhatsApp o teléfono válido de al menos 9 dígitos.", "error");
            campoContacto.focus();
            return;
        }

        // Validar duración, pasajeros y costo objetivo.

        const duracion = Number(campoDuracion.value);
        const pasajeros = Number(campoPasajeros.value);

        const costoTexto = campoCosto.value.trim();
        const costo = costoTexto === "" ? null : Number(costoTexto);

        if (!Number.isInteger(duracion) || duracion < 1) {
            await window.mepAviso("La duración debe ser de al menos 1 día.", "error");
            campoDuracion.focus();
            return;
        }

        if (!Number.isInteger(pasajeros) || pasajeros < 1) {
            await window.mepAviso("Debe registrarse al menos 1 pasajero.", "error");
            campoPasajeros.focus();
            return;
        }

        if (
            costo !== null &&
            (!Number.isFinite(costo) || costo < 0)
        ) {
            await window.mepAviso("El costo objetivo no puede ser negativo.", "error");
            campoCosto.focus();
            return;
        }

        const paquetesActualizados = obtenerPaquetes();

        if (idEdicion) {
            // EDITAR PAQUETE PERSONALIZADO
            const indice = paquetesActualizados.findIndex(
                (item) => item.id === idEdicion && item.tipo === "Personalizado"
            );

            if (indice === -1) {
                await window.mepAviso("No se encontró el paquete personalizado.", "error");
                return;
            }

            paquetesActualizados[indice] = {
                ...paquetesActualizados[indice],
                nombre: `${paqueteOriginal.nombre} - Personalizado`,
                destino: campoDestino.value,
                duracion,
                pasajeros,
                costo_objetivo: costo,
                cliente_referencia: cliente,
                contacto_cliente: contacto,
                cambio_solicitado: cambio,
                paquete_original_id: paqueteOriginal.id
            };

            try {
                const resultado = await guardarEnServidor(
                    paquetesActualizados[indice], paqueteOriginal
                );
                sustituirIdOriginal(
                    paquetesActualizados, paqueteOriginal.id, resultado.origen_id
                );
                paquetesActualizados[indice].id = resultado.id;
                paquetesActualizados[indice].paquete_original_id = resultado.origen_id;
                guardarPaquetes(paquetesActualizados);
                await window.mepAviso("Los cambios del paquete personalizado se guardaron correctamente.", "exito");
                window.location.href =
                    `/reservas/resumen/?id=${encodeURIComponent(resultado.id)}`;
            } catch (error) {
                await window.mepAviso(`No se pudo guardar el paquete en SQLite: ${error.message}`, "error");
            }
        } else {
            // REGISTRAR UN NUEVO PAQUETE PERSONALIZADO
            const nuevoPaquete = {
                id: `demo-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
                nombre: `${paqueteOriginal.nombre} - Personalizado`,
                destino: campoDestino.value,
                duracion,
                pasajeros,
                costo_objetivo: costo,
                cliente_referencia: cliente,
                contacto_cliente: contacto,
                cambio_solicitado: cambio,
                paquete_original_id: paqueteOriginal.id,
                tipo: "Personalizado",
                estado: "En revisión",
                proveedores: []
            };

            try {
                const resultado = await guardarEnServidor(nuevoPaquete, paqueteOriginal);
                sustituirIdOriginal(
                    paquetesActualizados, paqueteOriginal.id, resultado.origen_id
                );
                nuevoPaquete.id = resultado.id;
                nuevoPaquete.paquete_original_id = resultado.origen_id;
                paquetesActualizados.push(nuevoPaquete);
                guardarPaquetes(paquetesActualizados);
                await window.mepAviso(`El paquete "${nuevoPaquete.nombre}" se registró correctamente.`, "exito");
                window.location.href = "/reservas/";
            } catch (error) {
                await window.mepAviso(`No se pudo guardar el paquete en SQLite: ${error.message}`, "error");
            }
        }

    });
}

    // REGISTRAR PAQUETE DEMOSTRATIVO

    const formulario = document.getElementById("form-nuevo-paquete");

    if (formulario) {

        if (paqueteEdicion && paqueteEdicion.tipo !== "Personalizado") {
            cargarDatosEdicion(formulario, paqueteEdicion);
        }

        formulario.addEventListener("submit", async (evento) => {
            evento.preventDefault();

            if (!formulario.reportValidity()) {
                return;
            }

            const datos = new FormData(formulario);

            const nombre = String(datos.get("nombre") || "").trim();
            const destino = String(datos.get("destino") || "").trim();
            const duracion = Number(datos.get("duracion"));
            const pasajeros = Number(datos.get("pasajeros"));
            const costoTexto = String(
                datos.get("costo_objetivo") || ""
            ).trim();

            const costo = costoTexto === "" ? null : Number(costoTexto);

            if (
                !nombre ||
                !destino ||
                !Number.isInteger(duracion) ||
                duracion < 1 ||
                !Number.isInteger(pasajeros) ||
                pasajeros < 1 ||
                (costo !== null && (!Number.isFinite(costo) || costo < 0))
            ) {
                await window.mepAviso("Revisa los datos ingresados.", "error");
                return;
            }

            const paquetes = obtenerPaquetes();

            if (idEdicion) {
                // EDITAR: actualizar el registro existente.
                const indice = paquetes.findIndex(
                    (item) => item.id === idEdicion && item.tipo !== "Personalizado"
                );

                if (indice === -1) {
                    await window.mepAviso("No se encontró el paquete que deseas editar.", "error");
                    return;
                }

                paquetes[indice] = {
                    ...paquetes[indice],
                    nombre,
                    destino,
                    duracion,
                    pasajeros,
                    costo_objetivo: costo
                };

                try {
                    const resultado = await guardarEnServidor(paquetes[indice]);
                    sustituirIdOriginal(paquetes, idEdicion, resultado.id);
                    guardarPaquetes(paquetes);
                    await window.mepAviso("Los cambios del paquete se guardaron correctamente.", "exito");
                    window.location.href =
                        `/reservas/resumen/?id=${encodeURIComponent(resultado.id)}`;
                } catch (error) {
                    await window.mepAviso(`No se pudo guardar el paquete en SQLite: ${error.message}`, "error");
                }
            } else {
                // REGISTRAR: crear un paquete nuevo.
                const paquete = {
                    id: `demo-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
                    nombre,
                    destino,
                    duracion,
                    pasajeros,
                    costo_objetivo: costo,
                    tipo: "Nuevo",
                    estado: "En preparación"
                };

                try {
                    const resultado = await guardarEnServidor(paquete);
                    paquete.id = resultado.id;
                    paquetes.push(paquete);
                    guardarPaquetes(paquetes);
                    await window.mepAviso(`El paquete "${paquete.nombre}" se registró correctamente.`, "exito");
                    window.location.href = "/reservas/";
                } catch (error) {
                    await window.mepAviso(`No se pudo guardar el paquete en SQLite: ${error.message}`, "error");
                }
            }

        });
    }

    // MOSTRAR PAQUETES EN RESERVAS

    const tabla = document.getElementById("tabla-paquetes");

    if (tabla) {
        const cuerpo = tabla.querySelector("tbody");
        const paquetes = obtenerPaquetes();

        if (!cuerpo || paquetes.length === 0) {
            return;
        }

        cuerpo.replaceChildren();

        paquetes.forEach((paquete) => {
            const fila = document.createElement("tr");

            const nombre = document.createElement("td");
            nombre.textContent = paquete.nombre;

            const tipo = document.createElement("td");
            tipo.textContent = paquete.tipo;

            const estado = document.createElement("td");
            const textoEstado = paquete.estado || "En preparación";
            const insignia = document.createElement("span");
            insignia.className =
                textoEstado === "En revisión" ? "estado-pendiente" : "estado-activo";
            insignia.textContent = textoEstado;
            estado.appendChild(insignia);

            const acciones = document.createElement("td");

            const resumen = document.createElement("a");
            resumen.href = `/reservas/resumen/?id=${encodeURIComponent(paquete.id)}`;
            resumen.textContent = "Ver resumen";
            resumen.className = "boton-secundario boton-tabla";

            const comparar = document.createElement("a");

            comparar.href =
                `/reservas/comparar/?id=${encodeURIComponent(paquete.id)}`;

            comparar.textContent = "Comparar";
            comparar.className = "boton-principal boton-tabla";

            acciones.append(resumen, " ", comparar);

            fila.append(nombre, tipo, estado, acciones);
            cuerpo.appendChild(fila);
        });
    }
});
