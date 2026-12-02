/* Cliente HTTP compartido y modal de aviso corporativo MEP. */
window.mepAviso = (mensaje, tipo = "exito") => {
    const modal = document.getElementById("mep-modal-aviso");
    const texto = document.getElementById("mep-aviso-texto");
    const titulo = document.getElementById("mep-aviso-titulo");
    const icono = document.getElementById("mep-aviso-icono");
    const boton = document.getElementById("mep-aviso-aceptar");
    if (!modal || !texto || !boton) {
        window.alert(mensaje);
        return Promise.resolve();
    }
    const esError = tipo === "error";
    modal.dataset.tipo = esError ? "error" : "exito";
    if (titulo) {
        titulo.textContent = esError ? "Verifica la información" : "Operación completada";
    }
    if (icono) {
        icono.textContent = esError ? "!" : "✓";
    }
    texto.textContent = String(mensaje || "");
    return new Promise((resolver) => {
        const cerrar = () => {
            boton.removeEventListener("click", alAceptar);
            modal.removeEventListener("close", alCerrar);
            resolver();
        };
        const alAceptar = () => {
            if (typeof modal.close === "function" && modal.open) {
                modal.close();
            } else {
                modal.removeAttribute("open");
                cerrar();
            }
        };
        const alCerrar = () => cerrar();
        boton.addEventListener("click", alAceptar);
        modal.addEventListener("close", alCerrar);
        if (typeof modal.showModal === "function") {
            if (!modal.open) modal.showModal();
        } else {
            modal.setAttribute("open", "open");
        }
        boton.focus();
    });
};

window.mepApi = async (ruta, datos = null) => {
    const cabeceras = {"Accept": "application/json"};
    const opciones = {credentials: "same-origin", headers: cabeceras};
    if (datos !== null) {
        const token = document.querySelector('[name="csrfmiddlewaretoken"]')?.value ||
            decodeURIComponent(document.cookie.split("; ").find(x => x.startsWith("csrftoken="))?.split("=")[1] || "");
        if (!token) throw new Error("No se encontró token CSRF. Inicia sesión nuevamente.");
        cabeceras["Content-Type"] = "application/json";
        cabeceras["X-CSRFToken"] = token;
        opciones.method = "POST";
        opciones.body = JSON.stringify(datos);
    }
    const respuesta = await fetch(ruta, opciones);
    const json = await respuesta.json().catch(() => ({}));
    if (respuesta.status === 401) {
        window.location.assign("/login/");
        throw new Error("Tu sesión ha expirado.");
    }
    if (!respuesta.ok) throw new Error(json.error || `Error HTTP ${respuesta.status}`);
    return json;
};
