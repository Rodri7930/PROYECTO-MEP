document.addEventListener("DOMContentLoaded", () => {
    // El servidor invalida la sesión al recibir un POST protegido por CSRF.
    const boton = document.getElementById("boton-salir");
    boton?.addEventListener("click", (evento) => {
        evento.preventDefault();
        sessionStorage.removeItem("mep_paquetes_demo");
        sessionStorage.removeItem("mep_sesion_demo");
        sessionStorage.removeItem("mep_barra_oculta");
        document.getElementById("form-salir")?.submit();
    });

    // Barra lateral auto-ocultable al elegir una opción y visible al acercar el cursor.
    const app = document.getElementById("mep-aplicacion");
    const menu = document.getElementById("mep-menu-lateral");
    const tirador = document.getElementById("mep-tirador-menu");
    if (!app || !menu) return;

    const CLAVE_MENU = "mep_barra_oculta";
    let temporizadorCierre = null;

    const esEscritorio = () => window.matchMedia("(min-width: 701px)").matches;

    const abrirBarra = () => {
        if (!esEscritorio() || !app.classList.contains("barra-oculta")) return;
        clearTimeout(temporizadorCierre);
        app.classList.add("barra-abierta");
        tirador?.setAttribute("aria-expanded", "true");
    };

    const cerrarBarra = (inmediato = false) => {
        clearTimeout(temporizadorCierre);
        const ejecutar = () => {
            app.classList.remove("barra-abierta");
            tirador?.setAttribute("aria-expanded", "false");
        };
        if (inmediato) {
            ejecutar();
        } else {
            temporizadorCierre = setTimeout(ejecutar, 160);
        }
    };

    if (sessionStorage.getItem(CLAVE_MENU) === "1" && esEscritorio()) {
        app.classList.add("barra-oculta");
    }

    menu.querySelectorAll(".enlace-menu").forEach((enlace) => {
        enlace.addEventListener("click", () => {
            sessionStorage.setItem(CLAVE_MENU, "1");
            if (esEscritorio()) {
                app.classList.add("barra-oculta");
                cerrarBarra(true);
            }
        });
    });

    menu.addEventListener("mouseenter", abrirBarra);
    menu.addEventListener("mouseleave", () => cerrarBarra(false));

    tirador?.addEventListener("click", () => {
        if (app.classList.contains("barra-abierta")) {
            cerrarBarra(true);
            tirador.blur();
        } else {
            abrirBarra();
        }
    });

    menu.addEventListener("focusin", (evento) => {
        if (evento.target && evento.target.classList?.contains("enlace-menu")) {
            abrirBarra();
        }
    });

    menu.addEventListener("focusout", (evento) => {
        if (!menu.contains(evento.relatedTarget) && !menu.matches(":hover")) {
            cerrarBarra(false);
        }
    });

    document.addEventListener("mousemove", (evento) => {
        if (!esEscritorio() || !app.classList.contains("barra-oculta")) return;
        if (evento.clientX <= 22) {
            abrirBarra();
        } else if (
            app.classList.contains("barra-abierta") &&
            evento.clientX > 280 &&
            !menu.matches(":hover")
        ) {
            cerrarBarra(false);
        }
    });
});
