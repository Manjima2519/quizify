# appquiz/models.py
from mongoengine import (
    Document, StringField, ReferenceField, ListField, IntField, DateTimeField,BooleanField, CASCADE,NULLIFY
)
from django.utils import timezone


# ------------------------------------------------------------
# USER PROFILE MODEL (for participants, organizers, admins)
# ------------------------------------------------------------
class UserProfile(Document):
    meta = {'strict': False}
    username = StringField(required=True, unique=True)
    password = StringField(required=True)
    email = StringField(unique=True, sparse=True)
    created_at = DateTimeField(default=timezone.now) 
    role = StringField(choices=["participant", "organizer", "admin"], default="participant")

        # NEW FIELD: Admin can pause user (participant or organizer)
    is_active = BooleanField(default=True)

    # NEW FIELD: Admin must approve organizer before login
    is_approved = BooleanField(default=False)

    # --- NEW: for password reset ---
    reset_token = StringField(required=False, null=True)
    reset_expires = DateTimeField(required=False, null=True)

    def __str__(self):
        return f"{self.username} ({self.role})"


class Quiz(Document):
    title = StringField(required=True)
    description = StringField()
    organizer = ReferenceField('UserProfile', required=True,reverse_delete_rule=NULLIFY)
    category = StringField()
    created_by = StringField()
    created_at = DateTimeField(default=timezone.now)
    updated_at = DateTimeField(default=timezone.now)
    is_active = BooleanField(default=True)
    publish = BooleanField(default=False)
    is_approved = BooleanField(default=False)

    # --- NEW: per-quiz time limit in seconds (organizer sets). default 300 sec ---
    time_limit = IntField(default=300)

    def __str__(self):
        return self.title


# ------------------------------------------------------------
# QUESTION MODEL (belongs to a specific quiz)
# ------------------------------------------------------------
class Question(Document):
    quiz = ReferenceField(Quiz, reverse_delete_rule=CASCADE)
    question_text = StringField(required=True)
    options = ListField(StringField(), required=True)  # e.g. ["A", "B", "C", "D"]
    correct_option = IntField(required=True)  # index: 1-4

    def __str__(self):
        return self.question_text


# ------------------------------------------------------------
# ATTEMPT MODEL (stores user's answers)
# ------------------------------------------------------------
class Attempt(Document):
    user = ReferenceField(UserProfile, reverse_delete_rule=NULLIFY)
    quiz = ReferenceField(Quiz, reverse_delete_rule=CASCADE)

    # NEW: store user selected answers (index numbers like 0,1,2,3)
    answers = ListField(IntField(), default=[])

    # NEW: store number of correct answers
    correct_answers = IntField(default=0)

    score = IntField(default=0)
    submitted_at = DateTimeField(default=timezone.now)


# ------------------------------------------------------------
# LEADERBOARD MODEL
# ------------------------------------------------------------
class LeaderboardEntry(Document):
    user = ReferenceField(UserProfile, reverse_delete_rule=CASCADE)
    quiz = ReferenceField(Quiz, reverse_delete_rule=CASCADE)
    score = IntField(required=True)
    created_at = DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.user.username} - {self.quiz.title} ({self.score})"
