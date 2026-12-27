from django.contrib import messages
from django.utils.translation import gettext, get_language
from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme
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

PER_PAGE = 20

def home(request):
    ads = (Ad.objects.filter(expires__gt=timezone.now())
           .select_related("category").prefetch_related("photos")
           .order_by("-created")[:10])
    return render(request, "home.html", {"ads": ads})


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
    picked = None
    if category:
        ads = ads.filter(category_id__in=category.family_ids())
    elif cat_param:
        picked = Category.objects.filter(slug=cat_param).first()
        if picked:
            ads = ads.filter(category_id__in=picked.family_ids())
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

    # "Show more": each click shows the next PER_PAGE ads under the ones already shown
    try:
        pages = max(1, min(int(request.GET.get("page", 1)), 10))
    except ValueError:
        pages = 1
    total = ads.count()
    shown = list(ads[: pages * PER_PAGE])
    params = request.GET.copy()
    params["page"] = pages + 1

    def without(name):
        p = request.GET.copy()
        p.pop(name, None)
        p.pop("page", None)
        qs = p.urlencode()
        return "?" + qs if qs else "?"

    chips = []
    if q:
        chips.append((f"“{q}”", without("q")))
    if picked:
        chips.append((picked.path, without("category")))
    if town:
        chips.append((town, without("town")))
    if price_min.isdigit():
        chips.append((f"{gettext('from')} {price_min}", without("price_min")))
    if price_max.isdigit():
        chips.append((f"{gettext('to')} {price_max}", without("price_max")))
    if currency in ("MDL", "EUR", "USD"):
        chips.append((currency, without("currency")))

    subcategories = []
    if category:
        subcategories = list(category.children.all())
        if not subcategories and category.parent:
            subcategories = list(category.parent.children.all())

    return render(request, "ad_list.html", {
        "ads": shown, "total": total,
        "has_more": total > len(shown) and pages < 10,
        "next_url": "?" + params.urlencode(),
        "category": category, "subcategories": subcategories,
        "q": q, "town": town, "currency": currency,
        "price_min": price_min, "price_max": price_max,
        "sort": sort, "cat_param": cat_param, "chips": chips,
    })

    # "Show more": each click shows the next PER_PAGE ads under the ones already shown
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
    initial = {}
    last = Ad.objects.filter(owner=request.user).order_by("-created").first()
    if last:
        initial = {"town": last.town, "phone": last.phone, "currency": last.currency}
    form = AdForm(request.POST or None, request.FILES or None, initial=initial)
    if form.is_valid():
        ad = form.save(commit=False)
        ad.owner = request.user
        ad.save()
        for image in form.cleaned_data["photos"]:
            Photo.objects.create(ad=ad, image=image)
        messages.success(request, gettext("Your ad is live for 30 days."))
        return redirect("ad_detail", pk=ad.pk)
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
            form.add_error("photos", gettext("Maximum 8 photos in total."))
        else:
            form.save()
            for photo in to_remove:
                photo.delete()
            for image in photos:
                Photo.objects.create(ad=ad, image=image)
            messages.success(request, gettext("Changes saved."))
            return redirect("ad_detail", pk=ad.pk)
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
    nxt = request.POST.get("next", "")
    if nxt == "saved":
        return redirect("saved")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect("ad_detail", pk=pk)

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