from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from .models import User

class UserChangeForm(forms.ModelForm):
    """Форма для редактирования пользователя в админке."""
    password = ReadOnlyPasswordHashField(
        label="Password",
        help_text=(
            "Raw passwords are not stored, so there is no way to see this user's password, "
            "but you can change the password using"
             '<a href="{}">this form</a>.'
        ),
    )

    class Meta:
        model = User
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        password = self.fields.get('password')
        if password:
            password.help_text = password.help_text.format('../password/')


class UserCreationForm(forms.ModelForm):
    """Форма для создания нового пользователя в админке."""
    password = forms.CharField(label='Password', widget=forms.PasswordInput)
    repeatPassword = forms.CharField(label='Password confirmation', widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'nickname')

    def clean_prepeatPassword(self):
        # Проверяем, что оба введенных пароля совпадают
        password = self.cleaned_data.get("password")
        repeatPassword = self.cleaned_data.get("repeatPassword")
        if password and repeatPassword and password != repeatPassword:
            raise forms.ValidationError("Passwords don't match")
        return repeatPassword

    def save(self, commit=True):
        # Сохраняем пользователя с захешированным паролем
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user