document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("form-login");
    const correo = document.getElementById("usuario-login");
    const clave = document.getElementById("contrasena-login");
    const mensaje = document.getElementById("mensaje-login");
    if (!form) return;
    // No se simula la sesión ni se guardan contraseñas en el navegador.
    form.addEventListener("submit", (evento) => {
        if (!correo.value.trim() || !clave.value) {
            evento.preventDefault();
            mensaje.textContent = "Ingresa tu correo y contraseña.";
            mensaje.hidden = false;
        }
    });
});
