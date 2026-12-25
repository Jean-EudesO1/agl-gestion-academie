import re
from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from ecole import calculs, demo
from ecole.models import (
    Academie, Classe, College, Cours, Eleve, Enseignant, Evaluation, Matiere, Note, Presence, Salle, Seance, Utilisateur,
)

STOCKAGE = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
Role = Utilisateur.Role


@override_settings(STORAGES=STOCKAGE, SECURE_SSL_REDIRECT=False)
class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.academie = demo.creer()
        cls.autre = demo.creer()

    def entrer(self, role, academie=None):
        u = demo.compte(academie or self.academie, role)
        self.client.force_login(u)
        return u


@override_settings(MODE_DEMO=False)
class ComptesTests(Base):
    def test_mot_de_passe_obligatoire(self):
        u = demo.compte(self.academie, Role.ADMIN)
        u.set_password("un-bon-secret")
        u.save()
        for mdp in ("", "faux"):
            self.client.post(reverse("connexion"), {"username": u.username, "password": mdp})
            self.assertNotIn("_auth_user_id", self.client.session)
        self.client.post(reverse("connexion"), {"username": u.username, "password": "un-bon-secret"})
        self.assertIn("_auth_user_id", self.client.session)

    def test_entree_demo_fermee(self):
        self.assertEqual(self.client.post(reverse("entrer_demo", args=["ADMIN"])).status_code, 404)

    def test_creation_d_un_eleve(self):
        self.entrer(Role.ADMIN)
        classe = Classe.objects.filter(college__academie=self.academie).first()
        r = self.client.post(
            reverse("gestion_nouveau", args=["eleves"]),
            {"first_name": "Aké", "last_name": "N'Dri", "classe": classe.pk, "annee_entree": 2026},
        )
        eleve = Eleve.objects.get(utilisateur__first_name="Aké")
        self.assertEqual(eleve.utilisateur.username, "ake.ndri")
        mdp = r.context["mot_de_passe"]
        self.assertTrue(eleve.utilisateur.check_password(mdp))
        self.assertNotIn(mdp, eleve.utilisateur.password)
        self.assertEqual((eleve.utilisateur.role, eleve.utilisateur.academie), (Role.ELEVE, self.academie))


@override_settings(MODE_DEMO=True)
class DroitsTests(Base):
    def test_toutes_les_pages_de_chaque_role(self):
        """Suit tous les liens internes : aucune page introuvable ni en erreur."""
        for role in Role.values:
            self.client.logout()
            self.entrer(role)
            vues, a_voir = set(), ["/"]
            while a_voir:
                adresse = a_voir.pop()
                if adresse in vues or adresse.startswith("/static"):
                    continue
                vues.add(adresse)
                r = self.client.get(adresse)
                self.assertEqual(r.status_code, 200, f"{role} {adresse}")
                a_voir += re.findall(r'<a [^>]*href="(/[^"#]*)"', r.content.decode())
            self.assertGreater(len(vues), 5)

    def test_roles_separes(self):
        m = demo.compte(self.academie, Role.ENSEIGNANT).enseignant.matieres.first()
        pages = {
            Role.ADMIN: reverse("gestion_liste", args=["eleves"]),
            Role.ENSEIGNANT: reverse("carnet", args=[m.pk]),
            Role.ELEVE: reverse("eleve_notes"),
        }
        for role in pages:
            self.entrer(role)
            for proprietaire, page in pages.items():
                self.assertEqual(self.client.get(page).status_code, 200 if role == proprietaire else 403)
        self.client.logout()
        for page in pages.values():
            self.assertEqual(self.client.get(page).status_code, 302)

    def test_academies_etanches(self):
        self.entrer(Role.ADMIN)
        college = College.objects.filter(academie=self.autre).first()
        for nom in ("gestion_editer", "gestion_supprimer"):
            self.assertEqual(self.client.post(reverse(nom, args=["colleges", college.pk])).status_code, 404)
        r = self.client.post(reverse("gestion_nouveau", args=["classes"]), {"nom": "Pirate", "college": college.pk})
        self.assertIn("college", r.context["form"].errors)

    def test_enseignant_limite_a_ses_matieres(self):
        u = self.entrer(Role.ENSEIGNANT)
        etrangere = Matiere.objects.filter(classe__college__academie=self.academie).exclude(
            enseignant=u.enseignant).filter(seances__isnull=False).first()
        for adresse in (
            reverse("carnet", args=[etrangere.pk]),
            reverse("evaluation_supprimer", args=[etrangere.pk, etrangere.evaluations.first().pk]),
            reverse("appel", args=[etrangere.seances.first().pk]),
        ):
            self.assertEqual(self.client.post(adresse).status_code, 404)

    def test_visiteurs_isoles(self):
        self.client.post(reverse("entrer_demo", args=["ENSEIGNANT"]))
        premiere = self.client.session[demo.CLE_SESSION]
        self.client.post(reverse("quitter"))
        self.client.post(reverse("entrer_demo", args=["ELEVE"]))
        self.assertEqual(self.client.session[demo.CLE_SESSION], premiere)
        autre = self.client_class()
        autre.post(reverse("entrer_demo", args=["ELEVE"]))
        self.assertNotEqual(autre.session[demo.CLE_SESSION], premiere)

    def test_purge(self):
        Academie.objects.filter(pk=self.autre.pk).update(cree_le=timezone.now() - timedelta(hours=25))
        self.assertEqual(demo.purger(), 1)
        self.assertTrue(Academie.objects.filter(pk=self.academie.pk).exists())


