# appquiz/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login,logout
from django.contrib import messages
from django.utils import timezone
from bson.objectid import ObjectId
from .models import UserProfile, Quiz, Question, Attempt, LeaderboardEntry
UserProfile.ensure_indexes()
from appquiz.decorators import user_required
import random
import string
from datetime import datetime, timedelta
from django.shortcuts import get_object_or_404
import secrets


# -------------------------
# Helper
# -------------------------
def get_quiz_or_none(quiz_id):
    try:
        return Quiz.objects.get(id=ObjectId(quiz_id))
    except Exception:
        return None


# -------------------------
# Authentication (Custom – MongoEngine 
# only)
# -------------------------
def user_register(request):
    if request.method == 'POST':
        username = request.POST.get('username').strip()
        password = request.POST.get('password').strip()

        if not username or not password:
            messages.error(request, "All fields are required.")
            return render(request, 'appquiz/register.html')

        if UserProfile.objects(username=username).first():
            messages.error(request, "Username already taken.")
            return render(request, 'appquiz/register.html')

        # Save participant in MongoDB
        UserProfile(username=username, password=password, role="participant").save()
        messages.success(request, "Registration successful! Please log in.")
        return redirect('login')

    return render(request, 'appquiz/register.html')


def user_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = UserProfile.objects(username=username, password=password, role="participant").first()
        if user:
            if not getattr(user, "is_active", True):
                messages.error(request, "Your account has been paused. Contact admin.")
                return redirect("login")
            response = redirect("user_dashboard")
            response.set_cookie("user_id", str(user.id), max_age=86400)
            messages.success(request, f"Welcome, {user.username}!")
            return response
        else:
            messages.error(request, "Invalid username or password.")
            return redirect("login")

    return render(request, "appquiz/login.html")




# -------------------------
# Public Home
# -------------------------
def home(request):
    quizzes = Quiz.objects(publish=True)
    return render(request, 'appquiz/home.html', {'quizzes': quizzes})


# ------------------------------
# Participant Quiz Flow
# ------------------------------
# ---------- QUIZ FLOW (start / question / finish) ----------
@user_required
def quiz_start(request, quiz_id):
    quiz = get_quiz_or_none(quiz_id)
    if not quiz:
        messages.error(request, "Quiz not found.")
        return redirect("quiz_list")

    # 🚫 CHECK — USER CAN ATTEMPT ONLY ONCE
    already_attempted = Attempt.objects(
        user=request.user_profile,
        quiz=quiz
    ).first()

    if already_attempted:
        messages.error(request, "You have already attempted this quiz. You cannot attempt it again.")
        return redirect("quiz_detail", quiz_id=str(quiz.id))

    # Fetch questions properly
    questions = list(Question.objects(quiz=quiz).order_by("id"))

    if not questions:
        messages.error(request, "This quiz has no questions.")
        return redirect("quiz_detail", quiz_id=str(quiz.id))

    time_limit = int(getattr(quiz, "time_limit", 300) or 300)

    q_ids = [str(q.id) for q in questions]

    sess_key = f"quiz_{str(quiz.id)}"
    request.session[sess_key] = {
        "q_ids": q_ids,
        "index": 0,
        "score": 0,
        "start_time": timezone.now().timestamp(),
        "time_limit": time_limit
    }
    request.session.modified = True

    return redirect("quiz_question", quiz_id=str(quiz.id), q_id=q_ids[0])


