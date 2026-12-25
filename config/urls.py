"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib.sitemaps.views import sitemap
from ads.sitemaps import AdSitemap, CategorySitemap, StaticSitemap
from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from ads import views

sitemaps = {
    "static": StaticSitemap,
    "categories": CategorySitemap,
    "ads": AdSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("i18n/", include("django.conf.urls.i18n")),
]

urlpatterns += i18n_patterns(
    path("privacy/", views.legal_page, {"page": "privacy"}, name="privacy"),
    path("terms/", views.legal_page, {"page": "terms"}, name="terms"),
    path("contact/", views.legal_page, {"page": "contact"}, name="contact"),
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("add/", views.add_ad, name="add_ad"),
    path("ads/", views.ad_list, name="ad_list"),
    path("category/<slug:slug>/", views.ad_list, name="category"),
    path("ad/<int:pk>/", views.ad_detail, name="ad_detail"),
    path("ad/<int:pk>/edit/", views.edit_ad, name="edit_ad"),
    path("ad/<int:pk>/delete/", views.delete_ad, name="delete_ad"),
    path("ad/<int:pk>/renew/", views.renew_ad, name="renew_ad"),
    path("ad/<int:pk>/report/", views.report_ad, name="report_ad"),
    path("ad/<int:pk>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("my/", views.my_ads, name="my_ads"),
    path("saved/", views.saved_ads, name="saved"),
    path("seller/<str:username>/", views.seller, name="seller"),
)

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)