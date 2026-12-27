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


def _node(c):
    return {"id": c.pk, "label": c.label, "icon": c.icon,
            "children": [_node(k) for k in c.children.all()]}


@register.simple_tag
def category_data():
    from ads.models import Category
    top = Category.objects.filter(parent=None).prefetch_related(
        "children__children__children")
    return [_node(p) for p in top]