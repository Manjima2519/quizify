# appquiz/urls.py
from django.urls import path
from . import views
from appquiz import views_organizer

urlpatterns = [
    # Public
    path('', views.home, name='home'),
    path('register/', views.user_register, name='register'),
    path('login/', views.user_login, name='login'),
    path('quizzes/', views.quiz_list, name='quiz_list'),
    path('logout/', views.user_logout, name='user_logout'),

    # Quizzes
    #path('quizzes/search/', views.search_quizzes, name='search_quizzes'),
    path("quiz/<str:quiz_id>/", views.quiz_detail, name="quiz_detail"),
    path("quiz/<str:quiz_id>/start/", views.quiz_start, name="quiz_start"),
    path("quiz/<str:quiz_id>/question/<str:q_id>/",  views.quiz_question,  name="quiz_question"),
    path('quiz/<str:quiz_id>/leaderboard/', views.leaderboard, name='leaderboard'),
    path("quiz/<str:quiz_id>/finish/", views.quiz_finish, name="quiz_finish"),
   



    # Participant
    path('dashboard/', views.user_dashboard, name='user_dashboard'),
    path('attempt/<str:attempt_id>/result/', views.view_result, name='view_result'),
    path("quiz/<str:quiz_id>/submit/", views.submit_quiz, name="submit_quiz"),
    path('attempt/<str:attempt_id>/delete/', views.delete_attempt, name='delete_attempt'),
    path('profile/update/', views.update_profile, name='update_profile'),
    path('profile/change-password/', views.change_password, name='change_password'),
    path('quiz/<str:quiz_id>/my-rank/', views.my_rank, name='my_rank'),
    path('global-leaderboard/', views.global_leaderboard, name='global_leaderboard'),
    path('user/forgot-password/', views.user_forgot_password, name='user_forgot_password'),
    path("user/reset-password/<str:token>/", views.user_reset_password, name="user_reset_password"),
    path('user/<str:username>/', views.view_user_profile, name='view_user_profile'),

    # Organizer
 
    path('organizer/register/', views_organizer.organizer_register, name='organizer_register'),
    path('organizer/login/', views_organizer.organizer_login, name='organizer_login'),
    path('organizer/logout/', views_organizer.organizer_logout, name='organizer_logout'),
    path('organizer/dashboard/', views_organizer.organizer_dashboard, name='organizer_dashboard'),
    path('organizer/add_quiz/', views_organizer.add_quiz, name='add_quiz'),
    path('organizer/add_question/<str:quiz_id>/', views_organizer.add_question, name='add_question'),
    path('organizer/edit_quiz/<str:quiz_id>/', views_organizer.edit_quiz, name='edit_quiz'),
    path('organizer/<str:quiz_id>/edit_question/<str:question_id>/', views_organizer.edit_question, name='edit_question'),
    path('organizer/<str:quiz_id>/delete_quiz/', views_organizer.delete_quiz, name='delete_quiz'),
    path('organizer/<str:quiz_id>/delete_question/<str:question_id>/', views_organizer.delete_question, name='delete_question'),
    path('organizer/delete_quiz/<str:quiz_id>/', views_organizer.delete_quiz, name='delete_quiz'),
    path("organizer/profile/",  views_organizer.organizer_update_profile, name="organizer_update_profile"),
    path("organizer/change-password/", views_organizer.organizer_change_password, name="organizer_change_password"),
    path('organizer/forgot-password/', views_organizer.organizer_forgot_password, name='organizer_forgot_password'),
    path("organizer/reset-password/<str:org_id>/", views_organizer.organizer_reset_password, name="organizer_reset_password"),
    # Admin
# ADMIN URLS
    path("admin-login/", views.admin_login, name="admin_login"),
    path('siteadmin/dashboard/', views.admin_dashboard, name='admin_dashboard'),

# Quiz approvals
    path('siteadmin/quiz/<str:quiz_id>/approve/', views.approve_quiz, name='approve_quiz'),
    path('siteadmin/quiz/<str:quiz_id>/unapprove/', views.unapprove_quiz, name='unapprove_quiz'),

# Manage users
    path('siteadmin/users/', views.manage_users, name='manage_users'),
    path("siteadmin/manage-organizers/", views.manage_organizers, name="manage_organizers"),
    path('siteadmin/pause_user/<str:user_id>/', views.pause_user, name="pause_user"),
    path('siteadmin/resume_user/<str:user_id>/', views.resume_user, name="resume_user"),
    path("siteadmin/approve_organizer/<user_id>/", views.approve_organizer, name="approve_organizer"),
    path("siteadmin/reject_organizer/<user_id>/", views.reject_organizer, name="reject_organizer"),

   # path('siteadmin/user/<str:user_id>/change-role/', views.change_user_role, name='change_user_role'),
    path('siteadmin/user/<str:user_id>/delete/', views.delete_user, name='delete_user'),

# View all quizzes
    path('siteadmin/quizzes/', views.admin_view_all_quizzes, name='admin_view_all_quizzes'),
    path('siteadmin/quiz/<str:quiz_id>/delete/', views.admin_delete_quiz, name='admin_delete_quiz'),

# Submissions
    path('siteadmin/submissions/', views.admin_view_submissions, name='admin_view_submissions'),

# Search users
    path('siteadmin/user-search/', views.admin_user_search, name='admin_user_search'),

]
