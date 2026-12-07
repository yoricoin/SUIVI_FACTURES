# Protocole de Test de Transférabilité (Pair / Ami)

> **Consigne du projet** : *"Pensez à inviter un ami (en lui fournissant ces documents-là) à utiliser votre automatisation et faites une réflexion sur cette expérience."*

Ce document vous permet de mener le test en conditions réelles avec un(e) camarade **sans intervenir oralement**, puis de consigner votre retour pour la présentation.

---

## 1. Dossier à partager à votre ami(e)

Envoyez uniquement ces 5 fichiers (par WhatsApp, Drive ou GitHub) **sans lui donner d'explications verbales** :
1. `README.md`
2. `CREDENTIALS_ET_VARIABLES.md`
3. `workflow-factures-ia.json`
4. `docker-compose.yml` & `.env.example`
5. `architecture-schema.png`

---

## 2. Grille d'observation pendant son installation

Demandez à votre ami(e) de chronométrer son installation et de noter chaque friction rencontrée :

| Étape testée | Réussi seul(e) ? (Oui/Non) | Temps passé | Difficultés ou blocages rencontrés |
| :--- | :---: | :---: | :--- |
| 1. Lancer `n8n` et le Dashboard Streamlit (`streamlit run app.py`) | [ ] Oui / [ ] Non | ___ min | |
| 2. Créer le Google Sheet (onglet `Factures`, 14 colonnes) | [ ] Oui / [ ] Non | ___ min | |
| 3. Configurer les clés Groq + OpenRouter (#1/#2) | [ ] Oui / [ ] Non | ___ min | |
| 4. Configurer Google OAuth2 (Google Cloud Console) | [ ] Oui / [ ] Non | ___ min | |
| 5. Importer `workflow-factures-ia.json`, lier les IDs et activer | [ ] Oui / [ ] Non | ___ min | |
| 6. Tester 1 ticket (< 500) et 1 facture (>= 500 HITL) sur Streamlit | [ ] Oui / [ ] Non | ___ min | |

---

## 3. Réflexion sur l'expérience de transférabilité

- **Nom / Prénom du testeur** : `Alae Lahbichi`
- **Retour du testeur** : *« L'expérience en gros était bonne et fluide. »*
- **Synthèse** :
  - La documentation (`README.md`, `CREDENTIALS_ET_VARIABLES.md`, `docker-compose.yml`, `requirements.txt`) et le workflow `workflow-factures-ia.json` ont permis de reproduire et d'utiliser l'automatisation de façon fluide.
  - Les points sensibles habituels (configuration OAuth Google Sheets et format `Bearer ` dans `Header Auth`) étaient suffisamment détaillés dans le registre des credentials pour éviter tout blocage majeur.
