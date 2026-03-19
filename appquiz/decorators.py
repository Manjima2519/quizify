# appquiz/decorators.py
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from bson import ObjectId
from .models import UserProfile



def get_user_from_cookie(request, cookie_name, role=None):
    user_id = request.COOKIES.get(cookie_name)
    if not user_id:
        return None

    try:
        user = UserProfile.objects.get(id=ObjectId(user_id))
        if role and user.role != role:
            return None
        return user
    except:
        return None


# ---------------------------
# PARTICIPANT DECORATOR
# ---------------------------
def user_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        user = get_user_from_cookie(request, "user_id", "participant")
        if not user:
            messages.error(request, "Please log in as participant to continue.")
            return redirect("login")

        # 🚫 Check if paused
        if hasattr(user, "is_active") and not user.is_active:
            messages.error(request, "Your account has been paused by admin.")
            return redirect("login")

        request.user_profile = user
        return view_func(request, *args, **kwargs)

    return wrapper


# ---------------------------
# ORGANIZER DECORATOR
# ---------------------------
def organizer_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        organizer = get_user_from_cookie(request, "organizer_id", "organizer")
        if not organizer:
            messages.error(request, "Please log in as organizer to continue.")
            return redirect("organizer_login")

        # 🚫 Must be approved
        if not getattr(organizer, "is_approved", False):
            messages.error(request, "Your organizer account is not approved.")
            return redirect("organizer_login")

        # 🚫 Check if paused
        if hasattr(organizer, "is_active") and not organizer.is_active:
            messages.error(request, "Your account has been paused by admin.")
            return redirect("organizer_login")

        request.user_profile = organizer
        return view_func(request, *args, **kwargs)

    return wrapper


# ==========================================================
# ✅ ADMIN DECORATOR (Optional, if you ever add one)
# ==========================================================
def admin_required(view_func):
    """Decorator for admin pages — cookie-based."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin = get_user_from_cookie(request, "admin_id", "admin")
        if not admin:
            messages.error(request, "Please log in as admin to continue.")
            return redirect("login")
        request.user_profile = admin
        return view_func(request, *args, **kwargs)
    return wrapper

