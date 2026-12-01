document.addEventListener("DOMContentLoaded", async () => {
    const form = document.getElementById("form-reserva-real");
    const cliente = document.getElementById("reserva-cliente");
    const paquete = document.getElementById("reserva-paquete");
    const cuerpo = document.querySelector("#tabla-reservas-reales tbody");
    const mensaje = document.getElementById("mensaje-reservas-reales");
    const fecha = document.getElementById("reserva-fecha");
    fecha.min = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    async function cargar() {
        try {
            const [clientes, paquetes, reservas] = await Promise.all([
                window.mepApi("/api/clientes/todos/"),
                window.mepApi("/api/paquetes/"),
                window.mepApi("/api/reservas/")
            ]);
            cliente.replaceChildren(new Option("Selecciona un cliente", ""));
            paquete.replaceChildren(new Option("Selecciona un paquete", ""));
            clientes.clientes.forEach(c => cliente.add(new Option(c.nombre, c.id_cliente)));
            paquetes.paquetes.forEach(p => paquete.add(new Option(p.nombre, p.id)));
            cuerpo.replaceChildren();
            reservas.reservas.forEach(r => {
                const fila = cuerpo.insertRow();
                [r.codigo, r.cliente, r.destino, r.fecha_inicio,
                    `USD ${r.monto_total.toFixed(2)}`].forEach(x => fila.insertCell().textContent = x);
                const ultima = fila.insertCell();
                const selector = document.createElement("select");
                ["pendiente", "confirmada", "cancelada"].forEach(e => selector.add(new Option(e, e)));
                selector.value = r.estado;
                selector.addEventListener("change", async () => {
                    try {
                        await window.mepApi("/api/reservas/", {
                            accion: "estado", reserva_id: r.id, estado: selector.value
                        });
                        mensaje.textContent = "Estado actualizado.";
                    } catch (error) {
                        mensaje.textContent = error.message;
                        selector.value = r.estado;
                    }
                });
                ultima.appendChild(selector);
            });
        } catch (error) { mensaje.textContent = error.message; }
    }
    form?.addEventListener("submit", async evento => {
        evento.preventDefault();
        try {
            const datos = Object.fromEntries(new FormData(form));
            const respuesta = await window.mepApi("/api/reservas/", datos);
            mensaje.textContent = `Reserva ${respuesta.codigo} creada. Cotización referencial pendiente de confirmación.`;
            form.reset();
            await cargar();
        } catch (error) { mensaje.textContent = error.message; }
    });
    await cargar();
});
