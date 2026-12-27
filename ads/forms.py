import re

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Ad, Category

TOWNS = [
    "Chișinău", "Bălți", "Tiraspol", "Bender", "Cahul", "Ungheni", "Soroca", "Orhei",
    "Dubăsari", "Comrat", "Ceadîr-Lunga", "Strășeni", "Edineț", "Hîncești", "Căușeni",
    "Rezina", "Ialoveni", "Anenii Noi", "Criuleni", "Drochia", "Fălești", "Florești",
    "Glodeni", "Ocnița", "Rîșcani", "Sîngerei", "Ștefan Vodă", "Taraclia", "Telenești",
    "Basarabeasca", "Cimișlia", "Cantemir", "Leova", "Nisporeni", "Călărași",
    "Șoldănești", "Dondușeni", "Briceni", "Cupcini", "Vulcănești", "Durlești", "Codru",
    "Cricova", "Vadul lui Vodă", "Sîngera", "Tohatin", "Stăuceni", "Ghidighici",
]


class MultipleInput(forms.FileInput):
    allow_multiple_selected = True


class MultipleImages(forms.ImageField):
    widget = MultipleInput

    def clean(self, data, initial=None):
        return [super(MultipleImages, self).clean(f, initial) for f in data or []]


class TelInput(forms.TextInput):
    input_type = "tel"


def _leaves(node, trail=()):
    trail = trail + (node.label,)
    kids = list(node.children.all())
    if not kids:
        return [(node.pk, " › ".join(trail))]
    out = []
    for kid in kids:
        out += _leaves(kid, trail)
    return out


class AdForm(forms.ModelForm):
    towns = TOWNS   # used by the town suggestions in the template

    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        label=_("Category"),
        empty_label=_("Choose a category"),
        widget=forms.Select(attrs={"class": "form-select"}),
        error_messages={"required": _("Choose a category.")},
    )
    photos = MultipleImages(
        required=False, label=_("Photos"),
        widget=MultipleInput(attrs={"accept": "image/*", "class": "visually-hidden"}),
    )

    class Meta:
        model = Ad
        fields = ["category", "title", "description", "price", "currency", "town", "phone"]
        labels = {
            "title": _("Title"), "description": _("Description"), "price": _("Price"),
            "currency": _("Currency"), "town": _("Town"), "phone": _("Phone"),
        }
        help_texts = {
            "title": _("Brand, model and main feature, for example: iPhone 13, 128 GB, black"),
            "description": _("Condition, size, age, what is included. Do not put your phone number here."),
            "phone": _("Moldovan number, for example 069 123 456"),
        }
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "maxlength": 120,
                                            "autocomplete": "off"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 7}),
            "price": forms.NumberInput(attrs={"class": "form-control", "min": 0,
                                              "inputmode": "numeric"}),
            "currency": forms.Select(attrs={"class": "form-select"}),
            "town": forms.TextInput(attrs={"class": "form-control", "list": "towns",
                                           "autocomplete": "off"}),
            "phone": TelInput(attrs={"class": "form-control", "inputmode": "tel",
                                     "placeholder": "069 123 456"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [("", _("Choose a category"))]
        top = Category.objects.filter(parent=None).prefetch_related(
            "children__children__children")
        for p in top:
            leaves = _leaves(p)
            if len(leaves) == 1 and leaves[0][0] == p.pk:
                choices.append((p.pk, p.label))
            else:
                choices.append((p.label, leaves))
        self.fields["category"].choices = choices

    def clean_category(self):
        category = self.cleaned_data["category"]
        if category.children.exists():
            raise forms.ValidationError(_("Choose a more specific category."))
        return category

    def clean_title(self):
        title = " ".join(self.cleaned_data["title"].split())
        if len(title) < 5:
            raise forms.ValidationError(_("Enter at least %(n)s characters."), params={"n": 5})
        return title

    def clean_description(self):
        text = self.cleaned_data["description"].strip()
        if len(text) < 20:
            raise forms.ValidationError(_("Enter at least %(n)s characters."), params={"n": 20})
        return text

    def clean_phone(self):
        phone = re.sub(r"[\s\-().]", "", self.cleaned_data["phone"])
        if not re.fullmatch(r"(\+373|0)\d{8}", phone):
            raise forms.ValidationError(
                _("Enter a Moldovan number, like 069123456 or +37369123456."))
        return phone

    def clean_photos(self):
        photos = self.cleaned_data["photos"]
        if len(photos) > 8:
            raise forms.ValidationError(_("Maximum 8 photos."))
        for photo in photos:
            if photo.size > 5 * 1024 * 1024:
                raise forms.ValidationError(_("Each photo must be under 5 MB."))
        return photos