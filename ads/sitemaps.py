from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils import timezone

from .models import Ad, Category


class BaseSitemap(Sitemap):
    i18n = True          # one entry per language
    alternates = True    # tells Google the other language versions
    x_default = True
    protocol = "http" if settings.DEBUG else "https"


class StaticSitemap(BaseSitemap):
    def items(self):
        return ["home", "ad_list", "terms", "privacy", "contact"]

    def location(self, item):
        return reverse(item)


class CategorySitemap(BaseSitemap):
    def items(self):
        return Category.objects.all()

    def location(self, obj):
        return reverse("category", args=[obj.slug])


class AdSitemap(BaseSitemap):
    def items(self):
        return Ad.objects.filter(expires__gt=timezone.now()).order_by("-created")

    def lastmod(self, obj):
        return obj.created

    def location(self, obj):
        return reverse("ad_detail", args=[obj.pk])