document.addEventListener("DOMContentLoaded", async () => {
    const contenedor = document.querySelector(".cuadricula-itinerarios");
    if (!contenedor) return;
    try {
        const {itinerarios} = await window.mepApi("/api/itinerarios/");
        contenedor.replaceChildren();
        if (!itinerarios.length) {
            const mensaje = document.createElement("p");
            mensaje.textContent = "No hay itinerarios guardados. Crea uno a partir de un paquete.";
            contenedor.appendChild(mensaje);
            return;
        }
        const nombresDestino = {
            machu_picchu: "Machu Picchu",
            cusco: "Cusco",
            valle_sagrado: "Valle Sagrado",
            ollantaytambo: "Ollantaytambo",
            pisac: "Pisac",
            lima: "Lima",
            arequipa: "Arequipa",
            puno: "Puno"
        };
        const formatearDestino = (clave) => {
            if (!clave) return "Cusco";
            if (nombresDestino[clave]) return nombresDestino[clave];
            return String(clave).replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());
        };
        itinerarios.forEach(it => {
            const destinoTexto = formatearDestino(it.destino);
            const articulo = document.createElement("article");
            articulo.className = "tarjeta-itinerario";
            const detalle = document.createElement("div");
            detalle.className = "detalle-itinerario";
            const nombre = document.createElement("h2");
            nombre.textContent = it.nombre;
            const pie = document.createElement("div");
            pie.className = "pie-itinerario";
            const destino = document.createElement("p");
            destino.className = "meta-itinerario";
            destino.textContent = `${destinoTexto} · ${it.duracion} días`;
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "boton-principal boton-itinerario";
            boton.textContent = "Ver itinerario";
            boton.addEventListener("click", () => {
                const texto = it.actividades.map(a => `Día ${a.dia}: ${a.descripcion}`).join("\n\n");
                const dialogo = document.getElementById("modal-machu-picchu");
                const interior = dialogo.querySelector(".resumen-itinerario");
                interior.replaceChildren();
                const titulo = document.createElement("h2");
                titulo.textContent = it.nombre;
                interior.appendChild(titulo);
                it.actividades.forEach(a => {
                    const parrafo = document.createElement("p");
                    const etiquetaDia = document.createElement("strong");
                    etiquetaDia.textContent = `Día ${a.dia}: `;
                    parrafo.append(etiquetaDia, document.createTextNode(a.descripcion));
                    interior.appendChild(parrafo);
                });
                if (!it.actividades.length) interior.textContent = texto;
                dialogo.showModal();
            });
            pie.append(destino, boton);
            detalle.append(nombre, pie);
            articulo.appendChild(detalle);
            contenedor.appendChild(articulo);
        });
    } catch (error) {
        console.error("No se pudieron listar itinerarios", error);
    }
});