@override_settings(MODE_DEMO=True)
class EnseignantTests(Base):
    def setUp(self):
        self.prof = self.entrer(Role.ENSEIGNANT).enseignant
        self.matiere = self.prof.matieres.first()
        self.evaluation = self.matiere.evaluations.first()
        self.eleve = self.matiere.classe.eleves.first()
        self.champ = f"n_{self.evaluation.pk}_{self.eleve.pk}"
        self.carnet = reverse("carnet", args=[self.matiere.pk])

    def note(self):
        return Note.objects.filter(evaluation=self.evaluation, eleve=self.eleve).first()

    def test_saisie_modification_effacement(self):
        for saisie, attendu in (("14,5", 14.5), ("0", 0), ("20", 20)):
            self.client.post(self.carnet, {self.champ: saisie})
            self.assertEqual(float(self.note().valeur), attendu)
        self.client.post(self.carnet, {self.champ: ""})
        self.assertIsNone(self.note())

    def test_note_impossible(self):
        self.client.post(self.carnet, {self.champ: "12"})
        for saisie in ("21", "-1", "abc", "nan", "inf"):
            r = self.client.post(self.carnet, {self.champ: saisie})
            self.assertContains(r, "pas une note entre 0 et 20", status_code=422)
            self.assertContains(r, f'value="{saisie}"', status_code=422)
        self.assertEqual(float(self.note().valeur), 12)

    def test_note_d_un_eleve_d_une_autre_classe_ignoree(self):
        intrus = Eleve.objects.filter(utilisateur__academie=self.academie).exclude(classe=self.matiere.classe).first()
        self.client.post(self.carnet, {f"n_{self.evaluation.pk}_{intrus.pk}": "5"})
        self.assertFalse(Note.objects.filter(evaluation=self.evaluation, eleve=intrus).exists())

    def test_appel(self):
        seance = self.matiere.seances.first()
        adresse = reverse("appel", args=[seance.pk])
        jour = self.client.get(adresse).context["jour"]
        self.client.post(f"{adresse}?date={jour}", {f"p_{self.eleve.pk}": "ABSENT", f"j_{self.eleve.pk}": "on"})
        p = Presence.objects.get(seance=seance, eleve=self.eleve, date=jour)
        self.assertEqual((p.statut, p.justifiee), ("ABSENT", True))
        futur = timezone.localdate() + timedelta(days=30)
        self.assertEqual(self.client.get(f"{adresse}?date={futur}").status_code, 404)

    def test_cours_visible_par_la_classe(self):
        adresse = reverse("cours_nouveau", args=[self.matiere.pk])
        self.client.post(adresse, {"type": "COURS", "titre": "Fractions", "contenu": "<b>a/b</b>", "a_rendre_le": "2030-01-01"})
        self.assertIsNone(Cours.objects.get(titre="Fractions").a_rendre_le)
        self.client.force_login(self.eleve.utilisateur)
        r = self.client.get(reverse("eleve_cours"))
        self.assertContains(r, "Fractions")
        self.assertContains(r, "&lt;b&gt;a/b&lt;/b&gt;")


