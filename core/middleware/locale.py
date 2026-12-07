"""Middleware activant la langue choisie par l'utilisateur dans UserSettings.language."""

from django.utils import translation
from django.utils.deprecation import MiddlewareMixin

SUPPORTED_LANGUAGES = {"fr", "en"}


class UserLocaleMiddleware(MiddlewareMixin):
    """Active la langue utilisateur (fr/en) pour les templates, emails et réponses API."""

    def process_request(self, request):
        lang = "fr"
        user = getattr(request, "user", None)
        if user and user.is_authenticated:
            settings_obj = getattr(user, "settings", None)
            if settings_obj and settings_obj.language in SUPPORTED_LANGUAGES:
                lang = settings_obj.language
        translation.activate(lang)
        request.LANGUAGE_CODE = lang

    def process_response(self, request, response):
        response.setdefault("Content-Language", getattr(request, "LANGUAGE_CODE", "fr"))
        translation.deactivate()
        return response