@user_required
def quiz_question(request, quiz_id, q_id):
    quiz = get_quiz_or_none(quiz_id)
    if not quiz:
        messages.error(request, "Quiz not found.")
        return redirect("quiz_list")

    sess_key = f"quiz_{str(quiz.id)}"
    state = request.session.get(sess_key)
    if not state:
        messages.error(request, "Quiz session not found. Please start again.")
        return redirect("quiz_start", quiz_id=str(quiz.id))

    # ---------------- TIMER ----------------
    start_ts = state.get("start_time", timezone.now().timestamp())
    time_limit = int(state.get("time_limit", 300))
    elapsed = timezone.now().timestamp() - start_ts
    remaining = int(time_limit - elapsed)

    if remaining <= 0:
        return redirect("submit_quiz", quiz_id=str(quiz.id))

    # ---------------- QUESTION ORDER ----------------
    q_ids = state.get("q_ids", [])
    index = int(state.get("index", 0))

    if index >= len(q_ids):
        return redirect("submit_quiz", quiz_id=str(quiz.id))

    expected_qid = q_ids[index]
    if q_id != expected_qid:
        return redirect("quiz_question", quiz_id=str(quiz.id), q_id=expected_qid)

    question = Question.objects(id=ObjectId(q_id)).first()
    if not question:
        messages.error(request, "Question not found.")
        return redirect("quiz_list")

    # ---------------- PROCESS ANSWER ----------------
    if request.method == "POST":
        selected = request.POST.get("answer")

        try:
            selected_int = int(selected)
        except:
            selected_int = None

        # Save answers into SESSION (NOT attempt)
        answers = state.get("answers", [])
        answers.append(selected_int)
        state["answers"] = answers

        # Score handling
        if selected_int == int(question.correct_option):
            state["score"] = int(state.get("score", 0)) + 1

        # Move to next question
        state["index"] = index + 1
        request.session[sess_key] = state
        request.session.modified = True

        if state["index"] < len(q_ids):
            next_qid = state["q_ids"][state["index"]]
            return redirect("quiz_question", quiz_id=str(quiz.id), q_id=next_qid)
        else:
            return redirect("submit_quiz", quiz_id=str(quiz.id))

    # ---------------- RENDER PAGE ----------------
    progress = {"current": index + 1, "total": len(q_ids)}

    return render(request, "appquiz/quiz_question.html", {
        "quiz": quiz,
        "question": question,
        "remaining_time": remaining,
        "index": index + 1,
        "total": len(q_ids),
    })



@user_required
def quiz_finish(request, quiz_id):
    quiz = get_quiz_or_none(quiz_id)
    if not quiz:
        messages.error(request, "Quiz not found.")
        return redirect("quiz_list")

    # Get existing attempt (created in quiz_question)
    attempt = Attempt.objects(user=request.user_profile, quiz=quiz).first()

    # If no attempt exists -> impossible normally
    if not attempt:
        messages.error(request, "No attempt found.")
        return redirect("quiz_list")

    # score already computed in quiz_question
    final_score = attempt.correct_answers  

    # Update leaderboard
    LeaderboardEntry.objects(quiz=quiz, user=request.user_profile).update_one(
        upsert=True,
        set__score=final_score,
        set__created_at=timezone.now()
    )

    # Clear session
    sess_key = f"quiz_{str(quiz.id)}"
    if sess_key in request.session:
        del request.session[sess_key]

    return redirect("view_result", attempt_id=str(attempt.id))


@user_required
def submit_quiz(request, quiz_id):
    quiz = Quiz.objects.get(id=ObjectId(quiz_id))
    user = request.user_profile

    session_key = f"quiz_{str(quiz.id)}"
    quiz_session = request.session.get(session_key)

    if not quiz_session:
        messages.error(request, "Quiz session expired.")
        return redirect("quiz_list")

    q_ids = quiz_session["q_ids"]
    answers = quiz_session.get("answers", [])

    questions = [Question.objects.get(id=ObjectId(qid)) for qid in q_ids]

    correct_count = 0
    for q, ans in zip(questions, answers):
        if ans == q.correct_option:
            correct_count += 1
    score = int((correct_count / len(questions)) * 100) 

    attempt = Attempt(
        user=user,
        quiz=quiz,
        answers=answers,
        correct_answers=correct_count,
        score=score
    )
    attempt.save()
    LeaderboardEntry.objects(
        quiz=quiz,
        user=user
    ).update_one(
        upsert=True,
        set__score=score,
        set__created_at=timezone.now()
    )


    del request.session[session_key]

    return redirect("view_result", attempt_id=str(attempt.id))



@user_required
def quiz_list(request):
    quizzes = Quiz.objects(is_approved=True)
    return render(request, 'appquiz/quiz_list.html', {'quizzes': quizzes})