@override_settings(MODE_DEMO=True)
class AdministrationTests(Base):
    def setUp(self):
        self.entrer(Role.ADMIN)

    def test_conflits_d_horaire(self):
        s = Seance.objects.filter(matiere__classe__college__academie=self.academie).first()
        libre = Salle.objects.filter(college=s.salle.college).exclude(pk=s.salle_id).first()
        with self.assertRaisesMessage(ValidationError, "La salle est déjà prise"):
            Seance(matiere=s.matiere, salle=s.salle, jour=s.jour, debut=s.debut, fin=s.fin).full_clean()
        with self.assertRaisesMessage(ValidationError, "La classe a déjà cours"):
            Seance(matiere=s.matiere, salle=libre, jour=s.jour, debut=s.debut, fin=s.fin).full_clean()
        # Deux séances qui se suivent ne se chevauchent pas.
        Seance(matiere=s.matiere, salle=libre, jour=5, debut=time(8), fin=time(10)).save()
        Seance(matiere=s.matiere, salle=libre, jour=5, debut=time(10), fin=time(11)).full_clean()

    def test_modifier_puis_supprimer(self):
        salle = Salle.objects.filter(college__academie=self.academie).first()
        r = self.client.post(
            reverse("gestion_editer", args=["salles", salle.pk]),
            {"numero": "Z9", "college": salle.college_id, "capacite": 12}, follow=True,
        )
        self.assertContains(r, "Z9")
        r = self.client.post(reverse("gestion_supprimer", args=["salles", salle.pk]), follow=True)
        self.assertContains(r, "Suppression impossible")
        self.assertTrue(Salle.objects.filter(pk=salle.pk).exists())

    def test_rien_n_est_supprime_par_un_simple_lien(self):
        e = Enseignant.objects.filter(utilisateur__academie=self.academie).first()
        adresse = reverse("gestion_supprimer", args=["enseignants", e.pk])
        self.client.get(adresse)
        self.assertTrue(Enseignant.objects.filter(pk=e.pk).exists())
        self.client.post(adresse)
        self.assertFalse(Utilisateur.objects.filter(pk=e.utilisateur_id).exists())

    def test_nom_de_college_en_double(self):
        nom = College.objects.filter(academie=self.academie).first().nom
        r = self.client.post(reverse("gestion_nouveau", args=["colleges"]), {"nom": nom})
        self.assertContains(r, "Un collège porte déjà ce nom.")


class CalculsTests(Base):
    def test_moyennes_ponderees(self):
        m = Matiere.objects.filter(classe__college__academie=self.academie, coefficient=4).first()
        n = Matiere.objects.filter(classe=m.classe, coefficient=2).first()
        Evaluation.objects.filter(matiere__classe=m.classe).delete()
        eleve = m.classe.eleves.first()
        for matiere, valeur, coef in ((m, 10, 1), (m, 16, 2), (n, 8, 1)):
            ev = Evaluation.objects.create(matiere=matiere, titre="Test", coefficient=coef)
            Note.objects.create(evaluation=ev, eleve=eleve, valeur=valeur)
        self.assertEqual(calculs.moyennes_par_matiere([m])[m.pk][eleve.pk], 14)
        self.assertEqual(calculs.moyennes_generales([m, n])[eleve.pk], (14 * 4 + 8 * 2) / 6)
        self.assertIsNone(calculs.ponderee([]))
