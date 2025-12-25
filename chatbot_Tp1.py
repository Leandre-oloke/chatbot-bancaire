#!/usr/bin/env python3
"""
– Chatbot Bancaire Basé sur des Règles (Mode CLI)
"""

# ======= IMPORTS =======
import re # utilisé pour l'extraction d'entités
import sqlite3 #utilisés pour sauvegarder l'historique des conversations
import json # permet d'utiliser JSON pour stocker les entités dans la DB
from datetime import datetime, timezone # pour sauvegarder les temps exacts des interactions
import math #une blibliothèque mathématique de base pour les eventuels calculs 

# ============================================================
#                  DONNÉES FACTICES (SIMULATION)
# ============================================================

# Dictionnaire simulant une base de données clients
CLIENTS = {
    "12345": {
        "nom": "O. Léandre",
        "solde": 125000,
        "derniere_transaction": "Retrait 25 000 FCFA le 20/11/2025"
    },
    "67890": {
        "nom": "M. Kouyate",
        "solde": 54000,
        "derniere_transaction": "Paiement 10 000 FCFA le 21/11/2025"
    },
    # utilisateur invité sans solde ni transaction
    "00001": {
        "nom": "Invité",
        "solde": None,
        "derniere_transaction": None
    }
}

#un dictionnaire avec les infos de l'agence
AGENCE_INFO = {
    "horaires": "Lundi à Vendredi : 8h à 17h",
    "telephone": "+221 33 123 45 67",
    "email": "support@banque-example.com"
}

# ============================================================
#             DATABASE LOGGER (SQLite – historique)
# ============================================================

# DB_PATH = "chatbot_logs.db" #chemin vers le fichier de la base de données SQLite
DB_PATH = "D:\\Mes fichiers\\Mes Etudes\\INGC-ESMT\\INGC2\\Base de l'IA\\Nouveau dossier\\chatbot_logs.db" #chemin vers le fichier de la base de données SQLite

#"""Initialisation de la base de données."""
def init_db():
    """Crée la table logs si pas encore présente."""
    conn = sqlite3.connect(DB_PATH) 
    c = conn.cursor() 
    c.execute(""" 
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_message TEXT,
        bot_response TEXT,
        intent TEXT,
        entities TEXT,
        timestamp TEXT
    )
    """)
    conn.commit() #sauvegarde les changements
    conn.close() #ferme la connexion
    # conn = sqlite3.connect(DB_PATH)  : connexion à la base de données
    # c = conn.cursor() : création d'un curseur pour exécuter des commandes SQL
  

