from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.siteadmin.models import SiteSettings

from .forms import FeedbackForm, ReplyForm
from .models import STATUSES, Feedback


def _notify_admins(fb, request):
    conf = SiteSettings.get()
    to = [conf.support_email] if conf.support_email else list(User.objects.filter(is_staff=True, is_active=True).values_list("email", flat=True))
    if not to:
        return
    try:
        send_mail(f"[{fb.get_kind_display()}] {fb.title}",
                  f"{fb.user.email} wrote:\n\n{fb.message}\n\nPage: {fb.page}\nDevice: {fb.device}\n\n"
                  f"{settings.SITE_URL}/console/feedback/", None, to, fail_silently=True)
    except Exception:  # noqa: BLE001
        pass


@login_required
def index(request):
    form = FeedbackForm(request.POST or None, initial={"kind": request.GET.get("kind", "idea")})
    if request.method == "POST" and form.is_valid():
        from apps.core.security import throttled
        if throttled(request, "feedback", 10, 3600):
            messages.error(request, _("Too many messages in a short time. Please try again later."))
            return redirect("feedback:index")
        fb = form.save(commit=False)
        fb.user = request.user
        fb.page = (request.POST.get("page") or "")[:300]
        fb.device = "phone" if getattr(request, "mobile", False) else "desktop"
        fb.save()
        if fb.kind == "idea":
            fb.voters.add(request.user)
        _notify_admins(fb, request)
        messages.success(request, _("Thank you! We read every message."))
        return redirect("feedback:index")
    tab = request.GET.get("tab", "ideas")
    ideas = (Feedback.objects.filter(kind="idea").exclude(status="declined")
             .annotate(n=Count("voters")).order_by("-n", "-created"))
    mine = Feedback.objects.filter(user=request.user)
    voted = set(request.user.feedback_votes.values_list("pk", flat=True))
    return render(request, "feedback/index.html", {"form": form, "ideas": ideas, "mine": mine, "voted": voted, "tab": tab,
                                                   "page": request.GET.get("page", "")})


@login_required
@require_POST
def vote(request, pk):
    fb = get_object_or_404(Feedback, pk=pk, kind="idea")
    if fb.voters.filter(pk=request.user.pk).exists():
        fb.voters.remove(request.user)
    else:
        fb.voters.add(request.user)
    return redirect(request.POST.get("next") or "feedback:index")


# ---- Site admin side ----
@staff_member_required(login_url="account_login")
def console(request):
    from apps.siteadmin.views import _render
    st, kind = request.GET.get("status", "open"), request.GET.get("kind", "")
    qs = Feedback.objects.select_related("user").annotate(n=Count("voters"))
    if st == "open":
        qs = qs.filter(status__in=["new", "planned", "progress"])
    elif st:
        qs = qs.filter(status=st)
    if kind:
        qs = qs.filter(kind=kind)
    rows = list(qs.order_by("-created")[:200])
    for r in rows:
        r.form = ReplyForm(instance=r, prefix=f"f{r.pk}")
    return _render(request, "feedback", rows=rows, st=st, kind=kind, statuses=STATUSES,
                   new_count=Feedback.objects.filter(status="new").count())


@staff_member_required(login_url="account_login")
@require_POST
def console_reply(request, pk):
    fb = get_object_or_404(Feedback, pk=pk)
    old_reply = fb.reply
    form = ReplyForm(request.POST, instance=fb, prefix=f"f{fb.pk}")
    if form.is_valid():
        fb = form.save(commit=False)
        if fb.reply and fb.reply != old_reply:
            fb.replied_at = timezone.now()
            try:
                from apps.siteadmin import notify
                notify.to_user(fb.user, lambda: (_("Reply to your message: %(t)s") % {"t": fb.title},
                                                 f"{fb.reply}\n\n— {SiteSettings.get().site_name}"), path="/feedback/?tab=mine")
            except Exception:  # noqa: BLE001
                pass
        fb.save()
        messages.success(request, _("Saved."))
    return redirect(request.POST.get("next") or "siteadmin:feedback")
