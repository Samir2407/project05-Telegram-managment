from urllib.parse import urlencode

from django.contrib import messages
from django.db.models import Case, Count, IntegerField, Q, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from .. import telegram
from ..forms import PostForm, ScheduleForm
from ..models import Post, Rubric

POST_STATUS_FILTERS = [
    (Post.Status.DRAFT, gettext_lazy("Drafts")),
    (Post.Status.SCHEDULED, gettext_lazy("Scheduled")),
    (Post.Status.FAILED, gettext_lazy("Failed")),
    (Post.Status.PUBLISHED, gettext_lazy("Published")),
]
EDITABLE_POST_STATUSES = {
    Post.Status.DRAFT,
    Post.Status.SCHEDULED,
    Post.Status.FAILED,
}
POST_STATUS_ORDER = Case(
    When(status=Post.Status.FAILED, then=0),
    When(status=Post.Status.PUBLISHING, then=1),
    When(status=Post.Status.SCHEDULED, then=2),
    When(status=Post.Status.DRAFT, then=3),
    When(status=Post.Status.PUBLISHED, then=4),
    default=5,
    output_field=IntegerField(),
)


def post_problem(post):
    """Why this post cannot be sent yet, or None when it is ready."""
    if not post.rubric:
        return _("Choose a rubric.")
    if not post.text.strip() and not post.photo:
        return _("Add text or a photo.")
    length = telegram.check_length(post.text, telegram.hashtags(post), bool(post.photo))
    if length:
        return _("The post is too long for Telegram: %(length)s.") % {"length": length}
    return None


def build_post_detail_url(post, tab):
    return reverse("post_detail", args=[post.pk]) + f"?tab={tab}"


def preview_context(post):
    preview_ready = bool(post.rubric) and bool(post.text.strip() or post.photo)
    return {
        "post": post,
        "preview_ready": preview_ready,
        "preview_html": telegram.render(post) if preview_ready else "",
    }


def render_post_page(request, post, form, schedule_form, tab):
    editable = post.status in EDITABLE_POST_STATUSES
    if not editable:
        tab = "preview"
    context = {
        "form": form,
        "schedule_form": schedule_form,
        "active_tab": tab,
        "editable": editable,
    }
    context.update(preview_context(post))
    return render(request, "core/post_detail.html", context)


def post_list(request):
    status = request.GET.get("status", "")
    if status not in dict(POST_STATUS_FILTERS):
        status = ""
    search = request.GET.get("search", "").strip()

    posts = Post.objects.annotate(
        city_count=Count("cities"), status_order=POST_STATUS_ORDER
    ).order_by("status_order", "-scheduled_at", "-pk")
    if status:
        posts = posts.filter(status=status)
    if search:
        rubric_values = [
            value
            for value, label in Rubric.choices
            if search.casefold() in str(label).casefold()
        ]
        query = (
            Q(text__icontains=search)
            | Q(extra_hashtags__icontains=search)
            | Q(rubric__icontains=search)
        )
        if rubric_values:
            query |= Q(rubric__in=rubric_values)
        posts = posts.filter(query)

    def list_url(status_value="", search_value=search):
        params = {}
        if status_value:
            params["status"] = status_value
        if search_value:
            params["search"] = search_value
        query = urlencode(params)
        return reverse("post_list") + (f"?{query}" if query else "")

    status_tabs = [
        {"label": gettext_lazy("All"), "url": list_url(), "active": not status}
    ]
    status_tabs += [
        {
            "label": label,
            "url": list_url(value),
            "active": status == value,
        }
        for value, label in POST_STATUS_FILTERS
    ]

    if search:
        empty_message = _("No results for “%(query)s”") % {"query": search}
    elif status:
        empty_message = _("No posts match this filter.")
    else:
        empty_message = _("No posts yet.")

    return render(
        request,
        "core/post_list.html",
        {
            "posts": posts,
            "status": status,
            "search": search,
            "search_placeholder": _("Search posts"),
            "status_filter_label": gettext_lazy("Filter posts by status"),
            "status_tabs": status_tabs,
            "empty_message": empty_message,
        },
    )


@require_POST
def post_create(request):
    rubric = request.POST.get("rubric", "")
    if rubric not in Rubric.values:
        rubric = ""
    post = Post.objects.create(rubric=rubric, text="")
    return redirect("post_detail", pk=post.pk)


