from datetime import date, datetime

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Academie(models.Model):
    """Racine de toutes les données : un utilisateur ne voit que son académie."""

    nom = models.CharField(max_length=150)
    demo = models.BooleanField(default=False, editable=False)
    cree_le = models.DateTimeField(default=timezone.now, editable=False)

    def __str__(self):
        return self.nom


class Utilisateur(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administration"
        ENSEIGNANT = "ENSEIGNANT", "Enseignant"
        ELEVE = "ELEVE", "Élève"

    role = models.CharField("rôle", max_length=10, choices=Role, default=Role.ADMIN)
    academie = models.ForeignKey(
        Academie, on_delete=models.CASCADE, related_name="utilisateurs", null=True, blank=True
    )
    telephone = models.CharField("téléphone", max_length=30, blank=True)

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def initiales(self):
        return f"{self.first_name[:1]}{self.last_name[:1]}".upper() or self.username[:2].upper()


class College(models.Model):
    academie = models.ForeignKey(Academie, on_delete=models.CASCADE, related_name="colleges")
    nom = models.CharField(max_length=150)
    adresse = models.CharField(max_length=200, blank=True)
    telephone = models.CharField("téléphone", max_length=30, blank=True)
    site_web = models.URLField("site web", blank=True)

    class Meta:
        ordering = ["nom"]
        constraints = [models.UniqueConstraint(fields=["academie", "nom"], name="college_unique")]

    def __str__(self):
        return self.nom


class Departement(models.Model):
    college = models.ForeignKey(College, on_delete=models.PROTECT, related_name="departements", verbose_name="collège")
    nom = models.CharField(max_length=150)
    responsable = models.OneToOneField(
        "Enseignant", on_delete=models.SET_NULL, null=True, blank=True, related_name="departement_dirige"
    )

    class Meta:
        ordering = ["college__nom", "nom"]
        constraints = [models.UniqueConstraint(fields=["college", "nom"], name="departement_unique")]

    def __str__(self):
        return f"{self.nom}, {self.college}"


class Enseignant(models.Model):
    utilisateur = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, related_name="enseignant")
    departement = models.ForeignKey(
        Departement, on_delete=models.PROTECT, related_name="enseignants", verbose_name="département"
    )
    indice = models.PositiveIntegerField(default=300)
    date_prise_fonction = models.DateField("prise de fonction", default=timezone.localdate)

    class Meta:
        ordering = ["utilisateur__last_name", "utilisateur__first_name"]

    def __str__(self):
        return str(self.utilisateur)


class Classe(models.Model):
    college = models.ForeignKey(College, on_delete=models.PROTECT, related_name="classes", verbose_name="collège")
    nom = models.CharField(max_length=50)

    class Meta:
        ordering = ["college__nom", "nom"]
        constraints = [models.UniqueConstraint(fields=["college", "nom"], name="classe_unique")]

    def __str__(self):
        return f"{self.nom}, {self.college}"


class Eleve(models.Model):
    utilisateur = models.OneToOneField(Utilisateur, on_delete=models.CASCADE, related_name="eleve")
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT, related_name="eleves")
    annee_entree = models.PositiveIntegerField(
        "année d'entrée", default=date.today().year, validators=[MinValueValidator(1990), MaxValueValidator(2100)]
    )

    class Meta:
        ordering = ["utilisateur__last_name", "utilisateur__first_name"]

    def __str__(self):
        # Nom en premier, comme sur une liste de classe.
        return f"{self.utilisateur.last_name} {self.utilisateur.first_name}"


class Salle(models.Model):
    college = models.ForeignKey(College, on_delete=models.PROTECT, related_name="salles", verbose_name="collège")
    numero = models.CharField("numéro", max_length=50)
    capacite = models.PositiveIntegerField("capacité", validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["college__nom", "numero"]
        constraints = [models.UniqueConstraint(fields=["college", "numero"], name="salle_unique")]

    def __str__(self):
        return f"{self.numero}, {self.college}"


class Matiere(models.Model):
    """Une matière enseignée à une classe."""

    libelle = models.CharField("libellé", max_length=150)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT, related_name="matieres")
    departement = models.ForeignKey(
        Departement, on_delete=models.PROTECT, related_name="matieres", verbose_name="département"
    )
    enseignant = models.ForeignKey(
        Enseignant, on_delete=models.SET_NULL, null=True, blank=True, related_name="matieres"
    )
    coefficient = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(10)])

    class Meta:
        ordering = ["classe__nom", "libelle"]
        verbose_name = "matière"
        constraints = [models.UniqueConstraint(fields=["classe", "libelle"], name="matiere_unique")]

    def __str__(self):
        return f"{self.libelle}, {self.classe.nom}"

    def clean(self):
        if self.classe_id and self.departement_id and self.classe.college_id != self.departement.college_id:
            raise ValidationError({"departement": "Ce département n'est pas dans le collège de la classe."})


