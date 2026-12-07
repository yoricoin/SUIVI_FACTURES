import base64
import io
import os
import re
import time
from datetime import datetime

import fitz
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(
    page_title="Factures IA — Dashboard n8n",
    page_icon="🧾",
    layout="wide",
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_CSV = os.path.join(BASE_DIR, "factures_cache.csv")
ARCHIVES_DIR = os.path.join(BASE_DIR, "archives_factures")
SCHEMA_IMG = os.path.join(BASE_DIR, "architecture-schema.png")

COLUMNS = [
    "Date_Traitement",
    "Hash",
    "Fournisseur",
    "Date_Facture",
    "Numero_Facture",
    "Categorie",
    "Montant_HT",
    "Montant_TVA",
    "Montant_TTC",
    "Devise",
    "Confiance_IA",
    "Statut_Validation",
    "Anomalie_Calcul",
    "Expediteur",
]


def pdf_to_png_bytes(pdf_bytes: bytes, max_pages: int = 2) -> tuple[bytes, int]:
    """Convertit les premières pages d'un PDF en image PNG nette pour l'IA Vision."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = len(doc)
    pages_to_render = min(total_pages, max_pages)
    if pages_to_render == 0:
        raise ValueError("Le PDF ne contient aucune page.")

    if pages_to_render == 1:
        pix = doc[0].get_pixmap(dpi=180)
        return pix.tobytes("png"), total_pages

    from PIL import Image
    imgs = []
    for i in range(pages_to_render):
        pix = doc[i].get_pixmap(dpi=160)
        imgs.append(Image.open(io.BytesIO(pix.tobytes("png"))))
    width = max(im.width for im in imgs)
    height = sum(im.height for im in imgs)
    combined = Image.new("RGB", (width, height), (255, 255, 255))
    y_offset = 0
    for im in imgs:
        combined.paste(im, (0, y_offset))
        y_offset += im.height
    out = io.BytesIO()
    combined.save(out, format="PNG")
    return out.getvalue(), total_pages


def load_local_df() -> pd.DataFrame:
    if os.path.exists(LOCAL_CSV):
        try:
            df = pd.read_csv(LOCAL_CSV)
            for col in COLUMNS:
                if col not in df.columns:
                    df[col] = ""
            return df[COLUMNS]
        except Exception:
            pass
    return pd.DataFrame(columns=COLUMNS)


def save_invoice_local(inv: dict) -> None:
    df = load_local_df()
    row = {
        "Date_Traitement": inv.get("date_traitement", datetime.now().isoformat()),
        "Hash": inv.get("invoice_hash", ""),
        "Fournisseur": inv.get("fournisseur", ""),
        "Date_Facture": inv.get("date_facture", ""),
        "Numero_Facture": inv.get("numero_facture", ""),
        "Categorie": inv.get("categorie", "Autre"),
        "Montant_HT": float(inv.get("montant_ht", 0) or 0),
        "Montant_TVA": float(inv.get("montant_tva", 0) or 0),
        "Montant_TTC": float(inv.get("montant_ttc", 0) or 0),
        "Devise": inv.get("devise", "MAD"),
        "Confiance_IA": float(inv.get("confiance", 0) or 0),
        "Statut_Validation": inv.get("statut_validation", "Validé Auto"),
        "Anomalie_Calcul": inv.get("anomalie_calcul", "Non"),
        "Expediteur": inv.get("senderName", "Dashboard"),
    }
    if row["Hash"] and not df.empty and (df["Hash"] == row["Hash"]).any():
        return
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    df.to_csv(LOCAL_CSV, index=False, encoding="utf-8")


def archive_receipt_image(raw_bytes: bytes, inv: dict) -> str:
    os.makedirs(ARCHIVES_DIR, exist_ok=True)
    date_str = str(inv.get("date_facture", datetime.now().strftime("%Y-%m-%d")))
    vendor = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(inv.get("fournisseur", "facture"))).strip("_")[:25] or "facture"
    ttc = str(inv.get("montant_ttc", 0)).replace(".", "_")
    devise = str(inv.get("devise", "MAD"))
    fname = f"{date_str}_{vendor}_{ttc}{devise}.png"
    fpath = os.path.join(ARCHIVES_DIR, fname)
    with open(fpath, "wb") as f:
        f.write(raw_bytes)
    return fname


def webhook_url(base_url: str, mode: str, path: str) -> str:
    prefix = "webhook" if mode == "Production (/webhook)" else "webhook-test"
    return f"{base_url.rstrip('/')}/{prefix}/{path.lstrip('/')}"


def sync_from_n8n(base_url: str, mode: str) -> tuple[pd.DataFrame, str]:
    url = webhook_url(base_url, mode, "factures-liste")
    try:
        resp = requests.get(url, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            rows = data.get("rows", []) if isinstance(data, dict) else data
            if isinstance(rows, list) and len(rows) > 0:
                df = pd.DataFrame(rows)
                for col in COLUMNS:
                    if col not in df.columns:
                        df[col] = ""
                df = df[COLUMNS]
                df.to_csv(LOCAL_CSV, index=False, encoding="utf-8")
                return df, "Google Sheets (via n8n)"
            return load_local_df(), "Cache local (Google Sheets vide ou non synchronisé)"
        return load_local_df(), f"Cache local (HTTP {resp.status_code} depuis n8n)"
    except Exception:
        return load_local_df(), "Cache local (n8n non joignable sur cet endpoint)"


def run_invoice_pipeline(raw_bytes: bytes, send_name: str, mime: str, n8n_base: str, n8n_mode: str, sender_name: str, strict_hitl: bool) -> dict:
    """Envoie la facture à n8n, mesure le temps, et enregistre automatiquement sauf doublon ou mode HITL strict."""
    t0 = time.perf_counter()
    payload = {
        "fileName": send_name,
        "mimeType": mime,
        "fileSizeBytes": len(raw_bytes),
        "base64Data": base64.b64encode(raw_bytes).decode("utf-8"),
        "senderName": sender_name,
    }
    url = webhook_url(n8n_base, n8n_mode, "facture-analyse")
    resp = requests.post(url, json=payload, timeout=60)
    if resp.status_code >= 400:
        return {
            "status": "http_error",
            "message": f"Erreur HTTP {resp.status_code} depuis n8n : {resp.text[:350]}",
            "elapsed": round(time.perf_counter() - t0, 2),
        }

    result = resp.json()
    if isinstance(result, list) and result:
        result = result[0]

    status = result.get("status", "")
    inv = result.get("invoice", {})

    # Si enregistrement 100% automatique activé (par défaut) et non doublon :
    # on enregistre automatiquement même si n8n a levé hitl_required
    if status == "hitl_required" and not strict_hitl:
        auto_inv = {
            **inv,
            "statut_validation": "Validé Auto",
        }
        val_url = webhook_url(n8n_base, n8n_mode, "facture-valider")
        r2 = requests.post(val_url, json=auto_inv, timeout=20)
        if r2.status_code < 400:
            save_invoice_local(auto_inv)
            archive_name = archive_receipt_image(raw_bytes, auto_inv)
            return {
                "status": "saved",
                "invoice": auto_inv,
                "archive": archive_name,
                "elapsed": round(time.perf_counter() - t0, 2),
            }
        return {
            "status": "http_error",
            "message": f"Erreur enregistrement automatique Google Sheets (HTTP {r2.status_code}) : {r2.text[:300]}",
            "elapsed": round(time.perf_counter() - t0, 2),
        }

    if status == "saved" and inv:
        save_invoice_local(inv)
        archive_name = archive_receipt_image(raw_bytes, inv)
        result["archive"] = archive_name

    result["elapsed"] = round(time.perf_counter() - t0, 2)
    return result


# --- SIDEBAR ---
with st.sidebar:
    st.title("⚙️ Configuration")
    n8n_base = st.text_input("URL serveur n8n", value="http://localhost:5678")
    n8n_mode = st.radio(
        "Mode Webhook",
        ["Production (/webhook)", "Test (/webhook-test)"],
        help="Production si le workflow est actif dans n8n ; Test si vous utilisez 'Execute workflow'.",
    )
    sender_name = st.text_input("Nom de l'opérateur", value="Étudiant")

    st.divider()
    strict_hitl = st.toggle(
        "Contrôle humain HITL (si montant ≥ 500 ou doute)",
        value=True,
        help="Activé = les tickets < 500 partent en auto, les factures ≥ 500 ou douteuses demandent 'Approuver & Enregistrer'. Désactivé = 100 % auto pour toutes les factures.",
    )
    monthly_budget = st.number_input("Plafond budget mensuel (MAD)", min_value=100.0, value=3000.0, step=100.0)

    if st.button("🔌 Tester connexion n8n", use_container_width=True):
        try:
            r = requests.get(n8n_base.rstrip("/"), timeout=4)
            if r.status_code < 400:
                st.success("n8n accessible sur " + n8n_base)
            else:
                st.warning(f"Réponse HTTP {r.status_code}")
        except Exception as exc:
            st.error(f"Impossible de joindre n8n : {exc}")

# --- HEADER ---
st.title("🧾 Automatisation Intelligente de Factures")
st.caption(
    "Dépôt automatique (**Image ou PDF**) → **n8n** → **Groq Vision** (Fallback **OpenRouter x2**) → **Anti-doublon & Enregistrement Google Sheets**"
)

tab1, tab2, tab3 = st.tabs([
    "📤 Déposer une Facture (Auto)",
    "📊 Dashboard & Google Sheets",
    "🏗️ Architecture du Projet",
])

# === TAB 1: AUTO UPLOAD & SCAN ===
with tab1:
    col_left, col_right = st.columns([1, 1.2], gap="large")

    with col_left:
        st.subheader("1. Déposer votre facture (Scan & Excel automatiques)")
        uploaded = st.file_uploader(
            "Glissez-déposez une facture (JPG, PNG, WEBP, PDF — max 10 Mo)",
            type=["jpg", "jpeg", "png", "webp", "pdf"],
        )

        if uploaded is None:
            st.session_state.pop("processed_file_key", None)
        else:
            raw_bytes = uploaded.getvalue()
            mime = uploaded.type or "image/jpeg"
            send_name = uploaded.name

            if mime == "application/pdf" or uploaded.name.lower().endswith(".pdf"):
                try:
                    raw_bytes, total_pages = pdf_to_png_bytes(raw_bytes)
                    mime = "image/png"
                    send_name = os.path.splitext(uploaded.name)[0] + ".png"
                    st.caption(f"📄 PDF converti automatiquement en PNG ({total_pages} page(s))")
                except Exception as exc:
                    st.error(f"Impossible de lire ce PDF : {exc}")
                    raw_bytes = None

            if raw_bytes is not None:
                st.image(raw_bytes, caption=f"{send_name} ({round(len(raw_bytes) / 1024)} Ko)", use_container_width=True)
                file_key = f"{uploaded.name}_{uploaded.size}"

                rescan = st.button("🔄 Re-scanner ce fichier (tester doublon)", use_container_width=True)
                if st.session_state.get("processed_file_key") != file_key or rescan:
                    st.session_state["processed_file_key"] = file_key
                    with st.spinner("⚡ Scan IA automatique + vérification doublon + enregistrement Google Sheets..."):
                        try:
                            res_data = run_invoice_pipeline(
                                raw_bytes=raw_bytes,
                                send_name=send_name,
                                mime=mime,
                                n8n_base=n8n_base,
                                n8n_mode=n8n_mode,
                                sender_name=sender_name,
                                strict_hitl=strict_hitl,
                            )
                            st.session_state["last_result"] = res_data
                            st.session_state["last_raw_bytes"] = raw_bytes
                        except Exception as exc:
                            st.session_state["last_result"] = {
                                "status": "http_error",
                                "message": f"Erreur de communication avec n8n : {exc}",
                            }

    with col_right:
        st.subheader("2. Résultat instantané")
        res = st.session_state.get("last_result")

        if not res:
            st.info("Déposez une facture à gauche : elle est **scannée et enregistrée automatiquement dans Google Sheets** (sauf en cas de doublon).")
        else:
            status = res.get("status", "")
            inv = res.get("invoice", {})
            elapsed = res.get("elapsed")

            if elapsed is not None:
                st.caption(f"⏱️ Temps mesuré : **{elapsed} s** (vs ~240 s en saisie manuelle) • Modèle : `{inv.get('modelUsed', 'Groq / OpenRouter')}`")

            if status == "http_error":
                st.error(res.get("message", "Erreur inconnue"))
            elif status == "invalid_file":
                st.error(f"❌ Fichier rejeté (validation déterministe) : {res.get('message')}")
            elif status == "ai_error":
                st.error(f"⚠️ Erreur API IA (Groq + OpenRouter) : {res.get('message')}")
            elif status == "not_invoice":
                st.warning(f"ℹ️ {res.get('message', 'Ce document ne semble pas être une facture.')}")
            elif status == "duplicate":
                st.error(
                    f"🔁 **Redondance / Doublon détecté ! Enregistrement bloqué.**\n\n"
                    f"Cette facture figure déjà dans Google Sheets :\n"
                    f"- Fournisseur : **{inv.get('fournisseur')}**\n"
                    f"- Date : **{inv.get('date_facture')}**\n"
                    f"- Montant TTC : **{inv.get('montant_ttc')} {inv.get('devise')}**\n"
                    f"- Clé Hash : `{inv.get('invoice_hash')}`"
                )
            elif status in ("saved", "saved_hitl"):
                st.success("✅ **Facture scannée et enregistrée automatiquement dans Google Sheets !**")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Fournisseur", inv.get("fournisseur", "-"))
                m2.metric("Montant TTC", f"{inv.get('montant_ttc', 0)} {inv.get('devise', '')}")
                m3.metric("Catégorie", inv.get("categorie", "-"))
                m4.metric("Confiance IA", f"{round(float(inv.get('confiance', 0)) * 100)} %")
                if res.get("archive"):
                    st.caption(f"📁 Justificatif archivé localement : `archives_factures/{res['archive']}`")
                with st.expander("Voir les détails JSON extraits"):
                    st.json(inv)
            elif status == "hitl_required":
                st.warning(
                    f"🛂 **Mode HITL strict activé — Validation requise**\n\n"
                    f"Motif : **{inv.get('approvalReason', 'Contrôle manuel requis')}**"
                )
                with st.form("hitl_approval_form"):
                    c1, c2 = st.columns(2)
                    fournisseur_ed = c1.text_input("Fournisseur", value=str(inv.get("fournisseur", "")))
                    date_ed = c2.text_input("Date (YYYY-MM-DD)", value=str(inv.get("date_facture", "")))
                    num_ed = c1.text_input("N° Facture", value=str(inv.get("numero_facture", "")))
                    cat_list = ["Alimentation", "Transport", "Matériel", "Services", "Logement", "Santé", "Autre"]
                    cur_cat = inv.get("categorie", "Autre")
                    cat_idx = cat_list.index(cur_cat) if cur_cat in cat_list else 6
                    cat_ed = c2.selectbox("Catégorie", cat_list, index=cat_idx)

                    c3, c4, c5 = st.columns(3)
                    ht_ed = c3.number_input("Montant HT", value=float(inv.get("montant_ht", 0) or 0), step=1.0)
                    tva_ed = c4.number_input("Montant TVA", value=float(inv.get("montant_tva", 0) or 0), step=1.0)
                    ttc_ed = c5.number_input("Montant TTC", value=float(inv.get("montant_ttc", 0) or 0), step=1.0)

                    b1, b2 = st.columns(2)
                    approve_btn = b1.form_submit_button("✅ Approuver & Enregistrer", type="primary", use_container_width=True)
                    reject_btn = b2.form_submit_button("❌ Rejeter", use_container_width=True)

                if approve_btn:
                    approved_inv = {
                        **inv,
                        "fournisseur": fournisseur_ed,
                        "date_facture": date_ed,
                        "numero_facture": num_ed,
                        "categorie": cat_ed,
                        "montant_ht": ht_ed,
                        "montant_tva": tva_ed,
                        "montant_ttc": ttc_ed,
                        "statut_validation": "Approuvé (HITL)",
                    }
                    val_url = webhook_url(n8n_base, n8n_mode, "facture-valider")
                    try:
                        r2 = requests.post(val_url, json=approved_inv, timeout=20)
                        if r2.status_code < 400:
                            save_invoice_local(approved_inv)
                            if st.session_state.get("last_raw_bytes"):
                                archive_receipt_image(st.session_state["last_raw_bytes"], approved_inv)
                            st.session_state["last_result"] = {"status": "saved_hitl", "invoice": approved_inv}
                            st.rerun()
                        else:
                            st.error(f"Erreur enregistrement HITL (HTTP {r2.status_code}) : {r2.text[:300]}")
                    except Exception as exc:
                        st.error(f"Erreur réseau HITL : {exc}")

                if reject_btn:
                    st.session_state["last_result"] = {"status": "rejected_hitl", "invoice": inv}
                    st.rerun()
            elif status == "rejected_hitl":
                st.info("❌ Facture rejetée manuellement — aucune ligne ajoutée dans Google Sheets.")
            else:
                st.write(res)

# === TAB 2: DASHBOARD & ANALYTICS ===
with tab2:
    top_l, top_r = st.columns([3, 1])
    with top_r:
        if st.button("🔄 Rafraîchir depuis Google Sheets", use_container_width=True):
            df_sync, src_msg = sync_from_n8n(n8n_base, n8n_mode)
            st.session_state["df_cache"] = df_sync
            st.session_state["df_source"] = src_msg

    # Toujours recharger le cache local à jour si pas de sync explicite récente
    if "df_source" not in st.session_state or st.session_state["df_source"] == "Cache local":
        st.session_state["df_cache"] = load_local_df()
        st.session_state["df_source"] = "Cache local"

    df = st.session_state["df_cache"]
    st.caption(f"Source affichée : **{st.session_state.get('df_source', 'Cache local')}**")

    if df.empty:
        st.info(
            "Aucune facture enregistrée pour l'instant. Déposez une facture dans l'onglet **📤 Déposer une Facture** "
            "ou cliquez sur **Rafraîchir depuis Google Sheets**."
        )
    else:
        for num_col in ["Montant_HT", "Montant_TVA", "Montant_TTC", "Confiance_IA"]:
            df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0.0)

        total_ttc = float(df["Montant_TTC"].sum())
        total_tva = float(df["Montant_TVA"].sum())
        nb_factures = len(df)
        temps_economise_min = nb_factures * 4  # ~4 min manuelles économisées par facture

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total TTC", f"{total_ttc:,.2f}")
        k2.metric("Total TVA", f"{total_tva:,.2f}")
        k3.metric("Factures enregistrées", nb_factures)
        k4.metric("Temps économisé (est.)", f"~{temps_economise_min} min")

        # Jauge Budget Mensuel
        ratio = min(total_ttc / monthly_budget, 1.0) if monthly_budget > 0 else 0.0
        pct = round((total_ttc / monthly_budget) * 100, 1) if monthly_budget > 0 else 0.0
        st.progress(ratio, text=f"Consommation du budget ({pct}% de {monthly_budget:,.0f})")
        if pct >= 100:
            st.error(f"🚨 Plafond budgétaire dépassé ({total_ttc:,.2f} / {monthly_budget:,.0f}) !")
        elif pct >= 80:
            st.warning(f"⚠️ Attention : {pct}% du budget mensuel atteint.")

        g1, g2 = st.columns(2)
        with g1:
            cat_df = df.groupby("Categorie", as_index=False)["Montant_TTC"].sum()
            fig_cat = px.pie(cat_df, names="Categorie", values="Montant_TTC", title="Répartition TTC par Catégorie", hole=0.4)
            st.plotly_chart(fig_cat, use_container_width=True)
        with g2:
            sup_df = df.groupby("Fournisseur", as_index=False)["Montant_TTC"].sum().sort_values("Montant_TTC", ascending=False).head(8)
            fig_sup = px.bar(sup_df, x="Fournisseur", y="Montant_TTC", title="Top Fournisseurs (TTC)", color="Montant_TTC")
            st.plotly_chart(fig_sup, use_container_width=True)

        st.subheader("Historique des factures")
        f_cat = st.multiselect("Filtrer par catégorie", sorted(df["Categorie"].dropna().unique().tolist()))
        view_df = df[df["Categorie"].isin(f_cat)] if f_cat else df
        st.dataframe(view_df, use_container_width=True, hide_index=True)

        csv_bytes = view_df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Télécharger l'historique CSV", data=csv_bytes, file_name="factures_export.csv", mime="text/csv")

# === TAB 3: ARCHITECTURE ===
with tab3:
    st.subheader("Chaîne d'automatisation complète")
    if os.path.exists(SCHEMA_IMG):
        st.image(SCHEMA_IMG, use_container_width=True)
    st.markdown(
        """
        1. **Déclencheur automatique** : Dès qu'une image ou un PDF est déposé sur Streamlit (`PDF → PNG` auto via PyMuPDF), il est envoyé au Webhook `n8n` (`/webhook/facture-analyse`).
        2. **Traitement déterministe** : Validation stricte du format (`JPG/PNG/WEBP`) et de la taille (`< 10 Mo`) avant d'appeler l'IA.
        3. **IA Générative + Fallback 3 niveaux** : Groq Vision (`Llama 4 Scout`) → Fallback OpenRouter #1 → Fallback OpenRouter #2 (`openrouter/free`).
        4. **Anti-doublon & Enregistrement** : Vérification `HT + TVA = TTC`, hash anti-redondance dans **Google Sheets**. Si ce n'est pas un doublon, la facture est enregistrée automatiquement sur Google Sheets et archivée localement.
        """
    )