def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    editable = post.status in EDITABLE_POST_STATUSES
    tab = request.GET.get("tab", "text")
    if tab not in ("text", "preview"):
        tab = "text"
    if not editable:
        tab = "preview"

    form = PostForm(instance=post)
    schedule_form = ScheduleForm(initial={"scheduled_at": post.scheduled_at})

    if request.method == "POST":
        action = request.POST.get("action", "")
        is_fetch = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        if action == "delete_draft":
            if post.status == Post.Status.DRAFT:
                post.delete()
                messages.success(request, _("Draft deleted."))
            else:
                messages.error(request, _("Only drafts can be deleted."))
            return redirect("post_list")

        if action == "comments_off":
            if post.status != Post.Status.PUBLISHED or not post.comments_enabled:
                messages.error(request, _("Comments cannot be changed for this post."))
                return redirect(build_post_detail_url(post, tab))
            try:
                telegram.remove_comments(post)
            except Exception as error:
                messages.error(
                    request, _("Comments were not turned off: %(error)s") % {"error": error}
                )
            else:
                messages.success(request, _("Comments turned off."))
            return redirect(build_post_detail_url(post, tab))

        if not editable:
            if action in ("edit", "preview"):
                return redirect(build_post_detail_url(post, "preview"))
            messages.error(request, _("This post is read-only."))
            return redirect(build_post_detail_url(post, "preview"))

        form = PostForm(request.POST, request.FILES, instance=post)
        if not form.is_valid():
            if is_fetch:
                return HttpResponse(status=400)
            post = Post.objects.get(pk=pk)
            return render_post_page(request, post, form, schedule_form, "text")

        post = form.save()

        if action == "":
            if is_fetch:
                return render(request, "core/_post_preview.html", preview_context(post))
            return redirect(build_post_detail_url(post, tab))

        if action == "edit":
            return redirect(build_post_detail_url(post, "text"))

        if action == "preview":
            return redirect(build_post_detail_url(post, "preview"))

        if action == "send_test":
            problem = post_problem(post)
            if problem:
                messages.error(request, problem)
                return redirect(build_post_detail_url(post, tab))
            try:
                telegram.send_preview_to_operator(post)
            except Exception as error:
                messages.error(
                    request, _("Could not send the test: %(error)s") % {"error": error}
                )
            else:
                messages.success(request, _("Test post sent to your Telegram."))
            return redirect(build_post_detail_url(post, tab))

        if action == "schedule":
            problem = post_problem(post)
            if problem:
                messages.error(request, problem)
                return redirect(build_post_detail_url(post, tab))
            schedule_form = ScheduleForm(request.POST)
            if not schedule_form.is_valid():
                errors = schedule_form.errors.get("scheduled_at", [])
                messages.error(
                    request,
                    errors[0]
                    if errors
                    else _("Choose a date and time to schedule the post."),
                )
                return redirect(build_post_detail_url(post, tab))
            scheduled_at = schedule_form.cleaned_data.get("scheduled_at")
            if scheduled_at is None:
                messages.error(request, _("Choose a date and time to schedule the post."))
                return redirect(build_post_detail_url(post, tab))
            post.status = Post.Status.SCHEDULED
            post.scheduled_at = scheduled_at
            post.error = ""
            post.save(update_fields=["status", "scheduled_at", "error"])
            messages.success(
                request,
                _("Post scheduled for %(when)s.")
                % {"when": date_format(timezone.localtime(scheduled_at), "j M Y, H:i")},
            )
            return redirect(build_post_detail_url(post, tab))

        if action == "send_now":
            problem = post_problem(post)
            if problem:
                messages.error(request, problem)
                return redirect(build_post_detail_url(post, tab))
            post.status = Post.Status.SCHEDULED
            post.scheduled_at = timezone.now()
            post.error = ""
            post.save(update_fields=["status", "scheduled_at", "error"])
            messages.success(request, _("Post queued for immediate sending."))
            return redirect(build_post_detail_url(post, tab))

        if action == "move_to_draft":
            if post.status != Post.Status.SCHEDULED:
                messages.error(request, _("Only scheduled posts can be moved to drafts."))
            else:
                post.status = Post.Status.DRAFT
                post.scheduled_at = None
                post.error = ""
                post.save(update_fields=["status", "scheduled_at", "error"])
                messages.success(request, _("Post moved to drafts."))
            return redirect(build_post_detail_url(post, tab))

        messages.error(request, _("Unknown action."))
        return redirect(build_post_detail_url(post, tab))

    return render_post_page(request, post, form, schedule_form, tab)