@user_required
def quiz_detail(request, quiz_id):
    quiz = Quiz.objects(id=quiz_id).first()
    if not quiz:
        messages.error(request, "Quiz not found.")
        return redirect('quiz_list')

    # ✅ Check if user already attempted this quiz
    has_attempted = Attempt.objects(
        user=request.user_profile,
        quiz=quiz
    ).first() is not None

    return render(request, 'appquiz/quiz_detail.html', {
        "quiz": quiz,
        "has_attempted": has_attempted
    })




@user_required
def leaderboard(request, quiz_id):
    quiz = get_quiz_or_none(quiz_id)
    if not quiz:
        messages.error(request, "Quiz not found or may have been deleted.")
        return redirect("quiz_list")

    entries = LeaderboardEntry.objects(quiz=quiz).order_by("-score", "created_at")

    ranked = []
    for i, e in enumerate(entries, start=1):
        username = e.user.username if e.user else "Unknown"
        ranked.append({
            "rank": i,
            "username": username,
            "score": e.score,
            "date": e.created_at.strftime("%Y-%m-%d %H:%M") if e.created_at else "-"
        })

    if not ranked:
        messages.info(request, "No leaderboard entries yet for this quiz.")

    return render(request, "appquiz/leaderboard.html", {
        "quiz": quiz,
        "leaderboard": ranked
    })

@user_required
def user_dashboard(request):
    user = request.user_profile

    quizzes = Quiz.objects(is_approved=True)
    attempts = Attempt.objects(user=user)

    return render(request, "appquiz/user_dashboard.html", {
        "user": user,
        "quizzes": quizzes,
        "attempts": attempts
    })


@user_required
def delete_attempt(request, attempt_id):
    """Delete a specific quiz attempt"""
    user = request.user_profile
    try:
        attempt = Attempt.objects.get(id=ObjectId(attempt_id), user_id=str(user.id))
        attempt.delete()
        messages.success(request, "Your attempt was deleted successfully.")
    except Attempt.DoesNotExist:
        messages.error(request, "Attempt not found or not yours.")
    return redirect('user_dashboard')


@user_required
def update_profile(request):
    """Allow user to update their profile information"""
    user = request.user_profile

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')

        if not username:
            messages.error(request, "Username is required.")
            return redirect('update_profile')

        # Check if username is used by another user
        existing_username = UserProfile.objects(username=username, role='participant').first()
        if existing_username and str(existing_username.id) != str(user.id):
            messages.error(request, "This username is already taken.")
            return redirect('update_profile')

        # ✅ Check if email is used by another user
        existing_email = UserProfile.objects(email=email).first()
        if existing_email and str(existing_email.id) != str(user.id):
            messages.error(request, "This email is already registered.")
            return redirect('update_profile')

        # Update profile
        user.username = username
        user.email = email
        user.save()

        messages.success(request, "Profile updated successfully!")
        return redirect('user_dashboard')

    return render(request, 'appquiz/update_profile.html', {'user': user})

@user_required
def change_password(request):
    """Change the user password"""
    user = request.user_profile

    if request.method == 'POST':
        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if not current_password or not new_password or not confirm_password:
            messages.error(request, "All fields are required.")
            return redirect('change_password')

        if current_password != user.password:
            messages.error(request, "Current password is incorrect.")
            return redirect('change_password')

        if new_password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect('change_password')

        user.password = new_password
        user.save()
        messages.success(request, "Password changed successfully.")
        return redirect('user_dashboard')

    return render(request, 'appquiz/change_password.html', {'user': user})

@user_required
def my_rank(request, quiz_id):
    """Display the user’s rank in a specific quiz"""
    user = request.user_profile

    try:
        quiz = Quiz.objects.get(id=ObjectId(quiz_id))
    except Quiz.DoesNotExist:
        messages.error(request, "Quiz not found.")
        return redirect('user_dashboard')

    attempts = Attempt.objects(quiz_id=str(quiz.id)).order_by('-score')
    rank = None
    for i, attempt in enumerate(attempts, start=1):
        if attempt.user_id == str(user.id):
            rank = i
            break

    return render(request, 'appquiz/my_rank.html', {
        'quiz': quiz,
        'rank': rank,
        'attempts': attempts,
        'user': user
    })

