document.addEventListener("DOMContentLoaded", () => {
    const tbody = document.querySelector("#tabla-usuarios-admin tbody");
    const mensaje = document.getElementById("mensaje-usuarios-admin");
    const modalClave = document.getElementById("modal-clave-usuario");
    const textoUsuarioClave = document.getElementById("texto-usuario-clave");
    const formClave = document.getElementById("form-restablecer-clave");
    const inputUsuarioId = document.getElementById("clave-usuario-id");
    const inputClaveNueva = document.getElementById("clave-nueva");
    const inputClaveConf = document.getElementById("clave-confirmacion");
    const errorModalClave = document.getElementById("error-modal-clave");
    const btnCerrarModalClave = document.getElementById("cerrar-modal-clave");

    const mostrarEstado = (texto, esError = false) => {
        mensaje.textContent = texto;
        mensaje.className = esError ? "errores-campo" : "";
    };

    const abrirModalClave = (usuario) => {
        inputUsuarioId.value = usuario.id;
        inputClaveNueva.value = "";
        inputClaveConf.value = "";
        errorModalClave.hidden = true;
        textoUsuarioClave.textContent =
            `Usuario: ${usuario.nombre_completo} (${usuario.username})`;
        if (typeof modalClave.showModal === "function") {
            modalClave.showModal();
        } else {
            modalClave.setAttribute("open", "open");
        }
    };

    const cerrarModalClave = () => {
        if (typeof modalClave.close === "function") {
            modalClave.close();
        } else {
            modalClave.removeAttribute("open");
        }
    };

    const cargarUsuarios = async () => {
        try {
            const data = await window.mepApi("/api/usuarios/");
            const usuarios = data.usuarios || [];
            const roles = data.roles || [];
            tbody.replaceChildren();

            if (!usuarios.length) {
                const tr = document.createElement("tr");
                const td = document.createElement("td");
                td.colSpan = 6;
                td.className = "tabla-vacia";
                td.textContent = "No hay usuarios registrados.";
                tr.appendChild(td);
                tbody.appendChild(tr);
                return;
            }

            usuarios.forEach((u) => {
                const tr = document.createElement("tr");

                const tdNombre = document.createElement("td");
                tdNombre.textContent = u.nombre_completo;
                tr.appendChild(tdNombre);

                const tdUser = document.createElement("td");
                tdUser.textContent = u.username;
                tr.appendChild(tdUser);

                const tdEmail = document.createElement("td");
                tdEmail.textContent = u.email || "-";
                tr.appendChild(tdEmail);

                const tdEstado = document.createElement("td");
                const insignia = document.createElement("span");
                insignia.className = u.activo ? "estado-activo" : "estado-pendiente";
                insignia.textContent = u.activo ? "Autorizado" : "Pendiente";
                tdEstado.appendChild(insignia);
                tr.appendChild(tdEstado);

                const tdRol = document.createElement("td");
                const selectRol = document.createElement("select");
                selectRol.className = "campo-formulario";
                selectRol.disabled = Boolean(u.es_superusuario);
                roles.forEach((r) => {
                    const op = document.createElement("option");
                    op.value = r.valor;
                    op.textContent = r.etiqueta;
                    if (r.valor === u.rol) op.selected = true;
                    selectRol.appendChild(op);
                });
                selectRol.addEventListener("change", async () => {
                    try {
                        await window.mepApi("/api/usuarios/", {
                            accion: "rol",
                            usuario_id: u.id,
                            rol: selectRol.value,
                        });
                        mostrarEstado(`Rol actualizado para ${u.username}.`);
                        await cargarUsuarios();
                    } catch (err) {
                        mostrarEstado(err.message, true);
                        await cargarUsuarios();
                    }
                });
                tdRol.appendChild(selectRol);
                tr.appendChild(tdRol);

                const tdAcciones = document.createElement("td");
                tdAcciones.className = "acciones-tabla-usuario";

                const btnEstado = document.createElement("button");
                btnEstado.type = "button";
                btnEstado.className = u.activo
                    ? "boton-secundario boton-tabla"
                    : "boton-principal boton-tabla";
                btnEstado.textContent = u.activo ? "Desactivar" : "Aprobar";
                btnEstado.addEventListener("click", async () => {
                    try {
                        await window.mepApi("/api/usuarios/", {
                            accion: "estado",
                            usuario_id: u.id,
                            activo: !u.activo,
                        });
                        mostrarEstado(
                            u.activo
                                ? `Cuenta ${u.username} desactivada.`
                                : `Cuenta ${u.username} aprobada.`
                        );
                        await cargarUsuarios();
                    } catch (err) {
                        mostrarEstado(err.message, true);
                    }
                });
                tdAcciones.appendChild(btnEstado);

                const btnClave = document.createElement("button");
                btnClave.type = "button";
                btnClave.className = "boton-secundario boton-tabla";
                btnClave.textContent = "Restablecer acceso";
                btnClave.addEventListener("click", () => abrirModalClave(u));
                tdAcciones.appendChild(btnClave);

                tr.appendChild(tdAcciones);
                tbody.appendChild(tr);
            });
        } catch (err) {
            mostrarEstado(err.message || "Error consultando usuarios.", true);
        }
    };

    formClave?.addEventListener("submit", async (e) => {
        e.preventDefault();
        errorModalClave.hidden = true;
        try {
            await window.mepApi("/api/usuarios/", {
                accion: "restablecer_clave",
                usuario_id: Number(inputUsuarioId.value),
                nueva_contrasena: inputClaveNueva.value,
                confirmar_contrasena: inputClaveConf.value,
            });
            cerrarModalClave();
            mostrarEstado("Contraseña restablecida correctamente.");
        } catch (err) {
            errorModalClave.textContent = err.message;
            errorModalClave.hidden = false;
        }
    });

    btnCerrarModalClave?.addEventListener("click", cerrarModalClave);

    cargarUsuarios();
});
