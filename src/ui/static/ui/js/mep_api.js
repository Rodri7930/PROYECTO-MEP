/* Cliente HTTP compartido: el servidor y SQLite son la fuente de verdad. */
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
