"""Servicios de registro, roles y administración de usuarios sobre Django Auth."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.password_validation import validate_password
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction

from src.dominio.permisos_usuario import verificar_autorizacion

ROL_ASESOR = "asesor"
ROL_LIDER = "lider"
ROL_ADMINISTRADOR = "administrador"
ROLES_VALIDOS = (ROL_ASESOR, ROL_LIDER, ROL_ADMINISTRADOR)

ETIQUETAS_ROLES = {
    ROL_ASESOR: "Asesor",
    ROL_LIDER: "Líder",
    ROL_ADMINISTRADOR: "Administrador",
}


class ErrorUsuario(ValueError):
    """Error de validación o regla de negocio en gestión de usuarios."""


def asegurar_grupos_roles() -> dict[str, Group]:
    """Garantiza la existencia de los grupos nativos de Django para MEP."""
    grupos = {}
    for nombre in ROLES_VALIDOS:
        grupo, _ = Group.objects.get_or_create(name=nombre)
        grupos[nombre] = grupo
    # Asigna permisos nativos de gestión de usuarios únicamente al grupo administrador.
    modelo_usuario = get_user_model()
    ct_usuario = ContentType.objects.get_for_model(modelo_usuario)
    permisos_admin = Permission.objects.filter(
        content_type=ct_usuario,
        codename__in=["view_user", "change_user"],
    )
    if permisos_admin.exists():
        grupos[ROL_ADMINISTRADOR].permissions.add(*permisos_admin)
    return grupos


def _separar_nombre_completo(nombre_completo: str) -> tuple[str, str]:
    partes = " ".join(nombre_completo.strip().split()).split(" ", 1)
    nombre = partes[0][:150] if partes and partes[0] else ""
    apellido = partes[1][:150] if len(partes) > 1 else ""
    return nombre, apellido


def registrar_colaborador(
    *,
    nombre_completo: str,
    username: str,
    email: str,
    password: str,
):
    """Crea una cuenta nueva con rol básico asesor y estado pendiente de aprobación."""
    modelo_usuario = get_user_model()
    nombre_limpio = " ".join((nombre_completo or "").split())
    usuario_limpio = (username or "").strip()
    correo_limpio = (email or "").strip().lower()

    if not nombre_limpio or not usuario_limpio or not correo_limpio or not password:
        raise ErrorUsuario("Todos los campos son obligatorios.")

    if modelo_usuario.objects.filter(username__iexact=usuario_limpio).exists():
        raise ErrorUsuario("El nombre de usuario ya está registrado.")

    if modelo_usuario.objects.filter(email__iexact=correo_limpio).exists():
        raise ErrorUsuario("El correo electrónico ya está registrado.")

    first_name, last_name = _separar_nombre_completo(nombre_limpio)
    candidato = modelo_usuario(
        username=usuario_limpio,
        email=correo_limpio,
        first_name=first_name,
        last_name=last_name,
    )
    try:
        validate_password(password, user=candidato)
    except ValidationError as exc:
        raise ErrorUsuario(" ".join(exc.messages)) from exc

    with transaction.atomic():
        grupos = asegurar_grupos_roles()
        usuario = modelo_usuario.objects.create_user(
            username=usuario_limpio,
            email=correo_limpio,
            password=password,
            first_name=first_name,
            last_name=last_name,
            is_active=False,
            is_staff=False,
            is_superuser=False,
        )
        usuario.groups.add(grupos[ROL_ASESOR])
    return usuario


def obtener_rol_usuario(user) -> str:
    """Resuelve el rol operativo del usuario autenticado sin confiar en el cliente."""
    if not getattr(user, "is_authenticated", False):
        return ""
    # Compatibilidad con pruebas unitarias HTTP que usan SimpleNamespace sin ORM Auth.
    if not hasattr(user, "groups"):
        return ROL_ASESOR
    if not getattr(user, "is_active", True):
        return "pendiente"
    if getattr(user, "is_superuser", False):
        return ROL_ADMINISTRADOR
    nombres = set(user.groups.values_list("name", flat=True))
    for rol in (ROL_ADMINISTRADOR, ROL_LIDER, ROL_ASESOR):
        if rol in nombres:
            return rol
    return ""


def usuario_puede(user, operacion: str) -> bool:
    """Evalúa autorización reutilizando las reglas PBI-09 del dominio."""
    rol = obtener_rol_usuario(user)
    if not rol:
        return False
    return verificar_autorizacion({"rol": rol}, operacion)


def usuario_es_autenticado_real(user) -> bool:
    """Indica si la sesión corresponde a un usuario real de Django Auth activo."""
    return bool(
        getattr(user, "is_authenticated", False)
        and hasattr(user, "groups")
        and getattr(user, "is_active", False)
    )


def listar_usuarios_admin() -> list[dict]:
    """Devuelve cuentas registradas sin exponer contraseñas ni tokens."""
    modelo_usuario = get_user_model()
    asegurar_grupos_roles()
    usuarios = modelo_usuario.objects.prefetch_related("groups").order_by(
        "-date_joined", "id"
    )
    resultado = []
    for u in usuarios:
        rol = obtener_rol_usuario_incluso_inactivo(u)
        nombre_completo = f"{u.first_name} {u.last_name}".strip() or u.username
        resultado.append(
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "nombre_completo": nombre_completo,
                "rol": rol,
                "rol_etiqueta": ETIQUETAS_ROLES.get(rol, "Sin rol"),
                "activo": bool(u.is_active),
                "es_superusuario": bool(u.is_superuser),
                "fecha_registro": (
                    u.date_joined.strftime("%Y-%m-%d %H:%M") if u.date_joined else ""
                ),
            }
        )
    return resultado


def obtener_rol_usuario_incluso_inactivo(user) -> str:
    """Obtiene el rol asignado incluso cuando la cuenta aún está inactiva."""
    if getattr(user, "is_superuser", False):
        return ROL_ADMINISTRADOR
    nombres = set(user.groups.values_list("name", flat=True))
    for rol in (ROL_ADMINISTRADOR, ROL_LIDER, ROL_ASESOR):
        if rol in nombres:
            return rol
    return ROL_ASESOR


def actualizar_estado_usuario(usuario_id: int, activo: bool, actor) -> dict:
    """Aprueba o desactiva una cuenta de usuario."""
    modelo_usuario = get_user_model()
    try:
        objetivo = modelo_usuario.objects.get(pk=int(usuario_id))
    except (ValueError, TypeError, modelo_usuario.DoesNotExist) as exc:
        raise ErrorUsuario("Usuario no encontrado.") from exc
    if objetivo.id == getattr(actor, "id", None) and not activo:
        raise ErrorUsuario("No puedes desactivar tu propia cuenta activa.")
    objetivo.is_active = bool(activo)
    objetivo.save(update_fields=["is_active"])
    return {"id": objetivo.id, "activo": objetivo.is_active}


def asignar_rol_a_usuario(usuario_id: int, rol: str, actor) -> dict:
    """Asigna uno de los roles permitidos usando grupos nativos de Django."""
    rol_limpio = (rol or "").strip().lower()
    if rol_limpio not in ROLES_VALIDOS:
        raise ErrorUsuario("Rol no permitido.")
    modelo_usuario = get_user_model()
    try:
        objetivo = modelo_usuario.objects.get(pk=int(usuario_id))
    except (ValueError, TypeError, modelo_usuario.DoesNotExist) as exc:
        raise ErrorUsuario("Usuario no encontrado.") from exc
    if (
        objetivo.id == getattr(actor, "id", None)
        and rol_limpio != ROL_ADMINISTRADOR
    ):
        raise ErrorUsuario("No puedes quitarte el rol de administrador.")
    if objetivo.is_superuser and rol_limpio != ROL_ADMINISTRADOR:
        raise ErrorUsuario(
            "No se puede degradar un superusuario desde el panel web."
        )
    with transaction.atomic():
        grupos = asegurar_grupos_roles()
        objetivo.groups.remove(*grupos.values())
        objetivo.groups.add(grupos[rol_limpio])
    return {
        "id": objetivo.id,
        "rol": rol_limpio,
        "rol_etiqueta": ETIQUETAS_ROLES[rol_limpio],
    }


def restablecer_contrasena_usuario(
    usuario_id: int, nueva_contrasena: str, confirmar_contrasena: str
) -> dict:
    """Restablece la contraseña de un usuario validando políticas de Django."""
    if not nueva_contrasena or nueva_contrasena != confirmar_contrasena:
        raise ErrorUsuario("Las contraseñas no coinciden.")
    modelo_usuario = get_user_model()
    try:
        objetivo = modelo_usuario.objects.get(pk=int(usuario_id))
    except (ValueError, TypeError, modelo_usuario.DoesNotExist) as exc:
        raise ErrorUsuario("Usuario no encontrado.") from exc
    try:
        validate_password(nueva_contrasena, user=objetivo)
    except ValidationError as exc:
        raise ErrorUsuario(" ".join(exc.messages)) from exc
    objetivo.set_password(nueva_contrasena)
    objetivo.save(update_fields=["password"])
    return {"id": objetivo.id, "ok": True}
