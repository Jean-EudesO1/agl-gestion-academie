from django.contrib.auth.views import LoginView
from django.urls import path

from . import gestion, views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("connexion/", LoginView.as_view(redirect_authenticated_user=True), name="connexion"),
    path("demo/<str:role>/", views.entrer_demo, name="entrer_demo"),
    path("quitter/", views.quitter, name="quitter"),
    path("profil/", views.profil, name="profil"),
    path("emploi-du-temps/", views.emploi_du_temps, name="emploi_du_temps"),
    # Élève
    path("notes/", views.eleve_notes, name="eleve_notes"),
    path("absences/", views.eleve_absences, name="eleve_absences"),
    path("cours/", views.eleve_cours, name="eleve_cours"),
    # Enseignant
    path("matiere/<int:pk>/", views.carnet, name="carnet"),
    path("matiere/<int:pk>/evaluation/", views.evaluation_ajouter, name="evaluation_ajouter"),
    path("matiere/<int:pk>/evaluation/<int:evaluation>/supprimer/", views.evaluation_supprimer, name="evaluation_supprimer"),
    path("matiere/<int:pk>/appels/", views.matiere_appels, name="matiere_appels"),
    path("matiere/<int:pk>/cours/", views.matiere_cours, name="matiere_cours"),
    path("matiere/<int:pk>/cours/nouveau/", views.cours_editer, name="cours_nouveau"),
    path("matiere/<int:pk>/cours/<int:cours>/", views.cours_editer, name="cours_editer"),
    path("matiere/<int:pk>/cours/<int:cours>/supprimer/", views.cours_supprimer, name="cours_supprimer"),
    path("appel/<int:pk>/", views.appel, name="appel"),
    path("departement/", views.mon_departement, name="mon_departement"),
    # Administration
    path("gestion/<slug:section>/", gestion.liste, name="gestion_liste"),
    path("gestion/<slug:section>/nouveau/", gestion.editer, name="gestion_nouveau"),
    path("gestion/<slug:section>/<int:pk>/", gestion.editer, name="gestion_editer"),
    path("gestion/<slug:section>/<int:pk>/supprimer/", gestion.supprimer, name="gestion_supprimer"),
]
