"""Contrôles de cohérence métier (totaux, TVA, dates, identifiants) en Python pur, sur CII ou UBL.

Ces contrôles complètent les schematrons : ils vérifient notamment quantité x prix = montant de ligne,
la clé de TVA française, le SIREN/SIRET (Luhn), l'IBAN (modulo 97) et la logique des dates.
Chaque anomalie : (code, gravite, champ, cause, correction, equiv) ; equiv = règles officielles équivalentes
(l'anomalie est ignorée si l'une d'elles a déjà été signalée).
"""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

CENT = Decimal("0.01")


def _ln(e):
    t = e.tag
    return t.split("}")[-1] if isinstance(t, str) else ""


def _enfants(e, nom):
    return [c for c in e if _ln(c) == nom]


def _desc(e, *chemin):
    """Descendants en suivant un chemin de noms locaux ; retourne la liste des éléments trouvés."""
    cur = [e]
    for n in chemin:
        cur = [c for x in cur for c in _enfants(x, n)]
    return cur


def _txt(e, *chemin):
    r = _desc(e, *chemin)
    return (r[0].text or "").strip() if r else None


def _dec(s):
    try:
        return Decimal(s.strip()) if s is not None else None
    except (InvalidOperation, AttributeError):
        return None


def _date(s, fmt=None):
    if not s:
        return None
    s = s.strip()
    for f in (("%Y%m%d",) if fmt == "102" else ()) + ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def normaliser(racine, famille):
    """Retourne un dict normalisé de la facture."""
    f = {"famille": famille, "lignes": [], "ventilation": [], "totaux": {}, "devises": set(), "iban": [], "remise_charge_doc": False,
         "vendeur": {}, "acheteur": {}, "alertes_syntaxe": []}
    if famille == "CII":
        doc = _desc(racine, "ExchangedDocument")
        f["type"] = _txt(doc[0], "TypeCode") if doc else None
        dt = _desc(doc[0], "IssueDateTime", "DateTimeString") if doc else []
        f["emission_brut"] = (dt[0].text or "").strip() if dt else None
        f["emission"] = _date(f["emission_brut"], dt[0].get("format") if dt else None)
        tr = _desc(racine, "SupplyChainTradeTransaction")
        tr = tr[0] if tr else racine
        ag = (_desc(tr, "ApplicableHeaderTradeAgreement") or [tr])[0]
        st = (_desc(tr, "ApplicableHeaderTradeSettlement") or [tr])[0]
        for cle, nom in (("vendeur", "SellerTradeParty"), ("acheteur", "BuyerTradeParty")):
            p = (_desc(ag, nom) or [None])[0]
            if p is None:
                continue
            d = f[cle]
            d["nom"] = _txt(p, "Name")
            d["id_legal"] = _txt(p, "SpecifiedLegalOrganization", "ID")
            lo = _desc(p, "SpecifiedLegalOrganization", "ID")
            d["schema_legal"] = lo[0].get("schemeID") if lo else None
            for tx in _desc(p, "SpecifiedTaxRegistration", "ID"):
                if (tx.get("schemeID") or "VA") == "VA":
                    d["tva"] = (tx.text or "").strip()
            d["pays"] = _txt(p, "PostalTradeAddress", "CountryID")
        f["devise"] = _txt(st, "InvoiceCurrencyCode")
        ech = _desc(st, "SpecifiedTradePaymentTerms", "DueDateDateTime", "DateTimeString")
        f["echeance_brut"] = (ech[0].text or "").strip() if ech else None
        f["echeance"] = _date(f["echeance_brut"], ech[0].get("format") if ech else None)
        for i in _desc(st, "SpecifiedTradeSettlementPaymentMeans", "PayeePartyCreditorFinancialAccount", "IBANID"):
            f["iban"].append((i.text or "").strip())
        for t in _desc(st, "ApplicableTradeTax"):
            f["ventilation"].append({"cat": _txt(t, "CategoryCode"), "taux": _dec(_txt(t, "RateApplicablePercent")),
                                     "base": _dec(_txt(t, "BasisAmount")), "tva": _dec(_txt(t, "CalculatedAmount"))})
        f["remise_charge_doc"] = bool(_desc(st, "SpecifiedTradeAllowanceCharge"))
        m = (_desc(st, "SpecifiedTradeSettlementHeaderMonetarySummation") or [None])[0]
        if m is not None:
            T = f["totaux"]
            for cle, nom in (("lignes", "LineTotalAmount"), ("charges", "ChargeTotalAmount"), ("remises", "AllowanceTotalAmount"),
                             ("ht", "TaxBasisTotalAmount"), ("ttc", "GrandTotalAmount"), ("paye", "TotalPrepaidAmount"),
                             ("arrondi", "RoundingAmount"), ("du", "DuePayableAmount")):
                T[cle] = _dec(_txt(m, nom))
            taxes = _desc(m, "TaxTotalAmount")
            for x in taxes:
                if x.get("currencyID") in (None, f["devise"]):
                    T["tva"] = _dec(x.text)
            for e in m:
                if e.get("currencyID") and not (e.tag.endswith("TaxTotalAmount") and e.get("currencyID") != f["devise"]):  # BT-111 autorisé
                    f["devises"].add(e.get("currencyID"))
        for ligne in _desc(tr, "IncludedSupplyChainTradeLineItem"):
            ls = (_desc(ligne, "SpecifiedLineTradeSettlement") or [ligne])[0]
            f["lignes"].append({
                "id": _txt(ligne, "AssociatedDocumentLineDocument", "LineID"),
                "sous_ligne": bool(_txt(ligne, "AssociatedDocumentLineDocument", "ParentLineID")),  # EXTENDED : seule une ligne sans parent compte dans BT-106
                "qte": _dec(_txt(ligne, "SpecifiedLineTradeDelivery", "BilledQuantity")),
                "prix": _dec(_txt(ligne, "SpecifiedLineTradeAgreement", "NetPriceProductTradePrice", "ChargeAmount")),
                "base_prix": _dec(_txt(ligne, "SpecifiedLineTradeAgreement", "NetPriceProductTradePrice", "BasisQuantity")) or Decimal(1),
                "net": _dec(_txt(ls, "SpecifiedTradeSettlementLineMonetarySummation", "LineTotalAmount")),
                "ajust": bool(_desc(ls, "SpecifiedTradeAllowanceCharge")),
                "cat": _txt(ls, "ApplicableTradeTax", "CategoryCode"),
                "taux": _dec(_txt(ls, "ApplicableTradeTax", "RateApplicablePercent"))})
    else:  # UBL
        f["type"] = _txt(racine, "InvoiceTypeCode") or _txt(racine, "CreditNoteTypeCode")
        f["emission_brut"] = _txt(racine, "IssueDate")
        f["emission"] = _date(f["emission_brut"])
        f["echeance_brut"] = _txt(racine, "DueDate")
        f["echeance"] = _date(f["echeance_brut"])
        f["devise"] = _txt(racine, "DocumentCurrencyCode")
        for cle, nom in (("vendeur", "AccountingSupplierParty"), ("acheteur", "AccountingCustomerParty")):
            p = (_desc(racine, nom, "Party") or [None])[0]
            if p is None:
                continue
            d = f[cle]
            d["nom"] = _txt(p, "PartyLegalEntity", "RegistrationName") or _txt(p, "PartyName", "Name")
            d["id_legal"] = _txt(p, "PartyLegalEntity", "CompanyID")
            lo = _desc(p, "PartyLegalEntity", "CompanyID")
            d["schema_legal"] = lo[0].get("schemeID") if lo else None
            d["tva"] = _txt(p, "PartyTaxScheme", "CompanyID")
            d["pays"] = _txt(p, "PostalAddress", "Country", "IdentificationCode")
        for i in _desc(racine, "PaymentMeans", "PayeeFinancialAccount", "ID"):
            f["iban"].append((i.text or "").strip())
        for s in _desc(racine, "TaxTotal", "TaxSubtotal"):
            f["ventilation"].append({"cat": _txt(s, "TaxCategory", "ID"), "taux": _dec(_txt(s, "TaxCategory", "Percent")),
                                     "base": _dec(_txt(s, "TaxableAmount")), "tva": _dec(_txt(s, "TaxAmount"))})
        tt = [_dec(x.text) for x in _desc(racine, "TaxTotal", "TaxAmount") if x.get("currencyID") in (None, f["devise"])]
        m = (_desc(racine, "LegalMonetaryTotal") or [None])[0]
        T = f["totaux"]
        if m is not None:
            for cle, nom in (("lignes", "LineExtensionAmount"), ("charges", "ChargeTotalAmount"), ("remises", "AllowanceTotalAmount"),
                             ("ht", "TaxExclusiveAmount"), ("ttc", "TaxInclusiveAmount"), ("paye", "PrepaidAmount"),
                             ("arrondi", "PayableRoundingAmount"), ("du", "PayableAmount")):
                T[cle] = _dec(_txt(m, nom))
            for e in m:
                if e.get("currencyID"):
                    f["devises"].add(e.get("currencyID"))
        if tt:
            T["tva"] = tt[0]
        f["remise_charge_doc"] = any(_ln(c) == "AllowanceCharge" for c in racine)
        for ligne in [c for c in racine if _ln(c) in ("InvoiceLine", "CreditNoteLine")]:
            f["lignes"].append({
                "id": _txt(ligne, "ID"),
                "qte": _dec(_txt(ligne, "InvoicedQuantity") or _txt(ligne, "CreditedQuantity")),
                "prix": _dec(_txt(ligne, "Price", "PriceAmount")),
                "base_prix": _dec(_txt(ligne, "Price", "BaseQuantity")) or Decimal(1),
                "net": _dec(_txt(ligne, "LineExtensionAmount")),
                "ajust": bool(_desc(ligne, "AllowanceCharge")),
                "cat": _txt(ligne, "Item", "ClassifiedTaxCategory", "ID"),
                "taux": _dec(_txt(ligne, "Item", "ClassifiedTaxCategory", "Percent"))})
            for e in ligne:
                if e.get("currencyID"):
                    f["devises"].add(e.get("currencyID"))
    return f


