import unicodedata
import uuid
from io import BytesIO
from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from datetime import timedelta
from django.utils import timezone
from django.db import models

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey(
        "self", null=True, blank=True,
        on_delete=models.PROTECT, related_name="children",
    )

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return f"{self.parent.name} › {self.name}" if self.parent else self.name

# Create your models here.
from django.conf import settings

def default_expiry():
    return timezone.now() + timedelta(days=30)
def normalize(text):
    """Lowercase, strip accents: 'Mașină Ţară' -> 'masina tara'."""
    text = unicodedata.normalize("NFKD", (text or "").casefold())
    return "".join(c for c in text if not unicodedata.combining(c))

class Ad(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    description = models.TextField()
    price = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="MDL",
        choices=[("MDL", "MDL"), ("EUR", "EUR"), ("USD", "USD")])
    town = models.CharField(max_length=80)
    phone = models.CharField(max_length=20)
    created = models.DateTimeField(auto_now_add=True)
    expires = models.DateTimeField(default=default_expiry)
    search_text = models.TextField(editable=False, default="")
    town_search = models.CharField(max_length=80, editable=False, default="")

    @property
    def is_active(self):
        return self.expires > timezone.now()

    def save(self, *args, **kwargs):
        self.search_text = normalize(f"{self.title} {self.description}")
        self.town_search = normalize(self.town)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

class Photo(models.Model):
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="ads/")
    thumb = models.ImageField(upload_to="ads/thumbs/", blank=True)

    def save(self, *args, **kwargs):
        if self._state.adding and self.image:
            img = Image.open(self.image)
            img = ImageOps.exif_transpose(img).convert("RGB")
            self.image = self._resized(img, 1600)
            self.thumb = self._resized(img, 400)
        super().save(*args, **kwargs)

    @staticmethod
    def _resized(img, size):
        copy = img.copy()
        copy.thumbnail((size, size))
        buffer = BytesIO()
        copy.save(buffer, "JPEG", quality=82, optimize=True)
        return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.jpg")

    def delete(self, *args, **kwargs):
        self.image.delete(save=False)
        self.thumb.delete(save=False)
        super().delete(*args, **kwargs)

    @property
    def small_url(self):
        return (self.thumb or self.image).url

class Report(models.Model):
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created = models.DateTimeField(auto_now_add=True)