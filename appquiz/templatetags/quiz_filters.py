# appquiz/templatetags/quiz_filters.py
from django import template

register = template.Library()

@register.filter
def pair_lists(list1, list2):
    """Pairs two lists safely without recursion."""
    try:
        return zip(list1, list2)
    except:
        return []

@register.filter
def index(list_obj, i):
    """Returns list[i] safely."""
    try:
        return list_obj[i-1]  # because options index is 1-based
    except:
        return ""
