import os
import requests

# adresse de l'API : nom du conteneur "api" sur le réseau Docker
API_URL = os.environ.get("API_URL", "http://api:5000")


def lister_films(criteres):
    r = requests.get(f"{API_URL}/films", params=criteres, timeout=5)
    return r.json()["films"]


def lire_film(id_film):
    r = requests.get(f"{API_URL}/films/{id_film}", timeout=5)
    if r.status_code == 404:
        return None
    return r.json()


def ajouter_film(film):
    r = requests.post(f"{API_URL}/films", json=film, timeout=5)
    return r.status_code == 201


def modifier_film(id_film, film):
    r = requests.put(f"{API_URL}/films/{id_film}", json=film, timeout=5)
    return r.status_code == 200


def supprimer_film(id_film):
    r = requests.delete(f"{API_URL}/films/{id_film}", timeout=5)
    return r.status_code == 200