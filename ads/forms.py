from django import forms
from .models import Ad

class MultipleInput(forms.FileInput):
    allow_multiple_selected = True

class MultipleImages(forms.ImageField):
    widget = MultipleInput

    def clean(self, data, initial=None):
        return [super(MultipleImages, self).clean(f, initial) for f in data or []]

class AdForm(forms.ModelForm):
    photos = MultipleImages(required=False)

    class Meta:
        model = Ad
        fields = ["category", "title", "description", "price",
                  "currency", "town", "phone"]

    def clean_photos(self):
        photos = self.cleaned_data["photos"]
        if len(photos) > 8:
            raise forms.ValidationError("Maximum 8 photos.")
        if any(p.size > 5 * 1024 * 1024 for p in photos):
            raise forms.ValidationError("Each photo must be under 5 MB.")
        return photos
