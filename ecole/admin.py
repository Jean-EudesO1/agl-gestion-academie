from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Academie, Utilisateur

admin.site.register(Academie)


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ["username", "first_name", "last_name", "role", "academie"]
    list_filter = ["role", "academie"]
    fieldsets = [*UserAdmin.fieldsets, ("AGL", {"fields": ["role", "academie", "telephone"]})]
