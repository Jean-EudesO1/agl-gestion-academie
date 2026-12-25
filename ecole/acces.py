from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.views.decorators.cache import never_cache

from .models import Utilisateur

Role = Utilisateur.Role


def role_requis(role):
    """Réserve une page à un rôle, avec le profil correspondant et une académie."""

    def decorateur(vue):
        @wraps(vue)
        @never_cache
        @login_required
        def protegee(request, *args, **kwargs):
            u = request.user
            profil = {Role.ENSEIGNANT: "enseignant", Role.ELEVE: "eleve"}.get(role)
            if u.role != role or not u.academie_id or (profil and not hasattr(u, profil)):
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return protegee

    return decorateur


admin_requis = role_requis(Role.ADMIN)
enseignant_requis = role_requis(Role.ENSEIGNANT)
eleve_requis = role_requis(Role.ELEVE)
