document.addEventListener("DOMContentLoaded", async () => {
    const selector = document.getElementById("paquete");
    const destino = document.getElementById("destino");
    const duracion = document.getElementById("duracion");
    const contenedor = document.getElementById("actividades-itinerario");
    const boton = document.getElementById("guardar-itinerario");
    const mensaje = document.getElementById("mensaje-itinerario");
    if (!selector || !contenedor || !boton) return;
    let paquetes = [];
    let itinerarios = [];
    try {
        const [datos, itins] = await Promise.all([
            window.mepApi("/api/paquetes/"), window.mepApi("/api/itinerarios/")
        ]);
        paquetes = datos.paquetes;
        itinerarios = itins.itinerarios;
        selector.replaceChildren();
        const vacia = new Option("Selecciona un paquete guardado", "");
        selector.add(vacia);
        paquetes.forEach(p => selector.add(new Option(p.nombre, p.id)));
    } catch (error) {
        mensaje.textContent = `No se pudieron cargar paquetes: ${error.message}`;
        mensaje.hidden = false;
        selector.replaceChildren(new Option("Error de conexión", ""));
        return;
    }
    function validar() {
        const campos = [...contenedor.querySelectorAll("textarea")];
        boton.disabled = !selector.value || !campos.length ||
            campos.some(c => !/[a-záéíóúüñ]/i.test(c.value));
        return !boton.disabled;
    }
    selector.addEventListener("change", () => {
        mensaje.hidden = true;
        const paquete = paquetes.find(p => p.id === selector.value);
        destino.value = paquete?.destino || "";
        duracion.value = paquete?.duracion || "";
        contenedor.replaceChildren();
        if (!paquete) { boton.disabled = true; return; }
        const anterior = itinerarios.find(it => it.paquete_id === paquete.id);
        for (let dia = 1; dia <= paquete.duracion; dia++) {
            const grupo = document.createElement("div");
            grupo.className = "grupo-campo";
            const etiqueta = document.createElement("label");
            etiqueta.htmlFor = `actividad-dia-${dia}`;
            etiqueta.textContent = `Día ${dia} *`;
            const textarea = document.createElement("textarea");
            textarea.id = etiqueta.htmlFor;
            textarea.className = "campo-formulario";
            textarea.rows = 3;
            textarea.maxLength = 3000;
            textarea.required = true;
            textarea.value = anterior?.actividades.find(a => a.dia === dia)?.descripcion || "";
            grupo.append(etiqueta, textarea);
            contenedor.appendChild(grupo);
        }
        validar();
    });
    contenedor.addEventListener("input", validar);
    boton.addEventListener("click", async () => {
        if (!validar()) return;
        const anterior = itinerarios.find(it => it.paquete_id === selector.value);
        try {
            await window.mepApi("/api/itinerarios/", {
                id: anterior?.id || null,
                paquete_id: selector.value,
                nombre: `Itinerario - ${paquetes.find(p => p.id === selector.value).nombre}`,
                actividades: [...contenedor.querySelectorAll("textarea")].map(t => t.value.trim())
            });
            location.assign("/itinerarios/");
        } catch (error) {
            mensaje.textContent = error.message;
            mensaje.hidden = false;
        }
    });
});
