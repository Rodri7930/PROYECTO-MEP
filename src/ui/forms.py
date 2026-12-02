"""Formularios y validaciones de Magic Experiences Perú."""

import re

from django import forms


class PaqueteForm(forms.Form):
    DESTINOS = [
        ("", "Seleccione un destino"),
        ("cusco", "Cusco"),
        ("machu_picchu", "Machu Picchu"),
        ("valle_sagrado", "Valle Sagrado"),
        ("pisac", "Pisac"),
        ("ollantaytambo", "Ollantaytambo"),
    ]

    nombre = forms.CharField(
        label="Nombre del paquete",
        max_length=100,
        required=True,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Ej. Cusco Cultural",
                "class": "campo-formulario",
            }
        ),
    )

    destino = forms.ChoiceField(
        label="Destino principal",
        choices=DESTINOS,
        required=True,
        widget=forms.Select(attrs={"class": "campo-formulario"}),
    )

    duracion = forms.IntegerField(
        label="Duración (días)",
        min_value=1,
        required=True,
        widget=forms.NumberInput(
            attrs={
                "min": "1",
                "step": "1",
                "class": "campo-formulario",
            }
        ),
    )

    pasajeros = forms.IntegerField(
        label="Pasajeros",
        min_value=1,
        required=True,
        widget=forms.NumberInput(
            attrs={
                "min": "1",
                "step": "1",
                "class": "campo-formulario",
            }
        ),
    )

    costo_objetivo = forms.DecimalField(
        label="Costo objetivo interno (USD)",
        min_value=0,
        max_digits=10,
        decimal_places=2,
        required=False,
        widget=forms.NumberInput(
            attrs={
                "min": "0",
                "step": "0.01",
                "class": "campo-formulario",
                "placeholder": "Opcional",
            }
        ),
    )

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()

        if not re.fullmatch(r"[^\W\d_]+(?:[ '\-][^\W\d_]+)*", nombre, re.UNICODE):
            raise forms.ValidationError(
                "El nombre solo debe contener letras y espacios."
            )

        return nombre


class PersonalizarPaqueteForm(PaqueteForm):
    """Formulario para personalizar un paquete existente."""

    cliente_referencia = forms.CharField(
        label="Cliente o referencia",
        max_length=150,
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "campo-formulario",
                "placeholder": "Cliente o referencia",
            }
        ),
    )

    cambio_solicitado = forms.CharField(
        label="Cambio solicitado",
        max_length=500,
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "campo-formulario",
                "placeholder": "Describe el cambio solicitado",
            }
        ),
    )

    nombre = forms.ChoiceField(
        label="Nombre del paquete",
        choices=[
            ("", "Selecciona un paquete guardado"),
        ],
        required=True,
        widget=forms.Select(attrs={"class": "campo-formulario"}),
    )

    contacto_cliente = forms.RegexField(
        label="WhatsApp o teléfono",
        regex=r"^\+?[\d\s()-]{9,20}$",
        max_length=20,
        required=True,
        error_messages={
            "invalid": "Ingresa un número de contacto válido.",
            "required": "El contacto del cliente es obligatorio.",
        },
        widget=forms.TextInput(
            attrs={
                "placeholder": "Ej. +51 984 112 233",
                "autocomplete": "tel",
                "inputmode": "tel",
                "minlength": "9",
                "maxlength": "20",
            }
        ),
    )

    class PersonalizarPaqueteForm(PaqueteForm):
        def clean_contacto_cliente(self):
            contacto = self.cleaned_data["contacto_cliente"]

            if sum(caracter.isdigit() for caracter in contacto) < 9:
                raise forms.ValidationError(
                    "El contacto debe contener al menos 9 dígitos."
                )

            return contacto

    def __init__(self, *args, paquetes=None, **kwargs):
        super().__init__(*args, **kwargs)

        opciones = [("", "Selecciona un paquete guardado")]

        if paquetes:
            opciones.extend(
                (paquete["nombre"], paquete["nombre"]) for paquete in paquetes
            )

        self.fields["nombre"].choices = opciones

        self.fields["duracion"].initial = 3
        self.fields["pasajeros"].initial = 2


class RegistroUsuarioForm(forms.Form):
    """Formulario de solicitud de registro para colaboradores MEP."""

    nombre_completo = forms.CharField(
        label="Nombre completo",
        max_length=150,
        required=True,
        error_messages={"required": "El nombre completo es obligatorio."},
        widget=forms.TextInput(
            attrs={
                "id": "registro-nombre",
                "placeholder": "Ej. Lucía Morales",
                "autocomplete": "name",
            }
        ),
    )
    username = forms.RegexField(
        label="Nombre de usuario",
        regex=r"^[A-Za-z0-9_.@-]+$",
        max_length=150,
        required=True,
        error_messages={
            "required": "El nombre de usuario es obligatorio.",
            "invalid": "El usuario solo puede contener letras, números o _.@-",
        },
        widget=forms.TextInput(
            attrs={
                "id": "registro-usuario",
                "placeholder": "Ej. lmorales",
                "autocomplete": "username",
            }
        ),
    )
    email = forms.EmailField(
        label="Correo electrónico",
        max_length=150,
        required=True,
        error_messages={
            "required": "El correo electrónico es obligatorio.",
            "invalid": "Ingresa un correo electrónico válido.",
        },
        widget=forms.EmailInput(
            attrs={
                "id": "registro-correo",
                "placeholder": "usuario@magicexperiencesperu.com",
                "autocomplete": "email",
            }
        ),
    )
    password1 = forms.CharField(
        label="Contraseña",
        required=True,
        error_messages={"required": "Ingresa una contraseña."},
        widget=forms.PasswordInput(
            attrs={
                "id": "registro-contrasena",
                "placeholder": "Mínimo 8 caracteres",
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Confirmación de contraseña",
        required=True,
        error_messages={"required": "Confirma tu contraseña."},
        widget=forms.PasswordInput(
            attrs={
                "id": "registro-confirmacion",
                "placeholder": "Repite la contraseña",
                "autocomplete": "new-password",
            }
        ),
    )

    def clean_nombre_completo(self):
        valor = " ".join(self.cleaned_data["nombre_completo"].split())
        if not valor:
            raise forms.ValidationError("El nombre completo es obligatorio.")
        return valor

    def clean_username(self):
        from django.contrib.auth import get_user_model

        valor = self.cleaned_data["username"].strip()
        if get_user_model().objects.filter(username__iexact=valor).exists():
            raise forms.ValidationError("Este nombre de usuario ya existe.")
        return valor

    def clean_email(self):
        from django.contrib.auth import get_user_model

        valor = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=valor).exists():
            raise forms.ValidationError("Este correo electrónico ya está registrado.")
        return valor

    def clean(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.password_validation import validate_password

        datos = super().clean()
        clave1 = datos.get("password1")
        clave2 = datos.get("password2")
        if clave1 and clave2 and clave1 != clave2:
            self.add_error("password2", "Las contraseñas no coinciden.")
            return datos
        if clave1:
            modelo_usuario = get_user_model()
            candidato = modelo_usuario(
                username=datos.get("username", ""),
                email=datos.get("email", ""),
                first_name=datos.get("nombre_completo", ""),
            )
            try:
                validate_password(clave1, user=candidato)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return datos

