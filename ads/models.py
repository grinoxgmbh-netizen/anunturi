import unicodedata
import uuid
from django.utils.translation import get_language
from io import BytesIO
from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from datetime import timedelta
from django.utils import timezone
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name="Name (Romanian)")
    name_ru = models.CharField(max_length=100, blank=True, default="",
                               verbose_name="Name (Russian)")
    name_en = models.CharField(max_length=100, blank=True, default="",
                               verbose_name="Name (English)")
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=8, blank=True, default="",
                            verbose_name="Icon (one emoji)")
    position = models.PositiveSmallIntegerField(default=100,
                                                help_text="Lower numbers come first")
    parent = models.ForeignKey(
        "self", null=True, blank=True,
        on_delete=models.PROTECT, related_name="children",
    )

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["position", "name"]

    @property
    def label(self):
        lang = (get_language() or "ro")[:2]
        return {"ru": self.name_ru, "en": self.name_en}.get(lang) or self.name

    @property
    def ancestors(self):
        chain, node = [], self.parent
        while node and len(chain) < 5:
            chain.insert(0, node)
            node = node.parent
        return chain

    @property
    def path(self):
        return " › ".join(c.label for c in self.ancestors + [self])

    def family_ids(self):
        """This category plus everything below it (up to 3 levels)."""
        ids, level = [self.pk], [self.pk]
        for _ in range(3):
            level = list(Category.objects.filter(parent_id__in=level)
                         .values_list("pk", flat=True))
            if not level:
                break
            ids += level
        return ids

    def clean(self):
        from django.core.exceptions import ValidationError
        node, depth = self.parent, 1
        while node:
            if self.pk and node.pk == self.pk:
                raise ValidationError("A category cannot be its own parent.")
            depth += 1
            node = node.parent
        if depth > 3:
            raise ValidationError("Categories can be at most 3 levels deep.")

    def __str__(self):
        return self.path
    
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
    
    @property
    def is_new(self):
        return timezone.now() - self.created < timedelta(days=1)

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
            self.image = self._resized(img, settings.PHOTO_MAX_SIZE, settings.PHOTO_QUALITY)
            self.thumb = self._resized(img, settings.THUMB_SIZE, settings.THUMB_QUALITY)
        super().save(*args, **kwargs)

    @staticmethod
    def _resized(img, size, quality):
        copy = img.copy()
        copy.thumbnail((size, size))
        buffer = BytesIO()
        copy.save(buffer, "JPEG", quality=quality, optimize=True, progressive=True)
        return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.jpg")

    def delete(self, *args, **kwargs):
        self.image.delete(save=False)
        self.thumb.delete(save=False)
        super().delete(*args, **kwargs)

    @property
    def small_url(self):
        return (self.thumb or self.image).url


class Report(models.Model):
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE, related_name="reports")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                             null=True, blank=True)
    reason = models.CharField(max_length=20, default="other", choices=[
        ("scam", "Scam"),
        ("forbidden", "Forbidden item"),
        ("wrong", "Wrong category"),
        ("other", "Other"),
    ])
    details = models.CharField(max_length=300, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.ad} ({self.reason})"

class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="favorites")
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE, related_name="favorites")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "ad"], name="unique_favorite"),
        ]