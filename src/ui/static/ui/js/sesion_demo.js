document.addEventListener("DOMContentLoaded", () => {
    // El servidor invalida la sesión al recibir un POST protegido por CSRF.
    const boton = document.getElementById("boton-salir");
    boton?.addEventListener("click", (evento) => {
        evento.preventDefault();
        sessionStorage.removeItem("mep_paquetes_demo");
        sessionStorage.removeItem("mep_sesion_demo");
        document.getElementById("form-salir")?.submit();
    });
});
