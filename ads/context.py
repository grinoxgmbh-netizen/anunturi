from django.conf import settings

from .models import Category, Favorite


def site(request):
    data = {
        "site": {
            "name": settings.SITE_NAME,
            "operator": settings.OPERATOR_NAME,
            "address": settings.OPERATOR_ADDRESS,
            "email": settings.CONTACT_EMAIL,
        },
        "menu_categories": Category.objects.filter(parent=None).prefetch_related("children"),
        "fav_ids": set(),
    }
    if request.user.is_authenticated:
        data["fav_ids"] = set(Favorite.objects.filter(user=request.user)
                              .values_list("ad_id", flat=True))
    return data