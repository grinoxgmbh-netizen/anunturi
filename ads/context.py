from django.conf import settings


def site(request):
    return {"site": {
        "name": settings.SITE_NAME,
        "operator": settings.OPERATOR_NAME,
        "address": settings.OPERATOR_ADDRESS,
        "email": settings.CONTACT_EMAIL,
    }}