#"""Enregistre une interaction dans la base de données."""
def log_interaction(user_message, bot_response, intent, entities):
    """Enregistre l'interaction (convertit entities en JSON)."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        'INSERT INTO logs (user_message, bot_response, intent, entities, timestamp) VALUES (?,?,?,?,?)',
        (user_message, bot_response, intent, json.dumps(entities),
         datetime.now(timezone.utc).isoformat())
    )
    conn.commit()
    conn.close()
    # json.dumps convertit le dictionnaire entities en chaîne JSON

# ============================================================
#                         UTILITAIRES
# ============================================================

# Fonctions d'extraction d'entités (montant, durée, date)
def extract_amount(text):
    """
    Extrait un montant à partir d'un texte.
    Gère formats: 23000, 23 000, 23.000, 23,000, 1 200 000
    Retourne un int (montant en unités), ou None.
    """
    # On cherche la première suite de chiffres qui peut contenir espaces/., 
    m = re.search(r'(\d{1,3}(?:[ \.,]\d{3})+|\d+)', text) #cherche des nombres avec ou sans séparateurs
    if not m:
        return None 
    raw = m.group(1)
    # Enlève séparateurs milliers et points/virgules
    cleaned = re.sub(r'[ \.,]', '', raw)
    if cleaned.isdigit(): 
        try:
            return int(cleaned)
        except ValueError:
            return None
    return None
    #isdigit() vérifie que la chaîne ne contient que des chiffres

# Formatte un montant en chaîne lisible
def format_amount(amount):
    """Formate un entier en chaîne lisible avec espaces milliers (ex: 1 234 567)."""
    return f"{amount:,}".replace(",", " ") # utilise la virgule comme séparateur puis remplace par espace

# Extrait une durée en mois
def extract_duration_months(text):
    """Extrait une durée exprimée en mois (ex: '6 mois')."""
    m = re.search(r'(\d{1,2})\s*(mois|months|month)\b', text.lower())# cherche des durées en mois
    if m:
        return int(m.group(1)) # retourne le nombre de mois trouvé
    return None

# Extrait une date au format JJ/MM/AAAA ou variantes
def extract_date(text):
    """Extrait une date JJ/MM/AAAA (ou variantes)."""
    m = re.search(r'(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})', text) #cherche des dates au format JJ/MM/AAAA ou JJ-MM-AAAA
    if m:
        return m.group(1) # retourne la date trouvée
    return None

# ============================================================
#                     CLASSIFICATION D'INTENTION
# ============================================================
# Dictionnaire des mots-clés par intention
INTENT_KEYWORDS = {
    "salutation": ["bonjour", "salut", "bonsoir", "hello"],
    "solde_compte": ["solde", "balance", "compte"],
    "derniere_transaction": ["derniere transaction", "dernière transaction","transaction", "opération", "operation"],
    "horaire_agence": ["horaire", "ouverture", "heure", "heures"],
    "perte_carte": ["perdu", "perdue", "volé", "volée", "carte", "vol", "perte"],
    "demande_pret": ["prêt", "pret", "emprunt", "emprunter", "emprunte"],
    "reclamation": ["reclamation", "plainte", "problème", "probleme", "réclamation"]
}
# Fonction de classification d'intention simple basée sur les mots-clés
def classify_intent(text):
    """
    Retourne l'intention la plus probable en comptant les mots-clés.
    Si aucune correspondance, retourne "autre".
    """
    # Comptage des mots-clés par intention
    # Retourne l'intention avec le plus haut score

    text_l = text.lower()
    scores = {}
    for intent, kws in INTENT_KEYWORDS.items():
        for kw in kws:
            if kw in text_l:
                scores[intent] = scores.get(intent, 0) + 1
    return max(scores, key=scores.get) if scores else "autre"

# ============================================================
#                BACKEND FACTICE (Simulation API)
# ============================================================
# Fonctions simulant des appels API pour récupérer des données bancaires
def api_get_solde(client_id):
    client = CLIENTS.get(client_id) 
    return client["solde"] if client else None


def api_get_derniere_transaction(client_id):
    client = CLIENTS.get(client_id)
    return client["derniere_transaction"] if client else None

# Simule le blocage d'une carte et retourne un ticket   
def api_block_card(client_id):
    import time
    return f"TKT{int(time.time())%100000}"

# ============================================================
#                GÉNÉRATION DE RÉPONSE (RÈGLES)
# ============================================================

def generate_response(user_message, session):
    """
    - Detecte l'intent
    - Extrait entités (amount, duration, date)
    - Pour demande de prêt : calcule la somme totale (majoration 3%) et mensualité puis affiche avant le message d'appel agent.
      Si syntaxe manquante, renvoie message de services pour que l'utilisateur relance correctement.
    """
     #Extraction des entités
    intent = classify_intent(user_message)
    entities = {} # Dictionnaire pour stocker les infos trouvées

     #On définit des fonctions qui cherchent dans le texte : montant d’argent,durée du prêt,date éventuelle 
    amt = extract_amount(user_message)
    dur = extract_duration_months(user_message)
    date = extract_date(user_message)
    
    # si les entités sont trouvés , elles sont stockés dans les variables ci-après :
    if amt:
        entities["amount"] = amt
    if dur:
        entities["duration_months"] = dur
    if date:
        entities["date"] = date

    client_id = session.get("client_id") #Récupère l’identifiant du client depuis la session

    #les revoyées par le bot selon l'intention detctée
    # SALUTATION
    if intent == "salutation":
        resp = "Bonjour ! Je peux vous aider avec le solde, les transactions, les horaires, ou le blocage de carte. Que souhaitez-vous ?"

    # SOLDE
    elif intent == "solde_compte":
        solde = api_get_solde(client_id)
        if solde is None:
            resp = "Compte introuvable ou aucun solde disponible pour ce compte invité."
        else:
            resp = f"Votre solde est de {format_amount(solde)} FCFA."

    # DERNIERE TRANSACTION
    elif intent == "derniere_transaction":
        trans = api_get_derniere_transaction(client_id)
        if trans:
            resp = trans
        else:
            resp = "Aucune transaction enregistrée pour ce compte."

    # HORAIRES
    elif intent == "horaire_agence":
        resp = f"Horaires : {AGENCE_INFO['horaires']}. Téléphone : {AGENCE_INFO['telephone']}."

    # PERTE DE CARTE
    elif intent == "perte_carte":
        if client_id == "00001":
            resp = f"Pas de carte liée à ce compte invité. Contactez le support : {AGENCE_INFO['telephone']}."
        else:
            ticket = api_block_card(client_id)
            entities["ticket"] = ticket
            resp = f"Votre carte a été bloquée. Référence : {ticket}. Contactez {AGENCE_INFO['telephone']} pour assistance."

    # DEMANDE DE PRÊT
    elif intent == "demande_pret":
        # si on a montant ET durée -> on calcule total (majoration 3%) et mensualité, on affiche ces chiffres
        if "amount" in entities and "duration_months" in entities:
            amount = entities["amount"]
            months = entities["duration_months"]
            # Exemple simple : majoration forfaitaire de 3% (illustratif)
            total = int(round(amount * 1.03))
            monthly = int(math.ceil(total / months))
            resp = (f"Votre demande de prêt de {format_amount(amount)} FCFA sur {months} mois a été reçue.\n"
                    f"Total estimé à rembourser (majoration 3%) : {format_amount(total)} FCFA.\n"
                    f"Mensualité estimée : {format_amount(monthly)} FCFA.\n"
                    "Un agent vous contactera sous peu pour finaliser la demande.")
            # on place aussi ces infos dans entities pour logging
            entities["total_estimated"] = total
            entities["monthly_estimated"] = monthly
        else:
            # message d'aide clair : l'utilisateur doit d'abord indiquer qu'il veut faire une demande puis fournir montant + durée
            resp = (f"Pour lancer une demande de prêt, précisez le montant et la durée en mois."
                    f"Formule recommandée : \"Je souhaite emprunter 250000 sur 6 mois."
            )

    # RÉCLAMATION
    elif intent == "reclamation":
        details = input("Décrivez le problème (texte libre) : ").strip()
        # Ici nous simulons la création d'un ticket
        resp = (f"Réclamation enregistrée : '{details[:80]}...' Un agent vous contactera. "
                f"Nos horaires : {AGENCE_INFO['horaires']}. Téléphone : {AGENCE_INFO['telephone']}.")
        entities["reclamation_note"] = details

    # AUTRE
    else:
        resp = ("Désolé, je n’ai pas compris. Pouvez-vous reformuler ?")

    return resp, intent, entities

# ============================================================
#                          INTERFACE CLI
# ============================================================

def run_cli():
    """Lance le chatbot en mode terminal (CLI)."""
    print("=== Chatbot Bancaire – Mode Règles ===")
    init_db()

    client_id = input("Entrez votre identifiant client : ").strip()
    if client_id not in CLIENTS:
        print("Identifiant inconnu. Utilisation du compte invité.")
        client_id = "00001"

    nom = CLIENTS[client_id]["nom"]
    print(f"Bienvenue {nom} ! Tapez 'quit' pour quitter.\n")

    session = {"client_id": client_id}

    while True:
        try:
            msg = input("Vous : ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nChatbot : Session terminée.")
            break

        if not msg:
            continue

        if msg.lower() in ("quit", "exit"):
            print("Chatbot : Merci d'avoir utilisé nos services. Au revoir.")
            break

        resp, intent, entities = generate_response(msg, session)
        print("Chatbot :", resp)

        # Log SQLite
        log_interaction(msg, resp, intent, entities)

# ========= Point d'entrée du script ============
if __name__ == "__main__":
    run_cli()

# ============================================================
#                  FONCTION POUR L'INTERFACE GRAPHIQUE
# ============================================================

def generate_response_gui(user_message, client_id):
    """
    Version adaptée pour l'interface graphique
    Utilise directement l'ID client au lieu d'une session
    """
    # Création d'une session minimaliste
    session = {"client_id": client_id}
    
    # Appel de la fonction originale
    return generate_response(user_message, session)