def luhn(s):
    chiffres = [int(c) for c in s]
    total = 0
    for i, c in enumerate(reversed(chiffres)):
        if i % 2 == 1:
            c *= 2
            if c > 9:
                c -= 9
        total += c
    return total % 10 == 0


def siren_valide(s):
    return bool(re.fullmatch(r"\d{9}", s)) and luhn(s)


def siret_valide(s):
    if not re.fullmatch(r"\d{14}", s):
        return False
    if s.startswith("356000000") and s != "35600000000048":  # La Poste (sauf le siège) : somme des chiffres multiple de 5
        return sum(int(c) for c in s) % 5 == 0
    return luhn(s) and luhn(s[:9])  # le SIREN contenu doit être valide (correctif 16/12/2026, référence python-stdnum)


def iban_valide(s):
    s = re.sub(r"\s", "", s).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", s):
        return False
    r = s[4:] + s[:4]
    n = "".join(str(int(c, 36)) for c in r)
    return int(n) % 97 == 1


def cle_tva_fr(tva):
    """Retourne True/False/None (None si non applicable). FR + clé(2) + SIREN(9) ; clé = (12 + 3*(SIREN mod 97)) mod 97."""
    t = re.sub(r"\s", "", tva or "").upper()
    if not t.startswith("FR"):
        return None
    if not re.fullmatch(r"FR[0-9A-Z]{2}\d{9}", t):
        return False
    cle, siren = t[2:4], t[4:]
    if not cle.isdigit():
        return True  # anciennes clés alphabétiques (cas rare) : non contrôlées
    return int(cle) == (12 + 3 * (int(siren) % 97)) % 97