@user_required
def view_user_profile(request, username):
    """Public user profile view (leaderboard / friend view)"""
    try:
        profile = UserProfile.objects(username=username, role='participant').first()
    except UserProfile.DoesNotExist:
        messages.error(request, "User not found.")
        return redirect('user_dashboard')

    attempts = Attempt.objects(user_id=str(profile.id)).order_by('-created_at')

    return render(request, 'appquiz/view_user_profile.html', {
        'profile': profile,
        'attempts': attempts
    })
# ------------------------------
# Results & Profile
# ------------------------------
@user_required
def view_result(request, attempt_id):
    attempt = Attempt.objects(id=ObjectId(attempt_id)).first()

    if not attempt:
        messages.error(request, "Attempt not found.")
        return redirect("user_dashboard")

    quiz = attempt.quiz
    questions = list(Question.objects(quiz=quiz))

    # Pair question + selected answer + correct answer
    results = []
    for i, q in enumerate(questions):
        selected = attempt.answers[i] if i < len(attempt.answers) else None
        correct = q.correct_option

        results.append({
            "question": q.question_text,
            "options": q.options,
            "selected": selected,
            "correct": correct
        })

    return render(request, "appquiz/view_result.html", {
        "attempt": attempt,
        "results": results,
        "score": attempt.score
    })



@user_required
def global_leaderboard(request):
    leaderboard = LeaderboardEntry.objects.order_by('-score')[:20]
    return render(request, 'appquiz/global_leaderboard.html', {
        'leaderboard': leaderboard
    })
def user_logout(request):
    response = redirect("login")
    response.delete_cookie("user_id")
    messages.info(request, "You have logged out successfully.")
    return response
# ------- Password reset helpers -------
def _generate_token():
    return secrets.token_urlsafe(18)

  # no — forgot page must be public; remove decorator
def user_forgot_password(request):
    # public page: remove @user_required decorator if present
    if request.method == "POST":
        username_or_email = request.POST.get("username_or_email", "").strip()
        if not username_or_email:
            messages.error(request, "Please enter username or email.")
            return render(request, "appquiz/user_forgot_password.html")

        # try by username first, then email
        user = UserProfile.objects(username=username_or_email).first() \
               or UserProfile.objects(email=username_or_email).first()

        if not user:
            messages.error(request, "User not found.")
            return render(request, "appquiz/user_forgot_password.html")

        token = _generate_token()
        user.reset_token = token
        user.reset_expires = timezone.now() + timedelta(hours=1)
        user.save()

        # In a real app you would email the token link. Here we show the link in UI.
        reset_link = request.build_absolute_uri(
            f"/user/reset-password/{token}/"
        )
        messages.success(request, f"Reset link (valid 1 hour): {reset_link}")
        return render(request, "appquiz/user_forgot_password.html", {"show_link": True, "link": reset_link})

    return render(request, "appquiz/user_forgot_password.html")


def user_reset_password(request, token):
    user = UserProfile.objects(reset_token=token).first()

    if not user:
        messages.error(request, "Invalid reset link.")
        return redirect("login")

    # --- FIX: normalize datetime ---
    expires = user.reset_expires
    if expires is None:
        messages.error(request, "Reset link expired.")
        return redirect("login")

    # If expires is naive → make it aware
    if timezone.is_naive(expires):
        expires = timezone.make_aware(expires)

    if timezone.now() > expires:
        messages.error(request, "Reset link has expired.")
        return redirect("login")

    # POST: save new password
    if request.method == "POST":
        password1 = request.POST.get("password1")
        password2 = request.POST.get("password2")

        if password1 != password2:
            messages.error(request, "Passwords do not match.")
        else:
            user.password = password1
            user.reset_token = None
            user.reset_expires = None
            user.save()
            messages.success(request, "Password reset successful. Please log in.")
            return redirect("login")

    return render(request, "appquiz/user_reset_password.html", {"token": token})
#ADMIN

def admin_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user and user.is_superuser:
            login(request, user)
            return redirect("admin_dashboard")
        else:
            return render(request, "appquiz/admin_login.html", {"error": "Invalid admin credentials"})

    return render(request, "appquiz/admin_login.html")

