import secrets
import unicodedata

from django import forms
from django.db import transaction

from .models import (
    Classe, College, Cours, Departement, Eleve, Enseignant, Evaluation, Matiere, Salle, Seance, Utilisateur,
)

DATE = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
HEURE = forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": 1800})

# Chemin de chaque modèle vers son académie.
VERS_ACADEMIE = {
    College: "academie",
    Departement: "college__academie",
    Classe: "college__academie",
    Salle: "college__academie",
    Matiere: "classe__college__academie",
    Seance: "matiere__classe__college__academie",
    Enseignant: "utilisateur__academie",
    Eleve: "utilisateur__academie",
}


def de_l_academie(modele, academie):
    return modele.objects.filter(**{VERS_ACADEMIE[modele]: academie})


class FormulaireAcademie(forms.ModelForm):
    """Les listes déroulantes ne proposent que les éléments de l'académie."""

    def __init__(self, *args, academie, **kwargs):
        super().__init__(*args, **kwargs)
        self.academie = academie
        for champ in self.fields.values():
            if isinstance(champ, forms.ModelChoiceField):
                champ.queryset = de_l_academie(champ.queryset.model, academie)
                champ.empty_label = "Choisir" if champ.required else "Aucun"


class CollegeForm(FormulaireAcademie):
    class Meta:
        model = College
        fields = ["nom", "adresse", "telephone", "site_web"]

    def clean(self):
        # L'académie n'est pas un champ du formulaire : on la fixe avant le contrôle d'unicité.
        self.instance.academie = self.academie
        return super().clean()

    def validate_unique(self):
        doublon = College.objects.filter(academie=self.academie, nom=self.cleaned_data.get("nom"))
        if doublon.exclude(pk=self.instance.pk).exists():
            self.add_error("nom", "Un collège porte déjà ce nom.")


class DepartementForm(FormulaireAcademie):
    class Meta:
        model = Departement
        fields = ["nom", "college", "responsable"]


class ClasseForm(FormulaireAcademie):
    class Meta:
        model = Classe
        fields = ["nom", "college"]


class SalleForm(FormulaireAcademie):
    class Meta:
        model = Salle
        fields = ["numero", "college", "capacite"]


class MatiereForm(FormulaireAcademie):
    class Meta:
        model = Matiere
        fields = ["libelle", "classe", "departement", "enseignant", "coefficient"]


class SeanceForm(FormulaireAcademie):
    class Meta:
        model = Seance
        fields = ["matiere", "salle", "jour", "debut", "fin"]
        widgets = {"debut": HEURE, "fin": HEURE}


def base_identifiant(prenom, nom):
    """prenom.nom, sans accents ni espaces."""
    texte = unicodedata.normalize("NFKD", f"{prenom}.{nom}".lower())
    return "".join(c for c in texte if c.isascii() and (c.isalnum() or c == ".")).strip(".")[:140] or "compte"


def identifiant_libre(prenom, nom):
    """Ajoute un numéro si l'identifiant est déjà pris."""
    base = base_identifiant(prenom, nom)
    identifiant, n = base, 1
    while Utilisateur.objects.filter(username=identifiant).exists():
        n += 1
        identifiant = f"{base}{n}"
    return identifiant


class ProfilForm(FormulaireAcademie):
    """Crée ou modifie ensemble la personne et son compte."""

    role = None
    first_name = forms.CharField(label="Prénom", max_length=150)
    last_name = forms.CharField(label="Nom", max_length=150)
    email = forms.EmailField(label="Email", required=False)
    telephone = forms.CharField(label="Téléphone", max_length=30, required=False)
    field_order = ["first_name", "last_name", "email", "telephone"]
    COMPTE = ["first_name", "last_name", "email", "telephone"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mot_de_passe = None
        if self.instance.pk:
            for nom in self.COMPTE:
                self.fields[nom].initial = getattr(self.instance.utilisateur, nom)

    @transaction.atomic
    def save(self, commit=True):
        nouveau = not self.instance.pk
        u = Utilisateur(role=self.role, academie=self.academie) if nouveau else self.instance.utilisateur
        for nom in self.COMPTE:
            setattr(u, nom, self.cleaned_data[nom])
        if nouveau:
            u.username = identifiant_libre(u.first_name, u.last_name)
            self.mot_de_passe = secrets.token_urlsafe(9)
            u.set_password(self.mot_de_passe)
        u.save()
        self.instance.utilisateur = u
        return super().save(commit)


class EnseignantForm(ProfilForm):
    role = Utilisateur.Role.ENSEIGNANT

    class Meta:
        model = Enseignant
        fields = ["departement", "indice", "date_prise_fonction"]
        widgets = {"date_prise_fonction": DATE}


class EleveForm(ProfilForm):
    role = Utilisateur.Role.ELEVE

    class Meta:
        model = Eleve
        fields = ["classe", "annee_entree"]


class EvaluationForm(forms.ModelForm):
    class Meta:
        model = Evaluation
        fields = ["titre", "date", "coefficient"]
        widgets = {"date": DATE}


class CoursForm(forms.ModelForm):
    class Meta:
        model = Cours
        fields = ["type", "titre", "contenu", "a_rendre_le"]
        widgets = {"a_rendre_le": DATE, "contenu": forms.Textarea(attrs={"rows": 9})}
        help_texts = {"a_rendre_le": "Pour un exercice seulement"}

    def clean(self):
        donnees = super().clean()
        if donnees.get("type") == Cours.Type.COURS:
            donnees["a_rendre_le"] = None
        return donnees
