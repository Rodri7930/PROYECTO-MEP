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
        itinerarios.forEach(it => {
            const articulo = document.createElement("article");
            articulo.className = "tarjeta-itinerario";
            const detalle = document.createElement("div");
            detalle.className = "detalle-itinerario";
            const nombre = document.createElement("h2");
            nombre.textContent = it.nombre;
            const destino = document.createElement("p");
            destino.textContent = `${it.destino} · ${it.duracion} días`;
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
                    parrafo.textContent = `Día ${a.dia}: ${a.descripcion}`;
                    interior.appendChild(parrafo);
                });
                if (!it.actividades.length) interior.textContent = texto;
                dialogo.showModal();
            });
            detalle.append(nombre, destino, boton);
            articulo.appendChild(detalle);
            contenedor.appendChild(articulo);
        });
    } catch (error) {
        console.error("No se pudieron listar itinerarios", error);
    }
});
