document.addEventListener("DOMContentLoaded", async () => {
    const buscador = document.getElementById("buscar-cliente");
    const contador = document.getElementById("contador-clientes");
    const cuerpo = document.querySelector("#tabla-clientes tbody");
    const form = document.getElementById("form-cliente");
    if (!buscador || !contador || !cuerpo) return;
    let clientes = [];
    async function cargar() {
        try {
            const datos = await window.mepApi("/api/clientes/todos/");
            clientes = datos.clientes;
            mostrar();
        } catch (error) { contador.textContent = error.message; }
    }
    function mostrar() {
        const consulta = buscador.value.trim().toLowerCase();
        const filtrados = clientes.filter(x =>
            `${x.nombre} ${x.contacto} ${x.paquete}`.toLowerCase().includes(consulta));
        contador.textContent = `${filtrados.length} cliente(s)`;
        cuerpo.replaceChildren();
        if (!filtrados.length) {
            const fila = cuerpo.insertRow();
            const celda = fila.insertCell();
            celda.colSpan = 3;
            celda.textContent = "No se encontraron clientes registrados.";
        }
        filtrados.forEach(x => {
            const fila = cuerpo.insertRow();
            fila.insertCell().textContent = x.nombre;
            fila.insertCell().textContent = x.contacto;
            const celda = fila.insertCell();
            if (x.idPaquete) {
                const enlace = document.createElement("a");
                enlace.href = `/reservas/resumen/?id=${encodeURIComponent(x.idPaquete)}`;
                enlace.textContent = x.paquete;
                celda.appendChild(enlace);
            } else celda.textContent = x.paquete;
        });
    }
    buscador.addEventListener("input", mostrar);
    form?.addEventListener("submit", async evento => {
        evento.preventDefault();
        try {
            const datos = new FormData(form);
            await window.mepApi("/api/clientes/todos/", Object.fromEntries(datos));
            form.reset();
            await cargar();
        } catch (error) { await window.mepAviso(error.message, "error"); }
    });
    await cargar();
});
