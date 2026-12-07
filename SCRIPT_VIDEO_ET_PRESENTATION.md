# Guide de Présentation Orale (5–10 min) & Script Vidéo (5 min 30)

---

## Partie A — Trame de Présentation Orale en Classe (7–8 minutes, en français)

| Temps | Séquence | Contenu clé à dire + support à afficher |
| :---: | :--- | :--- |
| **0:00 – 1:00** | **1. Problème & Avant** | Saisir des factures et tickets de caisse manuellement prend 3–5 min par document, génère des erreurs de calcul et des doublons. |
| **1:00 – 2:30** | **2. Architecture** | Afficher `architecture-schema.png` : chaîne `Dashboard Streamlit → Webhook n8n` → `Validation déterministe (MIME/taille)` → `Groq + Fallback OpenRouter x2` → `Règles métier (HT+TVA=TTC, Hash)` → `Google Sheets` + `HITL`. Insister sur *"On n'utilise pas l'IA partout"*. |
| **2:30 – 4:30** | **3. Démo Live (ou vidéo)** | Montrer le Dashboard Streamlit (`localhost:8501`) + n8n + Google Sheets : (1) ticket < 500 auto-validé, (2) facture >= 500 déclenchant la carte **Approuver / Rejeter (HITL)** dans Streamlit, (3) rejet d'un doublon + graphiques Plotly. |
| **4:30 – 5:30** | **4. Environnement & Credentials** | Expliquer Docker/n8n + Streamlit (`app.py`), les credentials (`Header Auth Groq`, `Header Auth OpenRouter x2`, `Google Sheets OAuth2`) et les prérequis. |
| **5:30 – 6:30** | **5. Bilan Avant/Après & Limites** | Temps divisé par ~25 (4 min → 7s), gestion des erreurs (`Fallback HTTP`, `Non-facture`), limites (image très floue, quota API). |
| **6:30 – 7:30** | **6. Transfert & Retour d'expérience** | Scénario d'adaptation (notes de frais PME / ERP Odoo) + retour réel sur le **test de transférabilité** réalisé avec votre ami(e). |

---

## Partie B — Script de la Vidéo de Démonstration (en anglais, ~5 min 30)

> La professeure recommande dans le guide (Étape 5B) d'enregistrer la vidéo en **anglais** en suivant exactement ces 6 blocs, en **expliquant le mécanisme** (pas seulement un enregistrement silencieux d'écran).

### [0:00 – 0:30] 1. Problem
> *"Hi! Today I'm presenting an n8n + Generative AI automation that solves a super repetitive everyday problem: manually extracting and logging receipts and invoices into a spreadsheet. Whether you're a student tracking expenses or a small business handling supplier bills, receipts come in all shapes—crumpled thermal paper, PDFs, different languages—and typing them one by one is slow and error-prone."*

### [0:30 – 1:00] 2. Before (Manual Process)
> *"Before this automation, processing one receipt took 3 to 5 minutes: you had to open the photo, read the vendor, date, tax, and total, check the math with a calculator, verify in Google Sheets that you hadn't already logged it, and manually type 14 columns. Across 30 invoices, that's nearly 2 hours of repetitive work."*

### [1:00 – 2:00] 3. Solution (Mechanism & Architecture)
> *"Here is how our n8n + Streamlit system solves this—and notice we do not use AI everywhere. First, a user uploads a receipt photo on our Streamlit Dashboard, which triggers an n8n Webhook. Second, a deterministic JavaScript Code node checks the MIME type (JPG/PNG/WEBP) and file size under 10 MB before touching any AI API. Third, Groq Vision (Llama 4 Scout)—backed by a 2-tier OpenRouter Vision fallback—extracts the data using strict JSON mode and low temperature (0.1). Fourth, deterministic code validates that `HT + TVA = TTC`, creates a unique deduplication hash, and checks Google Sheets. Finally, if the amount is 500 or higher, AI confidence is below 80%, or there's a math mismatch, n8n returns `hitl_required` so the human can review, edit, and click Approve or Reject in the Streamlit Dashboard before saving to Google Sheets."*

### [2:00 – 3:00] 4. Demonstration (Live Execution)
> *"Let's test it live. First, I upload a normal 45 MAD coffee receipt on Streamlit. Within a few seconds, Groq extracts it, deterministic checks pass, and it's automatically saved into Google Sheets and plotted on our dashboard. Now let's upload a 1,450 MAD equipment invoice. Because it crosses our 500 threshold, n8n returns a Human-in-the-Loop review card directly in Streamlit. Once I verify and click Approve & Save, the row is written to Google Sheets with status 'Approved (HITL)'."*

### [3:00 – 4:00] 5. Result & Benefit
> *"Here is the Google Sheet: clean, structured columns, automatic categorization, and a unique hash. If I try to send the exact same invoice again, the workflow detects the hash in Google Sheets and blocks the duplicate immediately. Overall, processing time drops from ~4 minutes to under 8 seconds per invoice with zero typing errors."*

### [4:00 – 5:00] 6. Limitations & Error Handling
> *"Of course, the system has limitations. If someone sends a very blurry photo, a non-image file like a raw PDF, or a non-invoice image, our validation rejects it or triggers human review—let's show sending a non-invoice text/photo, which gets cleanly rejected without polluting the sheet. Also, the workflow depends on Groq API availability and free-tier rate limits, which is why we added a dedicated error-fallback branch that notifies the user safely instead of silently failing. Thank you!"*
