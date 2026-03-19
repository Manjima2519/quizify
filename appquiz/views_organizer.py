from django.shortcuts import render, redirect
from mongoengine.errors import NotUniqueError
from django.contrib import messages
from bson import ObjectId
from django.http import HttpResponse
from django.utils import timezone
from appquiz.decorators import organizer_required
from appquiz.models import Quiz, Question, UserProfile
import random
import string



def organizer_register(request):
    """Register a new organizer"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if not username or not password or not confirm_password:
            messages.error(request, "All fields are required.")
            return redirect('organizer_register')

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect('organizer_register')

        # Check if username already exists
        existing_user = UserProfile.objects(username=username).first()
        if existing_user:
            messages.error(request, "Username already exists. Try another.")
            return redirect('organizer_register')

        # Create new organizer
        user = UserProfile(
            username=username,
            password=password,
            role='organizer',
            created_at=timezone.now()
        )
        user.save()

        messages.success(request, "Organizer registered successfully! Please log in.")
        return redirect('organizer_login')

    return render(request, 'appquiz/organizer_register.html')


# ---------------- ORGANIZER LOGIN ----------------
def organizer_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = UserProfile.objects(username=username, password=password, role='organizer').first()

        if user:
            if not user.is_approved:
                messages.error(request, "Admin must approve your account before you can log in.")
                return redirect("organizer_login")

            if not user.is_active:
                messages.error(request, "Your account has been paused by admin.")
                return redirect("organizer_login")

            response = redirect('organizer_dashboard')
            response.set_cookie('organizer_id', str(user.id))
            return response

        messages.error(request, "Invalid username or password.")
        return redirect('organizer_login')

    return render(request, 'appquiz/organizer_login.html')


@organizer_required
def organizer_dashboard(request):
    """Dashboard for organizers showing all their quizzes"""
    organizer = request.user_profile
    quizzes = Quiz.objects(organizer=organizer).order_by('-created_at')
    return render(request, 'appquiz/organizer_dashboard.html', {'quizzes': quizzes})
    


@organizer_required
def add_quiz(request):
    """Create a new quiz"""
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        category = request.POST.get('category')
        duration = request.POST.get("duration")

        if not title:
            messages.error(request, "Quiz title is required.")
            return redirect('add_quiz')

        if not duration:
            messages.error(request, "Quiz duration is required.")
            return redirect('add_quiz')

        organizer = request.user_profile

        # ✔ Create quiz AFTER collecting all fields
        quiz = Quiz(
            title=title,
            description=description,
            category=category,
            time_limit=int(duration),
            created_at=timezone.now(),
            organizer=organizer,
            is_active=True
        )
        quiz.save()

        messages.success(request, f"Quiz '{title}' created successfully!")
        return redirect('add_question', quiz_id=str(quiz.id))

    return render(request, 'appquiz/add_quiz.html')


@organizer_required
def add_question(request, quiz_id):
    """Add a new question to the quiz"""
    quiz = Quiz.objects.get(id=quiz_id)

    if request.method == 'POST':
        question_text = request.POST.get('question_text')
        option1 = request.POST.get('option1')
        option2 = request.POST.get('option2')
        option3 = request.POST.get('option3')
        option4 = request.POST.get('option4')
        correct_option = request.POST.get('correct_option')

        # ✅ Validate all required fields
        if not question_text or not all([option1, option2, option3, option4, correct_option]):
            messages.error(request, "All fields are required.")
            return redirect('add_question', quiz_id=quiz.id)

        try:
            correct_option = int(correct_option)
        except ValueError:
            messages.error(request, "Correct option must be a number between 1 and 4.")
            return redirect('add_question', quiz_id=quiz.id)

        if correct_option not in [1, 2, 3, 4]:
            messages.error(request, "Correct option must be between 1 and 4.")
            return redirect('add_question', quiz_id=quiz.id)

        # ✅ Save properly formatted question
        Question(
            quiz=quiz,
            question_text=question_text,
            options=[option1, option2, option3, option4],
            correct_option=correct_option
        ).save()

        messages.success(request, "Question added successfully!")
        return redirect('add_question', quiz_id=quiz.id)

    questions = Question.objects(quiz=quiz)
    return render(request, 'appquiz/add_question.html', {'quiz': quiz, 'questions': questions})


@organizer_required
def edit_quiz(request, quiz_id):
    """Edit quiz details"""
    try:
        quiz = Quiz.objects.get(id=ObjectId(quiz_id))
    except Quiz.DoesNotExist:
        messages.error(request, "Quiz not found.")
        return redirect('organizer_dashboard')

    if request.method == 'POST':
        quiz.title = request.POST.get('title')
        quiz.description = request.POST.get('description')
        quiz.category = request.POST.get('category')
        quiz.save()
        messages.success(request, "Quiz updated successfully!")
        return redirect('organizer_dashboard')

    return render(request, 'appquiz/edit_quiz.html', {'quiz': quiz})


@organizer_required
def edit_question(request, quiz_id, question_id):
    """Edit a specific question"""
    try:
        quiz = Quiz.objects.get(id=ObjectId(quiz_id))
        question = Question.objects.get(id=ObjectId(question_id), quiz=quiz)
    except (Quiz.DoesNotExist, Question.DoesNotExist):
        messages.error(request, "Question not found.")
        return redirect('add_question', quiz_id=quiz_id)

    if request.method == 'POST':
        question.question_text = request.POST.get('question_text')
        question.options = [
            request.POST.get('option1'),
            request.POST.get('option2'),
            request.POST.get('option3'),
            request.POST.get('option4'),
        ]
        question.correct_option = request.POST.get('correct_option')
        question.save()
        messages.success(request, "Question updated successfully!")
        return redirect('add_question', quiz_id=quiz_id)

    return render(request, 'appquiz/edit_question.html', {'quiz': quiz, 'question': question})


@organizer_required
def delete_question(request, quiz_id, question_id):
    """Delete a specific question"""
    try:
        quiz = Quiz.objects.get(id=ObjectId(quiz_id))
        question = Question.objects.get(id=ObjectId(question_id), quiz=quiz)
        question.delete()
        messages.success(request, "Question deleted successfully!")
    except (Quiz.DoesNotExist, Question.DoesNotExist):
        messages.error(request, "Question not found.")
    return redirect('add_question', quiz_id=quiz_id)


@organizer_required
def delete_quiz(request, quiz_id):
    """Delete a quiz and all its questions"""
    try:
        quiz = Quiz.objects.get(id=ObjectId(quiz_id))
        Question.objects(quiz=quiz).delete()  # delete all related questions
        quiz.delete()
        messages.success(request, f"Quiz '{quiz.title}' and its questions deleted successfully!")
    except Quiz.DoesNotExist:
        messages.error(request, "Quiz not found.")
    return redirect('organizer_dashboard')


def organizer_logout(request):
    """Logout the organizer (clear manual cookie)"""
    response = redirect('home')
    response.delete_cookie('organizer_id')
    messages.info(request, "You have been logged out successfully.")
    return response

def generate_password():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=8))

def organizer_forgot_password(request):
    if request.method == "POST":
        username = request.POST.get("username")
        
        try:
            organizer = UserProfile.objects.get(username=username)
            new_pass = generate_password()
            organizer.password = new_pass
            organizer.save()

            messages.success(request, f"New Password: {new_pass}")
            return redirect('organizer_login')

        except UserProfile.DoesNotExist:
            messages.error(request, "Organizer not found!")

    return render(request, 'appquiz/organizer_forgot_password.html')

def organizer_reset_password(request, user_id):
    user = UserProfile.objects(id=user_id).first()
    
    if not user:
        messages.error(request, "User not found.")
        return redirect('organizer_forgot_password')

    if request.method == "POST":
        new = request.POST.get("password")
        user.password = new
        user.save()
        messages.success(request, "Password updated successfully!")
        return redirect('organizer_login')

    return render(request, "appquiz/organizer_reset_password.html", {"user": user})

@organizer_required
def organizer_update_profile(request):
    organizer = request.user_profile

    if request.method == "POST":
        new_username = request.POST.get("username")
        new_email = request.POST.get("email")

        organizer.username = new_username
        organizer.email = new_email

        try:
            organizer.save()
            messages.success(request, "Profile updated successfully!")

        except NotUniqueError:
            messages.error(request, "This email is already registered. Please use another email.")

        return redirect("organizer_update_profile")

    return render(request, "appquiz/organizer_update_profile.html", {
        "organizer": organizer
    })

@organizer_required
def organizer_change_password(request):
    organizer = request.user_profile

    if request.method == "POST":
        old_pass = request.POST.get("old_password")
        new_pass = request.POST.get("new_password")
        confirm_pass = request.POST.get("confirm_password")

        # Validate old password
        if organizer.password != old_pass:
            messages.error(request, "Old password is incorrect.")
            return redirect("organizer_change_password")

        # Validate new passwords match
        if new_pass != confirm_pass:
            messages.error(request, "New passwords do not match.")
            return redirect("organizer_change_password")

        organizer.password = new_pass
        organizer.save()

        messages.success(request, "Password changed successfully!")
        return redirect("organizer_change_password")

    return render(request, "appquiz/organizer_change_password.html")