# 1️⃣ Admin Dashboard
def admin_dashboard(request):
    if not request.user.is_superuser:
        return redirect("admin_login")

    from .models import UserProfile, Quiz

    users = UserProfile.objects(role="participant").count()
    organizers = UserProfile.objects(role="organizer").count()
    quizzes = Quiz.objects.count()
    submissions = Attempt.objects.count()

    return render(request, "appquiz/admin_dashboard.html", {
        "users": users,
        "organizers": organizers,
        "quizzes": quizzes,
        "submissions": submissions,    
    })

# 2️⃣ Approve Quiz
def approve_quiz(request, quiz_id):
    quiz = Quiz.objects(id=ObjectId(quiz_id)).first()
    if not quiz:
        messages.error(request, "Quiz not found.")
        return redirect("admin_view_all_quizzes")

    quiz.is_approved = True
    quiz.publish = True  # OPTIONAL: auto publish
    quiz.is_active = True
    quiz.save()
    messages.success(request, f"Quiz '{quiz.title}' has been approved.")
    return redirect("admin_view_all_quizzes")

# 3️⃣ Unapprove Quiz
def unapprove_quiz(request, quiz_id):
    quiz = Quiz.objects(id=ObjectId(quiz_id)).first()
    if not quiz:
        messages.error(request, "Quiz not found.")
        return redirect("admin_view_all_quizzes")

    quiz.is_approved = False
    quiz.save()
    messages.info(request, f"Quiz '{quiz.title}' has been unapproved.")
    return redirect("admin_view_all_quizzes")

# 4️⃣ Manage Users (ONLY Participants)
def manage_users(request):
    from .models import UserProfile
    users = UserProfile.objects(role="participant")
    return render(request, "appquiz/manage_users.html", {"users": users})

# PAUSE USER
def pause_user(request, user_id):
    user = UserProfile.objects(id=user_id).first()
    if user:
        user.is_active = False
        user.save()
        messages.info(request, f"{user.username} is now PAUSED.")
    return redirect("manage_users")


# RESUME USER
def resume_user(request, user_id):
    user = UserProfile.objects(id=user_id).first()
    if user:
        user.is_active = True
        user.save()
        messages.success(request, f"{user.username} is now ACTIVE.")
    return redirect("manage_users")



# 5️⃣ Delete User
def delete_user(request, user_id):
    from .models import UserProfile
    user = UserProfile.objects(id=user_id).first()

    if user:
        user.delete()

    return redirect("manage_users")

# 6️⃣ Manage Organizers (ONLY Organizers)
def manage_organizers(request):
    from .models import UserProfile
    organizers = UserProfile.objects(role="organizer")
    return render(request, "appquiz/manage_organizers.html", {"organizers": organizers})

def approve_organizer(request, user_id):
    user = UserProfile.objects(id=user_id).first()
    if user:
        user.is_approved = True
        user.save()
        messages.success(request, f"{user.username} has been approved.")
    return redirect("manage_organizers")

def reject_organizer(request, user_id):
    user = UserProfile.objects(id=user_id).first()
    if user:
        user.is_approved = False
        user.save()
        messages.warning(request, f"{user.username} has been rejected.")
    return redirect("manage_organizers")


# 7️⃣ View All Quizzes (Admin)
def admin_view_all_quizzes(request):
    quizzes = Quiz.objects().order_by('-created_at')
    return render(request, "appquiz/admin_all_quizzes.html", {"quizzes": quizzes})

# 8️⃣ Delete Quiz
def admin_delete_quiz(request, quiz_id):
    from .models import Quiz
    quiz = Quiz.objects(id=quiz_id).first()

    if quiz:
        quiz.delete()

    return redirect("admin_view_all_quizzes")

# 9️⃣ View All Submissions
def admin_view_submissions(request):
    submissions = Attempt.objects.all().order_by('-submitted_at')
    return render(request, 'appquiz/admin_submissions.html', {'submissions': submissions})


# 🔟 User Search (Optional)
def admin_user_search(request):
    query = request.GET.get("q", "").strip()
    results = []
    if query:
        results = UserProfile.objects(username__icontains=query)
    return render(request, "appquiz/admin_user_search.html", {"results": results, "query": query})