from django import template
from django.conf import settings
from django.urls import translate_url
from django.utils.html import format_html, format_html_join

register = template.Library()


@register.simple_tag(takes_context=True)
def alternate_links(context):
    request = context["request"]
    items = [
        (code, request.build_absolute_uri(translate_url(request.path, code)))
        for code, _name in settings.LANGUAGES
    ]
    default_url = request.build_absolute_uri(
        translate_url(request.path, settings.LANGUAGE_CODE))
    links = format_html_join(
        "\n  ", '<link rel="alternate" hreflang="{}" href="{}">', items)
    return format_html(
        '{}\n  <link rel="alternate" hreflang="x-default" href="{}">',
        links, default_url)

@register.simple_tag
def category_data():
    from ads.models import Category
    return [
        {"id": p.pk, "label": p.label, "icon": p.icon,
         "children": [{"id": c.pk, "label": c.label} for c in p.children.all()]}
        for p in Category.objects.filter(parent=None).prefetch_related("children")
    ]