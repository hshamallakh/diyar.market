from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, render

from apps.properties.models import REGIONS

from .models import Developer, Project


def index(request):
    region, q = request.GET.get("region", ""), request.GET.get("q", "").strip()
    projects = Project.objects.all()
    if region:
        projects = projects.filter(region=region)
    if q:
        projects = projects.filter(Q(name__icontains=q) | Q(area__icontains=q) | Q(developer__name__icontains=q))
    devs = (Developer.objects.filter(active=True, projects__in=projects).distinct()
            .prefetch_related(Prefetch("projects", queryset=projects)))
    counts = dict(Project.objects.values_list("region").annotate(n=Count("id")))
    regions = [(k, label, counts.get(k, 0)) for k, label in REGIONS if k and counts.get(k)]
    return render(request, "guide/index.html", {"devs": devs, "regions": regions, "region": region, "q": q,
                                                "region_label": dict(REGIONS).get(region, "")})


def developer(request, slug):
    d = get_object_or_404(Developer, slug=slug, active=True)
    return render(request, "guide/developer.html", {"d": d, "projects": d.projects.all()})
