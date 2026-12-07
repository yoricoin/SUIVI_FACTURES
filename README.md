# Automatisation Intelligente de Factures & Reçus (`Streamlit` + `n8n` + `Groq` + `OpenRouter`)

> **Projet d'automatisation avec IA Générative** — Module Automatisation (Groupe 12)  
> Chaîne complète : **Déclencheur (Dashboard Streamlit → Webhook n8n)** → **Traitement déterministe** → **IA Générative (Groq + Fallback OpenRouter x2)** → **Validation métier & HITL** → **Intégration externe (Google Sheets)** → **Résultat (Dashboard & Graphiques)**

**Binôme & Répartition du travail (Groupe 12) :**
- **AKAJJAJ TAHA** : Architecture et orchestration du workflow `n8n` (Webhooks, validation déterministe, IA Groq + double fallback OpenRouter), intégration Google Sheets (`Suivi_Factures_IA`) et registre des credentials/variables.
- **MOHAMED RAYAN SOULEIMANI** : Développement du Dashboard Streamlit (`app.py`, conversion PDF→PNG, graphiques Plotly, jauge budget, HITL), tests des scénarios (nominal, doublon, erreur), test de transférabilité et support de présentation.

![Schéma d'architecture](./architecture-schema.png)

---

## 1. Objectif du projet

L'objectif est d'éliminer la saisie manuelle des factures et tickets de caisse. L'utilisateur dépose simplement une photo ou un **PDF** de facture sur le **Dashboard Streamlit** (`http://localhost:8501`), qui convertit automatiquement les PDF en PNG côté client (`PyMuPDF`) puis transmet l'image au **Webhook n8n** :

1. **Contrôle déterministe** du fichier (type MIME `JPG/PNG/WEBP`, taille < 10 Mo) avant tout appel IA.
2. **Extraction multimodale structurée** via **Groq Vision (`meta-llama/llama-4-scout-17b-16e-instruct`)**, avec **double bascule automatique (fallback)** vers **OpenRouter (`openrouter/free` Clé #1 et Clé #2)** en cas d'erreur ou d'épuisement de crédit.
3. **Vérifications déterministes** en JavaScript (cohérence mathématique `HT + TVA = TTC`, normalisation de date, génération d'un hash anti-doublon).
4. **Détection de doublons** dans **Google Sheets**.
5. **Validation humaine (Human-in-the-Loop / HITL)** interactive directement dans le **Dashboard Streamlit** (avec édition possible des champs) si le montant TTC ≥ 500, si la confiance IA < 80 %, ou s'il y a un écart de calcul.
6. **Enregistrement structuré** dans **Google Sheets** + mise à jour en direct des graphiques et KPIs du Dashboard.

---

## 2. Environnement technique & Dépendances

### Environnement d'exécution
- **Frontend Dashboard** : **Python 3.10+** + `streamlit`, `pandas`, `requests`, `plotly`, `pymupdf` (`requirements.txt`).
- **Orchestrateur** : `n8n` (`docker.n8n.io/n8nio/n8n:latest`, compatible n8n `v1.72+` et `v2.x`).
- **Option A (recommandée)** : **Docker Desktop / Docker Engine** (`v24+`, testé sur `v29.9.3`) avec `docker-compose.yml`.
- **Option B (sans Docker)** : **Node.js** (`v20 LTS` ou `v22 LTS`, testé sur `v22.21.0`) via `npx n8n`.
- **Système d'exploitation** : Windows 10/11, macOS ou Linux.

### Dépendances et services externes
Aucune librairie npm externe n'est à installer manuellement dans n8n : le workflow repose uniquement sur les **nœuds natifs n8n** et des API REST standard :

| Composant | Rôle | Dépendance / Version | Coût |
| :--- | :--- | :--- | :--- |
| `n8n-nodes-base.webhook` / `respondToWebhook` | Déclenchement depuis Streamlit (`facture-analyse`, `facture-valider`, `factures-liste`) | Natif n8n (`typeVersion: 2` / `1.1`) | Gratuit |
| `n8n-nodes-base.code` | Validation fichiers, encodage Base64, calculs métier | Natif n8n (`typeVersion: 2`) | Gratuit |
| `n8n-nodes-base.if` | Routage déterministe (valide, facture, doublon, HITL) | Natif n8n (`typeVersion: 2.2`) | Gratuit |
| `n8n-nodes-base.httpRequest` | Appels REST IA : Groq Vision (principal) + OpenRouter Vision (fallback) | Natif n8n (`typeVersion: 4.2`) | Gratuit (paliers Free Groq & OpenRouter) |
| `n8n-nodes-base.googleSheets` | Lecture anti-doublon et écriture comptable | Natif n8n (`typeVersion: 4.5`) | Gratuit |
| `app.py` (Streamlit) | Interface de dépôt, validation HITL interactive et graphiques Plotly | Python (`requirements.txt`) | Gratuit |

---

## 3. Schéma d'architecture & Échanges de données

```mermaid
flowchart LR
    T[1. Dashboard Streamlit<br/>Upload Photo -> Webhook] -->|Base64 + mimeType| V1[2. Code JS<br/>Validation MIME & Taille]
    V1 -->|Valide = Faux| ERR1[Réponse : Format invalide]
    V1 -->|Base64 + Prompt| AI[3. Groq Vision<br/>Llama 4 Scout JSON]
    AI -->|Erreur HTTP / Quota| FB1[3-bis. Fallback 1 OpenRouter<br/>openrouter/free Clé #1]
    FB1 -->|JSON structuré| V2
    FB1 -->|Erreur / Crédit épuisé| FB2[3-ter. Fallback 2 OpenRouter<br/>openrouter/free Clé #2]
    FB2 -->|JSON structuré| V2
    FB2 -->|Erreur HTTP| FB[Réponse : Erreur API IA]
    AI -->|JSON structuré| V2[4. Code JS<br/>HT+TVA=TTC, Hash, Score HITL]
    V2 -->|Est une facture = Faux| ERR2[Réponse : Non-facture]
    V2 -->|Hash + Champs| GS1[5. Google Sheets Read<br/>Contrôle doublon]
    GS1 -->|Doublon = Vrai| ERR3[Réponse : Doublon détecté]
    GS1 -->|Non doublon| D{6. Règle HITL ?}
    D -->|TTC >= 500 ou Confiance < 80%<br/>ou Écart calcul| HITL[7a. Réponse HITL vers Streamlit<br/>Validation & édition humaine]
    HITL -->|Approuvé -> Webhook 2| GS2[8. Google Sheets Append<br/>Enregistrement final]
    D -->|Conforme & < 500| AUTO[7b. Statut : Validé Auto] --> GS2
    GS2 -->|Confirmé| CONF[9. Dashboard : Graphiques & KPIs]
```

### Échanges de données entre étapes
1. **Déclencheur → Traitement** : fichier binaire (`binary.data`) + métadonnées Telegram (`message.chat.id`, `message.from.first_name`).
2. **Traitement → IA** : payload JSON contenant le prompt comptable, le fichier encodé en `base64`, et le `responseSchema` strict.
3. **IA → Validation métier** : objet JSON typé (`est_une_facture`, `fournisseur`, `numero_facture`, `date_facture`, `categorie`, `montant_ht`, `montant_tva`, `montant_ttc`, `devise`, `confiance`, `notes`).
4. **Validation métier → Intégrations** : données enrichies (`invoice_hash`, `anomalie_calcul`, `needsHumanApproval`, `approvalReason`, `date_traitement`).
5. **Intégrations → Résultat** : ligne enregistrée dans Google Sheets + message de synthèse envoyé dans la conversation Telegram d'origine.

---

## 4. Guide d'installation et d'utilisation

### Étape 1 — Préparer Google Sheets
1. Créez un nouveau classeur Google Sheets nommé **`Suivi_Factures_IA`**.
2. Renommez le premier onglet exactement **`Factures`**.
3. Copiez-collez ces **14 en-têtes** sur la **ligne 1** (colonnes `A1` à `N1`) :

```text
Date_Traitement | Hash | Fournisseur | Date_Facture | Numero_Facture | Categorie | Montant_HT | Montant_TVA | Montant_TTC | Devise | Confiance_IA | Statut_Validation | Anomalie_Calcul | Expediteur
```

4. Récupérez l'**ID du classeur** dans l'URL :  
   `https://docs.google.com/spreadsheets/d/<GOOGLE_SHEET_ID>/edit`

### Étape 2 — Configurer les accès externes
Consultez le fichier détaillé [CREDENTIALS_ET_VARIABLES.md](./CREDENTIALS_ET_VARIABLES.md) pour obtenir ou réutiliser :
- Les clés API gratuites **Groq** (`Groq Console`) et **OpenRouter #1 / #2** (`OpenRouter`, fallback)
- Les identifiants OAuth2 Google Sheets (`Google Cloud Console`, ou réutilisation d'un credential Google existant dans votre `n8n`)

### Étape 3 — Démarrer `n8n` et le Dashboard Streamlit

#### 1. Lancer `n8n` (Docker recommandé)
```powershell
copy .env.example .env
docker compose up -d
```
Interface `n8n` : **http://localhost:5678**

#### 2. Lancer le Dashboard Streamlit (`app.py`)
```powershell
pip install -r requirements.txt
streamlit run app.py
```
Interface Dashboard : **http://localhost:8501**

### Étape 4 — Importer et configurer le workflow
1. Dans n8n, cliquez sur **Create workflow** → **`...`** → **Import from File** → sélectionnez `workflow-factures-ia.json`.
2. Associez vos credentials dans les nœuds marqués :
   - **IA** (`3. IA Groq Vision - Extraction Facture`, `3-bis. Fallback OpenRouter Vision`, `3-ter. Fallback 2 OpenRouter (Secours)`) : sélectionnez respectivement **`Groq API Key`**, **`OpenRouter API Key`** et **`OpenRouter API Key #2 (Secours)`** (Header Auth `Authorization: Bearer <clé>`).
   - **Google Sheets** (`5.`, `8.`, `8b.`, `9.`) : sélectionnez votre credential **`Google Sheets - Comptabilité`** et remplacez `REPLACE_WITH_GOOGLE_SHEET_ID` par votre vrai ID de classeur.
3. Cliquez sur **Save**, puis activez/publiez le workflow pour que les Webhooks `/webhook/...` répondent au Dashboard Streamlit.

---

## 5. Scénarios de test à vérifier

| Cas de test | Action dans le Dashboard Streamlit | Comportement attendu |
| :--- | :--- | :--- |
| **1. Cas nominal (< 500)** | Déposer la photo d'un ticket de café/transport de 45 MAD | Extraction JSON → `Validé Auto` → ligne ajoutée dans Google Sheets → graphique mis à jour |
| **2. Cas HITL (>= 500 ou flou)** | Déposer une facture de 1 200 MAD ou une photo légèrement floue | Streamlit affiche la carte HITL éditable avec **✅ Approuver & Enregistrer / ❌ Rejeter** |
| **3. Cas Doublon** | Re-déposer exactement la même facture | Le nœud `5. Vérifier Doublon` retrouve le `Hash` → alerte *"Doublon détecté"* sans créer de 2ᵉ ligne |
| **4. Cas Document invalide** | Déposer un fichier non-image ou une photo de paysage | Rejet propre par validation déterministe (`Fichier Valide ?` ou `Est une Facture ?`) sans polluer Sheets |

---

## 6. Fichiers du dossier

- `app.py` & `requirements.txt` : Dashboard Streamlit interactif (dépôt de facture, HITL, graphiques Plotly, export CSV).
- `workflow-factures-ia.json` : Workflow n8n complet prêt à importer (33 nœuds, 3 webhooks, fallback IA à 3 niveaux, Google Sheets).
- `docker-compose.yml` & `.env.example` : Déploiement local reproductible de n8n.
- `architecture-schema.png` : Schéma visuel de l'architecture complète.
- `CREDENTIALS_ET_VARIABLES.md` : Registre complet des credentials, droits requis et procédure pas-à-pas sur une nouvelle machine.
- `TEST_TRANSFERABILITE.md` : Protocole de test pour un binôme/ami et grille d'analyse du transfert.
- `SCRIPT_VIDEO_ET_PRESENTATION.md` : Trame de présentation orale (5–10 min) et script de la vidéo (en anglais, ~5 min 30).
- `Guide - Automatisation - Rempli.docx` : Rapport complet des 7 étapes + tutoriel reproductible.
