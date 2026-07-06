"""
Vue de la page d'accueil du chat.
"""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def chat_home(request):
    return render(request, "chat/home.html", {"user": request.user})
