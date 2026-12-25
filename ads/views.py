from django.conf import settings
from django.utils.translation import get_language
from django.http import Http404, HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from .models import Ad, Category, Photo, Report, Favorite, default_expiry, normalize
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model, login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import render, redirect

def home(request):
    return render(request, "home.html", {
        "ads": Ad.objects.filter(expires__gt=timezone.now()).order_by("-created")[:8],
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

    ads = (Ad.objects.filter(expires__gt=timezone.now())
           .select_related("category").prefetch_related("photos"))
    if category:
        ads = ads.filter(Q(category=category) | Q(category__parent=category))
    elif cat_param:
        ads = ads.filter(Q(category__slug=cat_param) |
                         Q(category__parent__slug=cat_param))
    for word in normalize(q).split():
        ads = ads.filter(search_text__contains=word)
    if town:
        ads = ads.filter(town_search__contains=normalize(town))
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
    if not ad.is_active and request.user != ad.owner:
        raise Http404
    is_favorite = (request.user.is_authenticated and
                   Favorite.objects.filter(user=request.user, ad=ad).exists())
    return render(request, "ad_detail.html", {"ad": ad, "is_favorite": is_favorite})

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
        remove_ids = [i for i in request.POST.getlist("remove_photos") if i.isdigit()]
        to_remove = ad.photos.filter(pk__in=remove_ids)
        photos = form.cleaned_data["photos"]
        remaining = ad.photos.count() - to_remove.count()
        if remaining + len(photos) > 8:
            form.add_error("photos", "Maximum 8 photos in total.")
        else:
            form.save()
            for photo in to_remove:
                photo.delete()
                
            for image in photos:
                Photo.objects.create(ad=ad, image=image)
            return redirect("my_ads")
    return render(request, "add_ad.html", {"form": form, "ad": ad})

@login_required
def delete_ad(request, pk):
    ad = get_object_or_404(Ad, pk=pk, owner=request.user)
    if request.method == "POST":
        for photo in ad.photos.all():
            photo.delete()
        ad.delete()
        return redirect("my_ads")
    return render(request, "delete_ad.html", {"ad": ad})

from django.views.decorators.http import require_POST

@login_required
def report_ad(request, pk):
    ad = get_object_or_404(Ad, pk=pk)
    if request.method == "POST":
        reason = request.POST.get("reason", "other")
        valid = [r[0] for r in Report._meta.get_field("reason").choices]
        if reason not in valid:
            reason = "other"
        Report.objects.create(
            ad=ad,
            user=request.user if request.user.is_authenticated else None,
            reason=reason,
            details=request.POST.get("details", "")[:300],
        )
        return render(request, "report_done.html")
    return render(request, "report_ad.html", {"ad": ad})

@login_required
@require_POST
def renew_ad(request, pk):
    ad = get_object_or_404(Ad, pk=pk, owner=request.user)
    ad.expires = default_expiry()
    ad.save(update_fields=["expires"])
    return redirect("my_ads")

def seller(request, username):
    owner = get_object_or_404(get_user_model(), username=username, is_active=True)
    ads = (Ad.objects.filter(owner=owner, expires__gt=timezone.now())
           .select_related("category").prefetch_related("photos")
           .order_by("-created"))
    page = Paginator(ads, 12).get_page(request.GET.get("page"))
    return render(request, "seller.html", {"seller": owner, "page": page})

@login_required
@require_POST
def toggle_favorite(request, pk):
    ad = get_object_or_404(Ad, pk=pk)
    fav, created = Favorite.objects.get_or_create(user=request.user, ad=ad)
    if not created:
        fav.delete()
    if request.POST.get("next") == "saved":
        return redirect("saved")
    return redirect("ad_detail", pk=pk)

@login_required
def saved_ads(request):
    ads = (Ad.objects.filter(favorites__user=request.user, expires__gt=timezone.now())
           .select_related("category").prefetch_related("photos")
           .order_by("-favorites__created"))
    return render(request, "saved.html", {"ads": ads})

def legal_page(request, page):
    lang = (get_language() or "ro")[:2]
    return render(request, [f"legal/{page}_{lang}.html", f"legal/{page}_en.html"])

def robots_txt(request):
    if settings.ALLOW_INDEXING:
        lines = [
            "User-agent: *",
            "Disallow: /admin/",
            "Disallow: /i18n/",
            "Disallow: /*/accounts/",
            "Disallow: /*/register/",
            "Disallow: /*/add/",
            "Disallow: /*/my/",
            "Disallow: /*/saved/",
            "Disallow: /*/account/",
            "Disallow: /*/ad/*/edit/",
            "Disallow: /*/ad/*/delete/",
            "Disallow: /*/ad/*/renew/",
            "Disallow: /*/ad/*/report/",
            "Disallow: /*/ad/*/favorite/",
            "Disallow: /*?",
            f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
        ]
    else:
        lines = ["User-agent: *", "Disallow: /"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")