def q2(x):
    return x.quantize(CENT)


def controler(f, aujourdhui=None):
    """Retourne la liste des anomalies de cohérence."""
    out = []
    a = out.append
    aujourdhui = aujourdhui or date.today()
    T = f["totaux"]
    tol = Decimal("0.011")
    # ---- dates
    if f.get("emission_brut") and f.get("emission") is None:
        a(("COH-010", "erreur", "BT-2", "La date d'émission « %s » n'est pas une date valide." % f["emission_brut"],
           "Utilisez le format AAAAMMJJ (CII, format 102) ou AAAA-MM-JJ (UBL) avec une date existante.", ()))
    if f.get("echeance_brut") and f.get("echeance") is None:
        a(("COH-011", "erreur", "BT-9", "La date d'échéance « %s » n'est pas une date valide." % f["echeance_brut"],
           "Utilisez le format AAAAMMJJ (CII) ou AAAA-MM-JJ (UBL) avec une date existante.", ()))
    if f.get("emission") and f.get("echeance") and f["echeance"] < f["emission"]:
        a(("COH-012", "avertissement", "BT-9", "La date d'échéance (%s) est antérieure à la date d'émission (%s)." % (f["echeance"], f["emission"]),
           "Vérifiez les deux dates ; l'échéance ne peut pas précéder l'émission.", ()))
    if f.get("emission") and f["emission"] > aujourdhui and (f["emission"] - aujourdhui).days > 31:
        a(("COH-013", "avertissement", "BT-2", "La date d'émission (%s) est à plus d'un mois dans le futur." % f["emission"],
           "Vérifiez l'année et le mois saisis.", ()))
    # ---- devise
    if f.get("devise") and f["devises"] and f["devises"] - {f["devise"]}:
        a(("COH-020", "erreur", "BT-5", "Des montants utilisent une devise (%s) différente de la devise de la facture (%s)." % (
            ", ".join(sorted(f["devises"] - {f["devise"]})), f["devise"]), "Utilisez la même devise partout (sauf BT-111, total de TVA en devise de TVA).", ("BR-CO-15",)))
    # ---- lignes
    somme = Decimal(0)
    lignes_ok = True
    for i, l in enumerate(f["lignes"], 1):
        if l["net"] is None:
            lignes_ok = False
            continue
        if not l.get("sous_ligne"):  # sous-ligne EXTENDED (ParentLineID) : déjà comptée dans sa ligne parente
            somme += l["net"]
        if l["qte"] is not None and l["prix"] is not None and not l["ajust"]:
            attendu = l["qte"] * l["prix"] / (l["base_prix"] or 1)
            if abs(attendu - l["net"]) > tol and abs(attendu + l["net"]) <= tol:
                a(("COH-001", "avertissement", "BT-131", "Ligne %s : le montant net (%s) est l'opposé de quantité x prix (%s) : ligne de retour ou signe inversé ?" % (l["id"] or i, l["net"], q2(attendu)),
                   "Si c'est un retour, préférez une quantité négative ou un avoir ; sinon corrigez le signe.", ()))
            elif abs(attendu - l["net"]) > tol:
                a(("COH-001", "erreur", "BT-131", "Ligne %s : quantité x prix = %s mais le montant net est %s." % (l["id"] or i, q2(attendu), l["net"]),
                   "Recalculez le montant net de la ligne (quantité x prix unitaire net / quantité de base) ou corrigez la quantité/le prix.", ()))
        if l["qte"] is not None and l["qte"] == 0:
            a(("COH-002", "avertissement", "BT-129", "Ligne %s : quantité nulle." % (l["id"] or i), "Vérifiez la quantité ou supprimez la ligne.", ()))
        if l["cat"] == "S" and l["taux"] is not None and l["taux"] == 0:
            a(("COH-003", "erreur", "BT-152", "Ligne %s : catégorie S (taux normal) avec un taux de 0 %%." % (l["id"] or i),
               "Utilisez la catégorie Z (taux zéro) ou corrigez le taux.", ("BR-S-05",)))
    if f["lignes"] and lignes_ok and T.get("lignes") is not None and abs(somme - T["lignes"]) > tol:
        a(("COH-004", "erreur", "BT-106", "La somme des lignes (%s) diffère du total des lignes déclaré (%s)." % (somme, T["lignes"]),
           "Recalculez le total des lignes (BT-106) comme somme des montants nets (BT-131).", ("BR-CO-10",)))
    # ---- ventilation TVA vs lignes (si pas de remise/charge)
    if f["lignes"] and lignes_ok and not f["remise_charge_doc"] and f["ventilation"] and not any(l["ajust"] for l in f["lignes"] if not l.get("sous_ligne")):
        par = {}
        for l in f["lignes"]:
            if l.get("sous_ligne"):
                continue
            if l["cat"] is None:
                par = None
                break
            k = (l["cat"], l["taux"] if l["taux"] is not None else Decimal(0))
            par[k] = par.get(k, Decimal(0)) + l["net"]
        if par is not None:
            decl = {}
            for v in f["ventilation"]:
                if v["base"] is not None and v["cat"] is not None:
                    k = (v["cat"], v["taux"] if v["taux"] is not None else Decimal(0))
                    decl[k] = decl.get(k, Decimal(0)) + v["base"]
            for k, v in par.items():
                if k not in decl:
                    a(("COH-005", "erreur", "BG-23", "Aucune ventilation de TVA pour la catégorie %s au taux %s %% utilisée par des lignes." % (k[0], k[1]),
                       "Ajoutez une ligne de ventilation pour cette catégorie et ce taux.", ("BR-CO-18",)))
                elif abs(decl[k] - v) > tol:
                    a(("COH-006", "erreur", "BT-116", "Base de TVA %s %% (catégorie %s) : %s déclaré, %s d'après les lignes." % (k[1], k[0], decl[k], q2(v)),
                       "Alignez la base de TVA (BT-116) sur la somme des lignes de cette catégorie et de ce taux.", ("BR-S-08", "BR-Z-08", "BR-E-08", "BR-AE-08", "BR-IC-08", "BR-G-08", "BR-O-08")))
    for v in f["ventilation"]:
        if v["base"] is not None and v["taux"] is not None and v["tva"] is not None and v["cat"] in ("S", "AE_", None, "L", "M"):
            attendu = q2(v["base"] * v["taux"] / 100)
            if abs(attendu - v["tva"]) > tol:
                a(("COH-007", "erreur", "BT-117", "TVA %s %% sur une base de %s : attendu %s, déclaré %s." % (v["taux"], v["base"], attendu, v["tva"]),
                   "Recalculez le montant de TVA = base x taux / 100, arrondi à 2 décimales.", ("BR-CO-17",)))
    if f["ventilation"] and T.get("tva") is not None:
        s = sum((v["tva"] for v in f["ventilation"] if v["tva"] is not None), Decimal(0))
        if abs(s - T["tva"]) > tol:
            a(("COH-008", "erreur", "BT-110", "Le total de TVA (%s) diffère de la somme de la ventilation (%s)." % (T["tva"], s),
               "Recalculez le total de TVA (BT-110) comme somme des montants par catégorie (BT-117).", ("BR-CO-14",)))
    if T.get("ht") is not None and T.get("tva") is not None and T.get("ttc") is not None and abs(T["ht"] + T["tva"] - T["ttc"]) > tol:
        a(("COH-009", "erreur", "BT-112", "Total TTC %s ≠ total HT %s + TVA %s." % (T["ttc"], T["ht"], T["tva"]),
           "Recalculez le total TTC = total HT + total TVA.", ("BR-CO-15",)))
    if T.get("ttc") is not None and T.get("du") is not None:
        att = T["ttc"] - (T.get("paye") or Decimal(0)) + (T.get("arrondi") or Decimal(0))
        if abs(att - T["du"]) > tol:
            a(("COH-014", "erreur", "BT-115", "Montant à payer %s ≠ TTC − acompte + arrondi (%s)." % (T["du"], att),
               "Recalculez le montant à payer = TTC − montant déjà payé + arrondi.", ("BR-CO-16",)))
    # avoir
    if f.get("type") in ("381", "396") and T.get("du") is not None and T["du"] < 0:
        a(("COH-015", "avertissement", "BT-115", "Avoir (type %s) avec un montant à payer négatif." % f["type"],
           "Dans un avoir, les montants sont positifs (c'est le type 381 qui indique le sens). Évitez le double signe négatif.", ()))
    if f.get("type") == "380" and T.get("ttc") is not None and T["ttc"] < 0:
        a(("COH-016", "avertissement", "BT-112", "Facture (type 380) avec un total TTC négatif.", "Utilisez un avoir (type 381) plutôt qu'une facture à montant négatif.", ()))
    # ---- identifiants
    v = f["vendeur"]
    if v.get("tva"):
        r = cle_tva_fr(v["tva"])
        if r is False:
            a(("COH-030", "avertissement", "BT-31", "Le n° de TVA du vendeur « %s » n'a pas un format/une clé valide (FR + clé + SIREN)." % v["tva"],
               "Vérifiez le n° de TVA intracommunautaire (ex. FR + 2 chiffres de clé + 9 chiffres du SIREN).", ()))
        if v.get("pays") and re.match(r"[A-Z]{2}", v["tva"].upper()) and v["tva"][:2].upper() not in (v["pays"], "EL" if v["pays"] == "GR" else v["pays"]):
            a(("COH-031", "avertissement", "BT-31", "Le préfixe du n° de TVA (%s) ne correspond pas au pays du vendeur (%s)." % (v["tva"][:2], v["pays"]),
               "Alignez le préfixe du n° de TVA et le code pays du vendeur.", ()))
    for role in ("vendeur", "acheteur"):
        p = f[role]
        idl = (p.get("id_legal") or "").replace(" ", "")
        role_txt = "du vendeur" if role == "vendeur" else "de l'acheteur"
        bt = "BT-30" if role == "vendeur" else "BT-47"
        if idl and p.get("schema_legal") == "0002" and re.fullmatch(r"\d{14}", idl):
            a(("COH-034", "avertissement", bt, "L'identifiant légal %s « %s » a 14 chiffres (SIRET) mais le schéma déclaré est 0002 (SIREN, 9 chiffres)." % (role_txt, idl),
               "Utilisez schemeID=\"0009\" pour un SIRET, ou ne donnez que les 9 premiers chiffres avec 0002.", ()))
        elif idl and p.get("schema_legal") == "0002" and not siren_valide(idl):
            a(("COH-032", "avertissement", bt, "Le SIREN %s « %s » est invalide (9 chiffres, clé de Luhn)." % (role_txt, idl),
               "Vérifiez le SIREN (base Sirene).", ()))
        if idl and p.get("schema_legal") == "0009" and not siret_valide(idl):
            a(("COH-033", "avertissement", bt, "Le SIRET %s « %s » est invalide (14 chiffres, clé de Luhn)." % (role_txt, idl),
               "Vérifiez le SIRET (base Sirene).", ()))
    if v.get("id_legal") is None and not v.get("tva") and f["vendeur"]:
        pass
    for ib in f["iban"]:
        if ib and not iban_valide(ib):
            a(("COH-040", "avertissement", "BT-84", "L'IBAN « %s » est invalide (format ou clé modulo 97)." % ib,
               "Vérifiez l'IBAN du compte de paiement (sans espaces, clé de contrôle incluse).", ()))
    return out
