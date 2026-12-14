from django import forms


class SolicitarAccesoForm(forms.Form):
    email = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(
            attrs={
                "autocomplete": "email",
                "autofocus": "autofocus",
                "placeholder": "nombre@dominio.mx",
                "class": "input input-bordered w-full",
            }
        ),
    )
