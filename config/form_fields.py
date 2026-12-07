from django import forms
from django.utils.text import normalize_newlines


class NormalizedTextareaField(forms.CharField):
    """Count browser textarea line breaks consistently before max-length validation."""

    def to_python(self, value):
        return normalize_newlines(super().to_python(value))
