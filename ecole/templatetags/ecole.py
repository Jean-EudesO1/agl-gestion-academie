from django import template
from django.utils.html import format_html

register = template.Library()


@register.filter
def note(valeur):
    """12,5 plutôt que 12.50 ; un tiret quand il n'y a pas de note."""
    if valeur is None or valeur == "":
        return "–"
    return f"{float(valeur):.2f}".rstrip("0").rstrip(".").replace(".", ",")


@register.filter
def saisie(valeur):
    """Contenu d'une case du carnet : une note bien écrite, ou le texte refusé tel quel."""
    if valeur is None or isinstance(valeur, str):
        return valeur or ""
    return note(valeur)


@register.filter
def moyenne(valeur):
    """Une moyenne sur 20, en rouge sous 10 comme sur une copie corrigée."""
    if valeur is None:
        return format_html('<span class="discret">{}</span>', "–")
    texte = f"{valeur:.2f}".replace(".", ",")
    return format_html('<b class="{}">{}</b>', "rouge" if valeur < 10 else "vert", texte)


@register.filter
def heures(valeur):
    return f"{float(valeur):g}".replace(".", ",") + " h"
