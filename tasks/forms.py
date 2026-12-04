from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Task


INPUT_CLASSES = (
    "block min-h-11 w-full min-w-0 rounded-md border border-slate-500 "
    "bg-white px-3 py-2 text-slate-900 hover:border-slate-700"
)


class SignInForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = INPUT_CLASSES


class TaskForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget.attrs["class"] = INPUT_CLASSES
        self.fields["title"].help_text = (
            "Required. Enter 1 to 1,024 characters. "
            "Surrounding spaces are removed when saved."
        )

    class Meta:
        model = Task
        fields = ["title"]

    def clean_title(self):
        title = self.cleaned_data["title"].strip()

        if not title:
            raise forms.ValidationError(
                "Task title cannot be empty."
            )

        return title
