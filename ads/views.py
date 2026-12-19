from django.core.paginator import Paginator

from django.db.models import Q
from .models import Category
from django.shortcuts import get_object_or_404
from .models import Ad
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import render, redirect

def home(request):
    return render(request, "home.html", {
        "ads": Ad.objects.order_by("-created")[:8],
        "categories": Category.objects.filter(parent=None),
    })

def ad_list(request, slug=None):
    q = request.GET.get("q", "").strip()
    town = request.GET.get("town", "").strip()
    currency = request.GET.get("currency", "")
    price_min = request.GET.get("price_min", "").strip()
    price_max = request.GET.get("price_max", "").strip()
    sort = request.GET.get("sort", "new")
    cat_param = request.GET.get("category", "")

    category = get_object_or_404(Category, slug=slug) if slug else None

    ads = Ad.objects.select_related("category").prefetch_related("photos")
    if category:
        ads = ads.filter(Q(category=category) | Q(category__parent=category))
    elif cat_param:
        ads = ads.filter(Q(category__slug=cat_param) |
                         Q(category__parent__slug=cat_param))
    if q:
        ads = ads.filter(Q(title__icontains=q) | Q(description__icontains=q))
    if town:
        ads = ads.filter(town__icontains=town)
    if currency in ("MDL", "EUR", "USD"):
        ads = ads.filter(currency=currency)
    if price_min.isdigit():
        ads = ads.filter(price__gte=int(price_min))
    if price_max.isdigit():
        ads = ads.filter(price__lte=int(price_max))

    order = {"new": "-created", "cheap": "price", "expensive": "-price"}
    ads = ads.order_by(order.get(sort, "-created"))

    page = Paginator(ads, 12).get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    return render(request, "ad_list.html", {
        "page": page,
        "category": category,
        "categories": Category.objects.filter(parent=None),
        "subcategories": category.children.all() if category else [],
        "q": q, "town": town, "currency": currency,
        "price_min": price_min, "price_max": price_max,
        "sort": sort, "cat_param": cat_param,
        "querystring": params.urlencode(),
    })

def ad_detail(request, pk):
    ad = get_object_or_404(Ad, pk=pk)
    return render(request, "ad_detail.html", {"ad": ad})

def register(request):
    form = UserCreationForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "register.html", {"form": form})
# Create your views here.
from django.contrib.auth.decorators import login_required
from .forms import AdForm
from .models import Photo

@login_required
def add_ad(request):
    form = AdForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        ad = form.save(commit=False)
        ad.owner = request.user
        ad.save()
        for image in form.cleaned_data["photos"]:
            Photo.objects.create(ad=ad, image=image)
        return redirect("home")
    return render(request, "add_ad.html", {"form": form})

@login_required
def my_ads(request):
    ads = Ad.objects.filter(owner=request.user).order_by("-created")
    return render(request, "my_ads.html", {"ads": ads})

@login_required
def edit_ad(request, pk):
    ad = get_object_or_404(Ad, pk=pk, owner=request.user)
    form = AdForm(request.POST or None, request.FILES or None, instance=ad)
    if form.is_valid():
        photos = form.cleaned_data["photos"]
        if ad.photos.count() + len(photos) > 8:
            form.add_error("photos", "Maximum 8 photos.")
        else:
            form.save()
            for image in photos:
                Photo.objects.create(ad=ad, image=image)
            return redirect("my_ads")
    return render(request, "add_ad.html", {"form": form})

@login_required
def delete_ad(request, pk):
    ad = get_object_or_404(Ad, pk=pk, owner=request.user)
    if request.method == "POST":
        ad.delete()
        return redirect("my_ads")
    return render(request, "delete_ad.html", {"ad": ad})

from django.views.decorators.http import require_POST
from .models import Report

@require_POST
@login_required
def report_ad(request, pk):
    ad = get_object_or_404(Ad, pk=pk)
    Report.objects.get_or_create(ad=ad, user=request.user)
    return redirect(f"/ad/{ad.pk}/?reported=1")