# Registre des Credentials & Variables d'Environnement

Ce document recense l'ensemble des services externes, identifiants, permissions et variables nécessaires pour déployer l'automatisation **sur une nouvelle machine** sans blocage.

---

## 1. Tableau récapitulatif des Credentials

| # | Service utilisé | Nom du Credential dans n8n | Type d'identifiant n8n | Droits / Scopes requis | Où l'obtenir |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | **Groq API (Llama 4 Scout Vision)** | `Groq API Key` | `Header Auth` (`httpHeaderAuth`) — Header `Authorization` | Appel `openai/v1/chat/completions` sur `meta-llama/llama-4-scout-17b-16e-instruct` (palier gratuit, \$0) | [Groq Console](https://console.groq.com/keys) |
| 2 | **OpenRouter API #1 (Fallback 1)** | `OpenRouter API Key` | `Header Auth` (`httpHeaderAuth`) — Header `Authorization` | Appel `api/v1/chat/completions` sur `openrouter/free` (routage automatique gratuit vers modèle Vision) | [OpenRouter Keys](https://openrouter.ai/keys) |
| 3 | **OpenRouter API #2 (Fallback 2 / Secours)** | `OpenRouter API Key #2 (Secours)` | `Header Auth` (`httpHeaderAuth`) — Header `Authorization` | Clé de secours OpenRouter (`openrouter/free` ou modèle Qwen Vision) si Groq et la clé #1 manquent de crédit/quota | [OpenRouter Keys](https://openrouter.ai/keys) |
| 4 | **Google Sheets API** | `Google Sheets - Comptabilité` | `Google Sheets OAuth2 API` (`googleSheetsOAuth2Api`) | Scope `https://www.googleapis.com/auth/spreadsheets` + `drive.readonly` (lecture/écriture sur le classeur cible) | [Google Cloud Console](https://console.cloud.google.com/) |

---

## 2. Variables de configuration et paramètres du workflow

| Variable / Paramètre | Emplacement | Exemple / Valeur par défaut | Rôle |
| :--- | :--- | :--- | :--- |
| `GENERIC_TIMEZONE` | `.env` / `docker-compose.yml` | `Africa/Casablanca` | Fuseau horaire des horodatages |
| `N8N_HOST` / `N8N_PORT` | `.env` / `docker-compose.yml` | `localhost` / `5678` | Adresse locale de l'interface n8n |
| `WEBHOOK_URL` | `.env` / `docker-compose.yml` | `http://localhost:5678/` | URL de callback OAuth2 et `sendAndWait` |
| `N8N_RUNNERS_ENABLED` | `docker-compose.yml` | `true` | Exécution isolée des nœuds Code JS |
| `GOOGLE_SHEET_ID` | Nœuds `5.` et `8.` (`documentId`) | `1AbC...xyz` (ID dans l'URL du Sheet) | Classeur Google Sheets cible |
| `SEUIL_MONTANT` | Nœud `4. Validation Métier & Calculs` | `500` | Seuil TTC à partir duquel la validation humaine (HITL) est obligatoire |

> **Sécurité** : Aucune clé API ni token ne doit être écrit en dur dans le fichier `workflow-factures-ia.json`. Tous les secrets restent chiffrés dans la base interne de n8n (`n8n_data`).

---

## 3. Procédure pas-à-pas pour recréer les connexions sur une nouvelle machine

### Connexion 1 — Vérifier si vous avez déjà Google Sheets dans `n8n`
*(Astuce rapide : si vous avez déjà d'autres workflows utilisant Google dans votre `n8n`, ouvrez l'onglet **Credentials** et vérifiez s'il existe déjà un credential `Google Sheets OAuth2 API` réutilisable.)*

---

### Connexion 2 — Clé API Groq (`Groq API Key`) — *~2 minutes*
1. Connectez-vous à **[Groq Console](https://console.groq.com/keys)** et créez une API Key (format `gsk_...`).
2. Dans **n8n** → **Credentials** → **Add Credential** → cherchez **`Header Auth`**.
3. Remplissez exactement :
   - **Name** : `Authorization`
   - **Value** : `Bearer <votre_clé_API_Groq>` *(n'oubliez pas le préfixe `Bearer ` suivi d'un espace !)*
4. Renommez le credential en **`Groq API Key`** → **Save**.

### Connexion 2-bis — Clé API OpenRouter (`OpenRouter API Key`, Fallback) — *~2 minutes*
1. Connectez-vous à **[OpenRouter Keys](https://openrouter.ai/keys)** et créez une API Key (format `sk-or-v1-...`).
2. Dans **n8n** → **Credentials** → **Add Credential** → **`Header Auth`**.
3. Remplissez exactement :
   - **Name** : `Authorization`
   - **Value** : `Bearer <votre_clé_API_OpenRouter>` *(avec `Bearer ` suivi d'un espace !)*
4. Renommez le credential en **`OpenRouter API Key`** → **Save**.

> **Pourquoi `Header Auth` ?**  
> Passer les jetons Bearer dans l'en-tête HTTP `Authorization` garde vos clés chiffrées dans la base n8n, hors du fichier JSON exporté.

---

### Connexion 3 — Google Sheets OAuth2 (`Google Sheets - Comptabilité`) — *~5 minutes*
1. Allez sur **[Google Cloud Console](https://console.cloud.google.com/)** et créez un nouveau projet (ex. `n8n-factures-ia`).
2. Dans **APIs & Services → Library**, recherchez et activez :
   - **Google Sheets API**
   - **Google Drive API** *(nécessaire pour lister les classeurs dans n8n)*
3. Dans **Google Auth Platform / OAuth consent screen** :
   - Type : **External**.
   - Remplissez le nom de l'application et votre email.
   - Dans **Test users (Utilisateurs tests)**, cliquez sur **+ ADD USERS** et ajoutez **votre adresse Gmail** *(indispensable tant que l'app est en mode Test !)*.
4. Dans **Clients / Credentials → Create Credentials → OAuth client ID** :
   - Application type : **Web application**.
   - Authorized redirect URIs : ajoutez exactement  
     `http://localhost:5678/rest/oauth2-credential/callback`
5. Copiez le **Client ID** et le **Client Secret**.
6. Dans **n8n** → **Credentials** → **Add Credential** → **`Google Sheets OAuth2 API`** :
   - Collez le **Client ID** et le **Client Secret**.
   - Cliquez sur **Sign in with Google** → autorisez l'accès avec votre compte Gmail test → **Save**.

---

## 4. Vérification rapide avant démonstration
- [ ] Les 4 credentials (`Groq API Key`, `OpenRouter API Key`, `OpenRouter API Key #2 (Secours)`, `Google Sheets - Comptabilité`) apparaissent en vert (`Connected`) dans n8n.
- [ ] L'onglet du Google Sheet s'appelle exactement `Factures` avec les 14 colonnes de la ligne 1.
- [ ] Le workflow `workflow-factures-ia.json` est bien sur **Active / Published** (ou testé via `/webhook-test`) et le Dashboard Streamlit tourne sur `http://localhost:8501`.
