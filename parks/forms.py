from django import forms

from config.form_fields import NormalizedTextareaField

from .models import Review

REVIEW_MAX_LENGTH = 2000


class ReviewForm(forms.ModelForm):
    """Shared validation for creating a review and editing your own (#41)."""

    rating = forms.TypedChoiceField(
        coerce=int,
        choices=[('', 'Select a rating')]
        + [(value, f'{value} star' + ('s' if value != 1 else '')) for value in range(1, 6)],
        label='Rating',
        error_messages={'invalid_choice': 'Choose a rating from 1 to 5 stars.'},
    )

    body = NormalizedTextareaField(
        label='Your review',
        max_length=REVIEW_MAX_LENGTH,
        help_text='Maximum 2,000 characters.',
        error_messages={'max_length': 'Review cannot exceed 2000 characters.'},
        widget=forms.Textarea(
            attrs={'rows': 4, 'placeholder': 'Share useful details about the courts, lighting or other facilities.'}
        ),
    )

    class Meta:
        model = Review
        fields = ['rating', 'body']
