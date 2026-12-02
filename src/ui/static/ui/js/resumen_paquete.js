document.addEventListener("DOMContentLoaded", async () => {
    const id = new URLSearchParams(location.search).get("id");
    let paquete;
    try {
        const datos = await window.mepApi("/api/paquetes/");
        paquete = datos.paquetes.find(p => p.id === id);
    } catch (error) { console.error(error); }
    if (!paquete) {
        document.querySelector(".resumen-datos").hidden = true;
        document.querySelector(".resumen-proveedores").hidden = true;
        document.getElementById("error-resumen").hidden = false;
        return;
    }
    const DESTINOS_ETIQUETAS = {
        cusco: "Cusco",
        machu_picchu: "Machu Picchu",
        valle_sagrado: "Valle Sagrado",
        pisac: "Pisac",
        ollantaytambo: "Ollantaytambo",
    };
    const texto = (nombre, valor) => { document.getElementById(nombre).textContent = valor; };
    texto("resumen-nombre", paquete.nombre);
    texto("resumen-tipo", paquete.tipo);
    texto("resumen-destino", DESTINOS_ETIQUETAS[paquete.destino] || paquete.destino);
    texto("resumen-duracion", `${paquete.duracion} días`);
    texto("resumen-pasajeros", paquete.pasajeros);
    texto("resumen-costo", paquete.costo_objetivo == null ? "No especificado" : `USD ${Number(paquete.costo_objetivo).toFixed(2)}`);
    document.getElementById("comparar-desde-resumen").href = `/reservas/comparar/?id=${encodeURIComponent(id)}`;
    document.getElementById("editar-desde-resumen").href =
        `${paquete.tipo === "Personalizado" ? "/reservas/personalizar/" : "/reservas/nuevo/"}?editar=${encodeURIComponent(id)}`;
    const lista = document.getElementById("lista-proveedores");
    const proveedores = paquete.proveedores || [];
    if (proveedores.length) document.getElementById("mensaje-proveedores").hidden = true;
    proveedores.forEach(proveedor => {
        const item = document.createElement("div");
        item.className = "proveedor-resumen";
        const titulo = document.createElement("strong");
        titulo.textContent = proveedor.nombre;
        const detalle = document.createElement("p");
        detalle.textContent = `${proveedor.servicio}: ${proveedor.detalle} · USD ${Number(proveedor.tarifa).toFixed(2)}`;
        item.append(titulo, detalle);
        lista.appendChild(item);
    });
    try {
        const datos = await window.mepApi(`/api/selecciones/?paquete_id=${encodeURIComponent(id)}`);
        const costo = document.createElement("p");
        costo.className = "costo-resumen-total";
        costo.textContent = `Costo total estimado: USD ${datos.costos.costo_estimado.toFixed(2)}. ${datos.costos.advertencia}`;
        lista.after(costo);
    } catch (error) { console.warn(error); }
});