class Seance(models.Model):
    class Jour(models.IntegerChoices):
        LUNDI = 0, "Lundi"
        MARDI = 1, "Mardi"
        MERCREDI = 2, "Mercredi"
        JEUDI = 3, "Jeudi"
        VENDREDI = 4, "Vendredi"
        SAMEDI = 5, "Samedi"

    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE, related_name="seances", verbose_name="matière")
    salle = models.ForeignKey(Salle, on_delete=models.PROTECT, related_name="seances")
    jour = models.PositiveSmallIntegerField(choices=Jour)
    debut = models.TimeField("début")
    fin = models.TimeField()

    class Meta:
        ordering = ["jour", "debut"]
        verbose_name = "séance"

    def __str__(self):
        return f"{self.matiere}, {self.get_jour_display().lower()} {self.debut:%H:%M}"

    @property
    def heures(self):
        jour = date(2000, 1, 1)
        return (datetime.combine(jour, self.fin) - datetime.combine(jour, self.debut)).seconds / 3600

    @property
    def rang(self):
        """Position dans la grille : une ligne par demi-heure depuis 7 h."""
        return (self.debut.hour - 7) * 2 + self.debut.minute // 30

    @property
    def duree(self):
        return int(self.heures * 2)

    def clean(self):
        if not (self.debut and self.fin and self.matiere_id and self.salle_id and self.jour is not None):
            return
        if self.fin <= self.debut:
            raise ValidationError({"fin": "La fin doit être après le début."})
        if any(h.minute not in (0, 30) or h.second for h in (self.debut, self.fin)):
            raise ValidationError("Les séances commencent et finissent à l'heure pile ou à la demie.")
        if self.debut.hour < 7 or (self.fin.hour, self.fin.minute) > (19, 0):
            raise ValidationError("Les séances ont lieu entre 7 h et 19 h.")
        if self.salle.college_id != self.matiere.classe.college_id:
            raise ValidationError({"salle": "Cette salle n'est pas dans le collège de la classe."})

        memes_heures = Seance.objects.filter(jour=self.jour, debut__lt=self.fin, fin__gt=self.debut).exclude(pk=self.pk)
        conflits = [("La salle est déjà prise", memes_heures.filter(salle=self.salle)),
                    ("La classe a déjà cours", memes_heures.filter(matiere__classe=self.matiere.classe))]
        if self.matiere.enseignant_id:
            conflits.append(
                ("L'enseignant a déjà cours", memes_heures.filter(matiere__enseignant=self.matiere.enseignant_id))
            )
        erreurs = []
        for message, seances in conflits:
            if autre := seances.select_related("matiere__classe").first():
                erreurs.append(f"{message} : {autre.matiere}, de {autre.debut:%H:%M} à {autre.fin:%H:%M}.")
        if erreurs:
            raise ValidationError(erreurs)


class Evaluation(models.Model):
    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE, related_name="evaluations")
    titre = models.CharField(max_length=60)
    date = models.DateField(default=timezone.localdate)
    coefficient = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(10)])

    class Meta:
        ordering = ["date", "id"]

    def __str__(self):
        return self.titre


class Note(models.Model):
    evaluation = models.ForeignKey(Evaluation, on_delete=models.CASCADE, related_name="notes")
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE, related_name="notes")
    valeur = models.DecimalField(
        max_digits=4, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(20)]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["evaluation", "eleve"], name="note_unique"),
            models.CheckConstraint(condition=models.Q(valeur__gte=0, valeur__lte=20), name="note_sur_20"),
        ]


class Presence(models.Model):
    class Statut(models.TextChoices):
        PRESENT = "PRESENT", "Présent"
        RETARD = "RETARD", "Retard"
        ABSENT = "ABSENT", "Absent"

    seance = models.ForeignKey(Seance, on_delete=models.CASCADE, related_name="presences")
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE, related_name="presences")
    date = models.DateField()
    statut = models.CharField(max_length=8, choices=Statut, default=Statut.PRESENT)
    justifiee = models.BooleanField("justifiée", default=False)

    class Meta:
        ordering = ["-date", "-seance__debut"]
        constraints = [models.UniqueConstraint(fields=["seance", "eleve", "date"], name="presence_unique")]


class Cours(models.Model):
    class Type(models.TextChoices):
        COURS = "COURS", "Cours"
        EXERCICE = "EXERCICE", "Exercice"

    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE, related_name="cours")
    type = models.CharField(max_length=8, choices=Type, default=Type.COURS)
    titre = models.CharField(max_length=200)
    contenu = models.TextField()
    a_rendre_le = models.DateField("à rendre le", null=True, blank=True)
    publie_le = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-publie_le"]
        verbose_name_plural = "cours"

    def __str__(self):
        return self.titre
