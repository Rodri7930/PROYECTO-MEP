/* Comparación real PBI-03 y selección persistente de tarifas de proveedores. */
document.addEventListener("DOMContentLoaded", async () => {
    const formulario = document.getElementById("form-comparacion");
    if (!formulario) return;
    const tabla = document.getElementById("tabla-resultados");
    const informacion = document.getElementById("informacion-paquete");
    const resultados = document.getElementById("resultados-comparacion");
    const mensaje = document.getElementById("mensaje-comparacion");
    const id = new URLSearchParams(location.search).get("id");
    const resumen = `/reservas/resumen/?id=${encodeURIComponent(id || "")}`;
    document.getElementById("volver-resumen").href = resumen;
    document.getElementById("ver-resumen-comparacion").href = resumen;
    let paquete = null;
    let ofertas = [];
    try {
        const datos = await window.mepApi("/api/paquetes/");
        paquete = datos.paquetes.find(p => p.id === id);
    } catch (error) {
        informacion.textContent = error.message;
        formulario.hidden = true;
        return;
    }
    if (!paquete) {
        informacion.textContent = "No existe el paquete solicitado en SQLite.";
        formulario.hidden = true;
        return;
    }
    informacion.textContent = `Paquete: ${paquete.nombre} · ${paquete.pasajeros} pasajeros · ${paquete.duracion} días`;
    paquete.proveedores = paquete.proveedores || [];
    function actualizarContador() {
        document.getElementById("ver-resumen-comparacion").textContent =
            `Ver resumen del paquete (${paquete.proveedores.length} elegidos)`;
    }
    actualizarContador();

    async function seleccionar(item, accion, cantidad = 1) {
        try {
            await window.mepApi("/api/selecciones/", {
                paquete_id: paquete.id, tarifa_id: item.tarifa_id, accion, cantidad
            });
            const datos = await window.mepApi(`/api/selecciones/?paquete_id=${encodeURIComponent(paquete.id)}`);
            paquete.proveedores = datos.costos.servicios;
            actualizarContador();
            mostrarResultados();
        } catch (error) { await window.mepAviso(error.message, "error"); }
    }

    function mostrarResultados() {
        tabla.replaceChildren();
        const cantidad = Number(document.getElementById("cantidad-proveedores").value) || 3;
        const elegidos = ofertas.slice(0, cantidad);
        if (!elegidos.length) {
            const fila = tabla.insertRow();
            const celda = fila.insertCell();
            celda.colSpan = 5;
            celda.textContent = "No hay tarifas reales para esos filtros. Registra servicios en Proveedores.";
            return;
        }
        elegidos.forEach((item, i) => {
            const seleccionado = paquete.proveedores.some(p => p.tarifa_id === item.tarifa_id);
            const fila = tabla.insertRow();
            [i + 1, item.nombre, item.detalle,
                `USD ${Number(item.tarifa).toFixed(2)} · ${item.unidad}`].forEach(valor => {
                fila.insertCell().textContent = valor;
            });
            const celdaAccion = fila.insertCell();
            const cantidad = document.createElement("input");
            cantidad.type = "number";
            cantidad.min = "1";
            cantidad.max = "10000";
            cantidad.step = "1";
            cantidad.title = "Unidades de servicio para la cotización";
            cantidad.setAttribute("aria-label", "Cantidad de unidades de servicio");
            cantidad.style.width = "5rem";
            cantidad.value = String(paquete.proveedores.find(p => p.tarifa_id === item.tarifa_id)?.cantidad || 1);
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "boton-secundario";
            boton.textContent = seleccionado ? "Quitar selección" : "Seleccionar";
            boton.addEventListener("click", () => {
                if (!cantidad.reportValidity()) return;
                seleccionar(item, seleccionado ? "quitar" : "agregar", Number(cantidad.value));
            });
            celdaAccion.append(cantidad, boton);
        });
    }

    formulario.addEventListener("submit", async evento => {
        evento.preventDefault();
        const servicio = document.getElementById("servicio").value;
        const temporada = document.getElementById("temporada").value;
        const maximo = document.getElementById("tarifa-maxima").value;
        const parametros = new URLSearchParams({servicio, temporada, pasajeros: paquete.pasajeros});
        if (maximo !== "") parametros.set("tarifa_maxima", maximo);
        try {
            const datos = await window.mepApi(`/api/proveedores/?${parametros}`);
            ofertas = datos.proveedores;
            mostrarResultados();
            mensaje.textContent = `Se encontraron ${ofertas.length} tarifas referenciales reales. Indica las unidades de cada servicio para calcular el costo. La disponibilidad debe confirmarse con cada proveedor.`;
            resultados.hidden = false;
        } catch (error) { mensaje.textContent = error.message; resultados.hidden = false; }
    });
});
