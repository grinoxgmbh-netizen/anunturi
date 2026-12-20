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
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from ads import views

urlpatterns = [
    path("seller/<str:username>/", views.seller, name="seller"),
    path("ad/<int:pk>/renew/", views.renew_ad, name="renew_ad"),
    path("ads/", views.ad_list, name="ad_list"),
    path("category/<slug:slug>/", views.ad_list, name="category"),
    path("ad/<int:pk>/report/", views.report_ad, name="report_ad"),
    path("my/", views.my_ads, name="my_ads"),
    path("ad/<int:pk>/edit/", views.edit_ad, name="edit_ad"),
    path("ad/<int:pk>/delete/", views.delete_ad, name="delete_ad"),
    path("ad/<int:pk>/", views.ad_detail, name="ad_detail"),
    path("add/", views.add_ad, name="add_ad"),
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("accounts/", include("django.contrib.auth.urls")),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)