document.addEventListener("DOMContentLoaded", async () => {
    const formulario = document.getElementById("form-proveedor");
    const cuerpo = document.querySelector("#tabla-proveedores tbody");
    const mensaje = document.getElementById("mensaje-proveedores-admin");
    async function cargar() {
        try {
            const datos = await window.mepApi("/api/proveedores/catalogo/");
            cuerpo.replaceChildren();
            if (!datos.catalogo.length) {
                const fila = cuerpo.insertRow();
                const celda = fila.insertCell();
                celda.colSpan = 5;
                celda.textContent = "Todavía no hay tarifas registradas.";
            }
            datos.catalogo.forEach(p => {
                const fila = cuerpo.insertRow();
                fila.insertCell().textContent = p.proveedor;
                const tdCat = fila.insertCell();
                const badgeCat = document.createElement("span");
                badgeCat.className = "insignia-suave";
                badgeCat.textContent = p.categoria;
                tdCat.appendChild(badgeCat);
                fila.insertCell().textContent = p.servicio;
                const tdTemp = fila.insertCell();
                const badgeTemp = document.createElement("span");
                badgeTemp.className = "insignia-temporada";
                badgeTemp.textContent = p.temporada;
                tdTemp.appendChild(badgeTemp);
                fila.insertCell().textContent = `${p.moneda} ${p.precio.toFixed(2)}`;
            });
        } catch (error) { mensaje.textContent = error.message; }
    }
    document.getElementById("form-tipo-cambio")?.addEventListener("submit", async e => {
        e.preventDefault();
        try {
            const datos = Object.fromEntries(new FormData(e.currentTarget));
            await window.mepApi("/api/tipos-cambio/", datos);
            mensaje.textContent = "Tipo de cambio guardado.";
            await cargar();
        } catch (error) { mensaje.textContent = error.message; }
    });
    formulario?.addEventListener("submit", async e => {
        e.preventDefault();
        const datos = Object.fromEntries(new FormData(formulario));
        try {
            await window.mepApi("/api/proveedores/", datos);
            mensaje.textContent = "Proveedor, servicio y tarifa registrados.";
            formulario.reset();
            await cargar();
        } catch (error) { mensaje.textContent = error.message; }
    });
    await cargar();
});
