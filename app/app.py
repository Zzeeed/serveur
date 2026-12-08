import os
import requests
from flask import Flask, render_template, request, redirect, url_for, flash

import api_client

app = Flask(__name__)
app.secret_key = "rt0705"  # nécessaire pour les messages flash

SUPPORTS = ["DVD", "Blu-ray", "Numérique"]


def personne(texte):
    # "Robert De Niro" -> prénom "Robert", nom "De Niro"
    morceaux = texte.strip().split(" ", 1)
    if len(morceaux) == 1:
        return {"nom": morceaux[0], "prenom": ""}
    return {"nom": morceaux[1].strip(), "prenom": morceaux[0]}


def lire_formulaire():
    film = {}
    for champ in ["titre", "annee", "genre", "duree", "support"]:
        film[champ] = request.form.get(champ, "").strip()

    # le formulaire envoie du texte, l'API attend des nombres
    film["annee"] = int(film["annee"]) if film["annee"].isdigit() else None
    film["duree"] = int(film["duree"]) if film["duree"].isdigit() else None

    film["realisateur"] = {
        "nom": request.form.get("realisateur_nom", "").strip(),
        "prenom": request.form.get("realisateur_prenom", "").strip(),
    }

    # un acteur par ligne
    lignes = request.form.get("acteurs", "").splitlines()
    film["acteurs"] = [personne(ligne) for ligne in lignes if ligne.strip()]
    return film


@app.route("/")
def accueil():
    return redirect(url_for("liste"))


@app.route("/films")
def liste():
    criteres = {
        "titre": request.args.get("titre", ""),
        "genre": request.args.get("genre", ""),
        "support": request.args.get("support", ""),
        "acteur": request.args.get("acteur", ""),
    }
    films = api_client.lister_films(criteres)
    return render_template("liste.html", films=films, criteres=criteres, supports=SUPPORTS)


@app.route("/films/<int:id_film>")
def detail(id_film):
    film = api_client.lire_film(id_film)
    if film is None:
        return render_template("erreur.html", message="Film introuvable"), 404
    return render_template("detail.html", film=film)


@app.route("/films/ajouter", methods=["GET", "POST"])
def ajouter():
    film = {}
    erreur = None

    if request.method == "POST":
        film = lire_formulaire()
        if api_client.ajouter_film(film):
            flash(f"« {film['titre']} » a été ajouté.")
            return redirect(url_for("liste"))
        erreur = "Le film n'a pas pu être ajouté : vérifie les champs obligatoires et l'année."

    return render_template("formulaire.html", titre_page="Ajouter un film",
                           film=film, erreur=erreur, supports=SUPPORTS)


@app.route("/films/<int:id_film>/modifier", methods=["GET", "POST"])
def modifier(id_film):
    erreur = None

    if request.method == "POST":
        film = lire_formulaire()
        if api_client.modifier_film(id_film, film):
            flash("Les modifications ont été enregistrées.")
            return redirect(url_for("detail", id_film=id_film))
        erreur = "Le film n'a pas pu être modifié : vérifie les champs obligatoires et l'année."
    else:
        film = api_client.lire_film(id_film)
        if film is None:
            return render_template("erreur.html", message="Film introuvable"), 404

    return render_template("formulaire.html", titre_page="Modifier un film",
                           film=film, erreur=erreur, supports=SUPPORTS)


@app.route("/films/<int:id_film>/supprimer", methods=["POST"])
def supprimer(id_film):
    if api_client.supprimer_film(id_film):
        flash("Le film a été supprimé.")
    else:
        flash("Film introuvable.")
    return redirect(url_for("liste"))


@app.errorhandler(requests.exceptions.ConnectionError)
def api_indisponible(e):
    return render_template("erreur.html", message="Le service de données ne répond pas."), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
