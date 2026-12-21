"""Catalogue français des règles : identifiant -> (champs BT/BG, cause, correction conseillée).

Les règles absentes du catalogue reçoivent une explication générique construite
à partir du message officiel (anglais) et des codes BT/BG qu'il contient.
"""

# Libellés français des termes les plus courants (BT = champ, BG = groupe)
CHAMPS = {
    "BT-1": "Numéro de facture", "BT-2": "Date d'émission", "BT-3": "Code type de document",
    "BT-5": "Code de devise de la facture", "BT-6": "Code de devise de la TVA", "BT-7": "Date de point de taxe",
    "BT-9": "Date d'échéance", "BT-10": "Référence de l'acheteur", "BT-13": "Référence de commande",
    "BT-20": "Conditions de paiement", "BT-22": "Note de facture", "BT-24": "Identifiant de profil (spécification)",
    "BT-25": "Référence de facture antérieure", "BT-27": "Nom du vendeur", "BT-29": "Identifiant du vendeur",
    "BT-30": "Identifiant légal du vendeur (SIREN…)", "BT-31": "N° de TVA du vendeur", "BT-32": "Identifiant fiscal du vendeur",
    "BT-34": "Adresse électronique du vendeur", "BT-35": "Adresse du vendeur (ligne 1)", "BT-37": "Ville du vendeur",
    "BT-38": "Code postal du vendeur", "BT-40": "Code pays du vendeur", "BT-44": "Nom de l'acheteur",
    "BT-46": "Identifiant de l'acheteur", "BT-47": "Identifiant légal de l'acheteur", "BT-48": "N° de TVA de l'acheteur",
    "BT-49": "Adresse électronique de l'acheteur", "BT-50": "Adresse de l'acheteur (ligne 1)", "BT-52": "Ville de l'acheteur",
    "BT-53": "Code postal de l'acheteur", "BT-55": "Code pays de l'acheteur", "BT-72": "Date de livraison effective",
    "BT-73": "Début de période de facturation", "BT-74": "Fin de période de facturation", "BT-80": "Code pays de livraison",
    "BT-81": "Code du moyen de paiement", "BT-84": "Identifiant du compte de paiement (IBAN)", "BT-85": "Nom du titulaire du compte",
    "BT-90": "Identifiant de créancier SEPA", "BT-92": "Montant de la remise (document)", "BT-95": "Code TVA de la remise",
    "BT-99": "Montant de la charge (document)", "BT-102": "Code TVA de la charge", "BT-106": "Somme des montants nets des lignes",
    "BT-107": "Somme des remises (document)", "BT-108": "Somme des charges (document)", "BT-109": "Total HT",
    "BT-110": "Total TVA", "BT-111": "Total TVA en devise de TVA", "BT-112": "Total TTC", "BT-113": "Montant déjà payé",
    "BT-114": "Arrondi", "BT-115": "Montant à payer", "BT-116": "Base de TVA par catégorie", "BT-117": "Montant de TVA par catégorie",
    "BT-118": "Code de catégorie de TVA", "BT-119": "Taux de TVA", "BT-120": "Motif d'exonération de TVA",
    "BT-121": "Code du motif d'exonération", "BT-125": "Pièce jointe", "BT-126": "Identifiant de ligne",
    "BT-129": "Quantité facturée", "BT-130": "Code d'unité de quantité", "BT-131": "Montant net de ligne",
    "BT-146": "Prix unitaire net", "BT-148": "Prix unitaire brut", "BT-149": "Quantité de base du prix", "BT-151": "Code TVA de la ligne",
    "BT-152": "Taux de TVA de la ligne", "BT-153": "Désignation de l'article", "BT-157": "Identifiant standard de l'article",
    "BG-1": "Note de facture", "BG-2": "Informations de processus", "BG-3": "Référence à une facture antérieure",
    "BG-4": "Vendeur", "BG-5": "Adresse du vendeur", "BG-7": "Acheteur", "BG-8": "Adresse de l'acheteur",
    "BG-13": "Informations de livraison", "BG-15": "Adresse de livraison", "BG-16": "Virement (informations de paiement)",
    "BG-17": "Virement : compte", "BG-20": "Remise au niveau du document", "BG-21": "Charge au niveau du document",
    "BG-22": "Totaux du document", "BG-23": "Ventilation de la TVA", "BG-24": "Document justificatif joint",
    "BG-25": "Ligne de facture", "BG-27": "Remise de ligne", "BG-28": "Charge de ligne", "BG-29": "Détail du prix",
    "BG-30": "Information TVA de la ligne", "BG-31": "Information sur l'article",
}

# id : (champs, cause, correction)
REGLES = {
    "BR-01": ("BT-24", "La facture n'indique pas son identifiant de profil (spécification).",
              "Renseignez le champ BT-24 (GuidelineSpecifiedDocumentContextParameter/ID), par exemple « urn:cen.eu:en16931:2017 » pour le profil EN 16931."),
    "BR-02": ("BT-1", "Le numéro de facture est absent.", "Renseignez un numéro de facture unique et chronologique (BT-1 : ExchangedDocument/ID)."),
    "BR-03": ("BT-2", "La date d'émission est absente.", "Renseignez la date d'émission (BT-2) au format AAAAMMJJ (code de format 102)."),
    "BR-04": ("BT-3", "Le code type de document est absent.", "Renseignez BT-3 : 380 pour une facture, 381 pour un avoir (voir la liste UNTDID 1001)."),
    "BR-05": ("BT-5", "La devise de la facture est absente.", "Renseignez le code devise ISO 4217 (ex. EUR) en BT-5 (InvoiceCurrencyCode)."),
    "BR-06": ("BT-27", "Le nom du vendeur est absent.", "Renseignez la raison sociale du vendeur (BT-27 : SellerTradeParty/Name)."),
    "BR-07": ("BT-44", "Le nom de l'acheteur est absent.", "Renseignez la raison sociale de l'acheteur (BT-44 : BuyerTradeParty/Name)."),
    "BR-08": ("BG-5", "L'adresse postale du vendeur est absente.", "Ajoutez le bloc d'adresse du vendeur (PostalTradeAddress) avec au moins le code pays."),
    "BR-09": ("BT-40", "Le code pays du vendeur est absent.", "Renseignez le code pays ISO 3166-1 alpha-2 du vendeur (ex. FR) en BT-40."),
    "BR-10": ("BG-8", "L'adresse postale de l'acheteur est absente.", "Ajoutez le bloc d'adresse de l'acheteur avec au moins le code pays."),
    "BR-11": ("BT-55", "Le code pays de l'acheteur est absent.", "Renseignez le code pays ISO 3166-1 alpha-2 de l'acheteur (ex. FR) en BT-55."),
    "BR-12": ("BT-106", "La somme des montants nets des lignes (BT-106) est absente.", "Renseignez LineTotalAmount dans SpecifiedTradeSettlementHeaderMonetarySummation."),
    "BR-13": ("BT-109", "Le total HT (BT-109) est absent.", "Renseignez TaxBasisTotalAmount dans les totaux du document."),
    "BR-14": ("BT-112", "Le total TTC (BT-112) est absent.", "Renseignez GrandTotalAmount dans les totaux du document."),
    "BR-15": ("BT-115", "Le montant à payer (BT-115) est absent.", "Renseignez DuePayableAmount dans les totaux du document."),
    "BR-16": ("BG-25", "La facture ne contient aucune ligne.", "Ajoutez au moins une ligne de facture (IncludedSupplyChainTradeLineItem)."),
    "BR-21": ("BT-126", "Une ligne n'a pas d'identifiant.", "Donnez à chaque ligne un identifiant unique (BT-126 : AssociatedDocumentLineDocument/LineID)."),
    "BR-22": ("BT-129", "Une ligne n'a pas de quantité facturée.", "Renseignez la quantité (BT-129 : BilledQuantity) pour chaque ligne."),
    "BR-23": ("BT-130", "Une ligne n'a pas d'unité de quantité.", "Ajoutez l'attribut unitCode (code UN/ECE rec. 20, ex. C62, HUR, KGM) sur BilledQuantity."),
    "BR-24": ("BT-131", "Une ligne n'a pas de montant net.", "Renseignez LineTotalAmount dans la ligne (BT-131)."),
    "BR-25": ("BT-153", "Une ligne n'a pas de désignation d'article.", "Renseignez le nom de l'article (BT-153 : SpecifiedTradeProduct/Name)."),
    "BR-26": ("BT-146", "Une ligne n'a pas de prix unitaire net.", "Renseignez le prix net (BT-146 : NetPriceProductTradePrice/ChargeAmount)."),
    "BR-27": ("BT-146", "Le prix unitaire net d'une ligne est négatif.", "Le prix net ne peut pas être négatif : corrigez le signe ou utilisez un avoir (type 381)."),
    "BR-28": ("BT-148", "Le prix unitaire brut d'une ligne est négatif.", "Corrigez BT-148 : le prix brut ne peut pas être négatif."),
    "BR-30": ("BG-28", "Une charge de ligne n'a pas de montant.", "Renseignez le montant de la charge (BT-141)."),
    "BR-31": ("BT-92", "Une remise au niveau du document n'a pas de montant.", "Renseignez le montant de la remise (BT-92 : ActualAmount)."),
    "BR-32": ("BT-95", "Une remise au niveau du document n'a pas de code de TVA.", "Renseignez la catégorie de TVA de la remise (BT-95 : CategoryTradeTax/CategoryCode)."),
    "BR-33": ("BT-97", "Une remise du document n'a ni motif ni code de motif.", "Renseignez un motif (BT-97) ou un code de motif (BT-98)."),
    "BR-36": ("BT-99", "Une charge au niveau du document n'a pas de montant.", "Renseignez le montant de la charge (BT-99)."),
    "BR-37": ("BT-102", "Une charge du document n'a pas de code de TVA.", "Renseignez la catégorie de TVA de la charge (BT-102)."),
    "BR-38": ("BT-104", "Une charge du document n'a ni motif ni code de motif.", "Renseignez un motif (BT-104) ou un code de motif (BT-105)."),
    "BR-45": ("BT-116", "Une ligne de ventilation de TVA n'a pas de base imposable.", "Renseignez BasisAmount (BT-116) dans chaque ApplicableTradeTax du document."),
    "BR-46": ("BT-117", "Une ligne de ventilation de TVA n'a pas de montant de TVA.", "Renseignez CalculatedAmount (BT-117) dans chaque ApplicableTradeTax."),
    "BR-47": ("BT-118", "Une ligne de ventilation de TVA n'a pas de catégorie.", "Renseignez CategoryCode (BT-118 : S, Z, E, AE, K, G, O, L, M)."),
    "BR-48": ("BT-119", "Une ligne de ventilation de TVA n'a pas de taux alors que la catégorie en exige un.", "Renseignez RateApplicablePercent (BT-119), sauf pour la catégorie O (hors champ de la TVA)."),
    "BR-49": ("BT-81", "Le moyen de paiement (BT-81) est absent.", "Renseignez PaymentMeans/TypeCode (ex. 30 virement, 58 virement SEPA, 48 carte, 49 prélèvement)."),
    "BR-50": ("BT-84", "Des informations de virement sont fournies sans identifiant de compte.", "Renseignez l'IBAN (BT-84 : PayeePartyCreditorFinancialAccount/IBANID)."),
    "BR-52": ("BT-122", "Un document joint n'a pas de référence.", "Renseignez la référence du document justificatif (BT-122)."),
    "BR-53": ("BT-111", "Une devise de TVA est déclarée sans total de TVA dans cette devise.", "Ajoutez le total de TVA en devise de TVA (BT-111) ou retirez BT-6."),
    "BR-61": ("BT-84", "Pour un virement, l'IBAN du compte de paiement est obligatoire.", "Renseignez BT-84 (IBAN) lorsque le moyen de paiement est un virement (30, 58)."),
    "BR-62": ("BT-34", "L'adresse électronique du vendeur n'a pas d'identifiant de schéma.", "Ajoutez l'attribut schemeID (ex. EM pour e-mail) sur l'adresse électronique du vendeur (BT-34)."),
    "BR-63": ("BT-49", "L'adresse électronique de l'acheteur n'a pas d'identifiant de schéma.", "Ajoutez l'attribut schemeID sur l'adresse électronique de l'acheteur (BT-49)."),
    "BR-64": ("BT-157", "L'identifiant standard d'un article n'a pas d'identifiant de schéma.", "Ajoutez schemeID (ex. 0160 pour GTIN) sur BT-157."),
    "BR-CO-03": ("BT-7", "La date de point de taxe (BT-7) et le code de date de TVA (BT-8) sont tous deux présents.", "Ne gardez que l'un des deux : BT-7 ou BT-8."),
    "BR-CO-04": ("BT-151", "Une ligne n'a pas de catégorie de TVA.", "Renseignez la catégorie de TVA de chaque ligne (BT-151 : ApplicableTradeTax/CategoryCode)."),
    "BR-CO-09": ("BT-31", "L'identifiant de TVA n'a pas de préfixe pays valide.", "Faites commencer le n° de TVA par le code pays ISO sur 2 lettres (ex. FR12345678901)."),
    "BR-CO-10": ("BT-106", "La somme des montants nets de ligne (BT-106) ne correspond pas à la somme des lignes (BT-131).", "Recalculez BT-106 = somme de tous les BT-131 (au centime près) ; vérifiez les arrondis ligne à ligne."),
    "BR-CO-11": ("BT-107", "La somme des remises du document (BT-107) ne correspond pas aux remises détaillées.", "Corrigez BT-107 pour qu'il égale la somme des montants de remise (BT-92)."),
    "BR-CO-12": ("BT-108", "La somme des charges du document (BT-108) ne correspond pas aux charges détaillées.", "Corrigez BT-108 pour qu'il égale la somme des montants de charge (BT-99)."),
    "BR-CO-13": ("BT-109", "Le total HT (BT-109) est incohérent : il doit valoir BT-106 − BT-107 + BT-108.", "Recalculez TaxBasisTotalAmount = LineTotalAmount − AllowanceTotalAmount + ChargeTotalAmount."),
    "BR-CO-14": ("BT-110", "Le total de TVA (BT-110) ne correspond pas à la somme des montants de TVA par catégorie (BT-117).", "Recalculez TaxTotalAmount = somme des CalculatedAmount de la ventilation."),
    "BR-CO-15": ("BT-112", "Le total TTC (BT-112) est incohérent : il doit valoir BT-109 + BT-110.", "Recalculez GrandTotalAmount = TaxBasisTotalAmount + TaxTotalAmount."),
    "BR-CO-16": ("BT-115", "Le montant à payer (BT-115) est incohérent : BT-112 − BT-113 + BT-114.", "Recalculez DuePayableAmount = GrandTotalAmount − TotalPrepaidAmount + RoundingAmount."),
    "BR-CO-17": ("BT-117", "Le montant de TVA d'une catégorie n'égale pas base × taux / 100.", "Recalculez BT-117 = BT-116 × BT-119 / 100, arrondi à 2 décimales."),
    "BR-CO-18": ("BG-23", "La facture n'a aucune ventilation de TVA.", "Ajoutez au moins un bloc ApplicableTradeTax au niveau du document (BG-23)."),
    "BR-CO-19": ("BG-14", "Une période de facturation est incomplète : début ou fin manquant.", "Renseignez BT-73 (début) ou BT-74 (fin), ou les deux."),
    "BR-CO-20": ("BG-26", "Une période de ligne est incomplète.", "Renseignez la date de début ou de fin de période (BT-134 / BT-135)."),
    "BR-CO-25": ("BT-9", "La facture a un montant à payer positif mais ni date d'échéance ni conditions de paiement.", "Renseignez BT-9 (date d'échéance) ou BT-20 (conditions de paiement)."),
    "BR-CO-26": ("BT-29", "Le vendeur n'a aucun identifiant (BT-29), identifiant légal (BT-30) ou n° de TVA (BT-31).", "Renseignez au moins un identifiant du vendeur : SIREN/SIRET en BT-30 ou n° de TVA en BT-31."),
    "PEPPOL-EN16931-R008": ("", "La facture contient un élément vide (balise sans valeur) : le réseau Peppol et certaines plateformes les refusent.", "Supprimez les balises vides ou renseignez-les ; l'emplacement exact est indiqué dans le rapport."),
    "BR-S-01": ("BT-118", "Une ventilation TVA « S » (taux standard) est attendue.", "Ajoutez une ligne de ventilation de TVA pour la catégorie S."),
    "BR-S-08": ("BT-116", "La base imposable de la catégorie S ne correspond pas à la somme des lignes concernées.", "Recalculez BT-116 = somme des montants nets des lignes en catégorie S, moins remises, plus charges de même catégorie."),
    "BR-S-09": ("BT-117", "Le montant de TVA de la catégorie S ne correspond pas à base × taux.", "Recalculez BT-117 = BT-116 × BT-119 / 100 (2 décimales)."),
    "BR-S-05": ("BT-152", "Une ligne en catégorie S a un taux de TVA nul ou négatif.", "Une ligne « S » doit avoir un taux > 0. Utilisez la catégorie Z (taux zéro) si le taux est 0."),
    "BR-Z-05": ("BT-152", "Une ligne en catégorie Z a un taux de TVA différent de 0.", "Mettez le taux à 0 ou changez la catégorie."),
    "BR-E-10": ("BT-121", "La catégorie E (exonérée) exige un motif d'exonération.", "Renseignez BT-120 (motif en texte) ou BT-121 (code), par exemple « Exonération de TVA, art. 261 du CGI »."),
    "BR-AE-10": ("BT-121", "L'autoliquidation (AE) exige un motif.", "Renseignez BT-120 ou BT-121 (ex. « Autoliquidation »)."),
    "BR-AE-02": ("BT-48", "L'autoliquidation exige le n° de TVA de l'acheteur.", "Renseignez le n° de TVA (BT-48) ou l'identifiant légal (BT-47) de l'acheteur."),
    "BR-IC-02": ("BT-48", "Une livraison intracommunautaire exige le n° de TVA du vendeur et de l'acheteur.", "Renseignez BT-31 (ou BT-32) et BT-48."),
    "BR-IC-11": ("BT-72", "Une livraison intracommunautaire exige une date de livraison ou une période.", "Renseignez BT-72 (date de livraison) ou la période BT-73/BT-74."),
    "BR-IC-12": ("BT-80", "Une livraison intracommunautaire exige le pays de livraison.", "Renseignez BT-80 (code pays de livraison)."),
    "BR-O-02": ("BT-118", "La catégorie O (hors champ de la TVA) ne doit pas comporter de n° de TVA.", "Retirez les n° de TVA du vendeur et de l'acheteur, ou changez de catégorie."),
    "BR-DEC-09": ("BT-106", "Le total des lignes a plus de 2 décimales.", "Arrondissez BT-106 à 2 décimales."),
    "BR-DEC-12": ("BT-109", "Le total HT a plus de 2 décimales.", "Arrondissez BT-109 à 2 décimales."),
    "BR-DEC-13": ("BT-110", "Le total de TVA a plus de 2 décimales.", "Arrondissez BT-110 à 2 décimales."),
    "BR-DEC-14": ("BT-112", "Le total TTC a plus de 2 décimales.", "Arrondissez BT-112 à 2 décimales."),
    "BR-DEC-18": ("BT-115", "Le montant à payer a plus de 2 décimales.", "Arrondissez BT-115 à 2 décimales."),
    "BR-DEC-23": ("BT-131", "Un montant net de ligne a plus de 2 décimales.", "Arrondissez BT-131 à 2 décimales."),
    "BR-CL-01": ("BT-3", "Le code type de document n'est pas dans la liste autorisée (UNTDID 1001).", "Utilisez un code autorisé : 380 (facture), 381 (avoir), 384 (rectificative), 389 (auto-facture), 751…"),
    "BR-CL-03": ("BT-5", "Code devise inconnu.", "Utilisez un code ISO 4217 en majuscules (EUR, USD…)."),
    "BR-CL-04": ("BT-5", "Le code devise de la facture n'est pas un code ISO 4217 valide.", "Utilisez un code devise à 3 lettres majuscules (EUR, USD, GBP…)."),
    "BR-CL-14": ("BT-40", "Code pays inconnu.", "Utilisez un code ISO 3166-1 alpha-2 en majuscules (FR, DE, BE…)."),
    "BR-CL-23": ("BT-130", "Code d'unité inconnu.", "Utilisez un code UN/ECE rec. 20/21 : C62 (pièce), HUR (heure), DAY (jour), KGM, LTR, MTR…"),
    "BR-CL-21": ("BT-157", "Schéma d'identifiant d'article inconnu.", "Utilisez un schemeID de la liste ISO 6523 ICD (ex. 0160 pour GTIN)."),
    "BR-CL-10": ("BT-47", "Schéma d'identifiant légal inconnu.", "Utilisez un schemeID de la liste ISO 6523 ICD (ex. 0002 pour SIREN, 0009 pour SIRET)."),
    "BR-CL-16": ("BT-81", "Code de moyen de paiement inconnu.", "Utilisez un code UNTDID 4461 : 30, 42, 48, 49, 57, 58, 59…"),
    "BR-CL-17": ("BT-118", "Code de catégorie de TVA inconnu.", "Utilisez S, Z, E, AE, K, G, O, L ou M."),
}

CAT_PAR_FAMILLE = {
    "BR-CO": "Règle de cohérence (calcul ou dépendance entre champs) de la norme EN 16931.",
    "BR-DEC": "Règle de précision : le nombre de décimales dépasse ce qui est autorisé.",
    "BR-CL": "Règle de liste de codes : la valeur n'appartient pas à la liste autorisée.",
}


# --- Règles structurelles (FX-SCH-*, CII-DT-*, CII-SR-*) : traduction par motifs -------------------------
import re as _re

_N = {"1": "une seule fois", "0": "aucune fois"}


def _fois(n):
    return _N.get(n, "%s fois" % n)


# (motif du texte officiel anglais, fonction -> (cause, correction))
_MOTIFS = [
    (r"-?\s*Date time string with format attribute 102 shall be YYYYMMDD\.?$",
     lambda m: ("Une date au format 102 doit s'écrire AAAAMMJJ (8 chiffres, jour et mois existants).",
                "Corrigez la date (par exemple 20261203 pour le 3 décembre 2026) et gardez format=\"102\".")),
    (r"Element '([^']+)' must occur exactly (\d+) times?\.?$",
     lambda m: ("L'élément « %s » doit apparaître exactement %s à cet endroit de la facture." % (m[1], _fois(m[2])),
                "Ajoutez l'élément « %s » s'il manque, ou supprimez les doublons pour qu'il n'en reste que %s." % (m[1], m[2]))),
    (r"Element '([^']+)' must occur at least (\d+) times?\.?$",
     lambda m: ("L'élément « %s » doit apparaître au moins %s à cet endroit." % (m[1], _fois(m[2])),
                "Ajoutez l'élément « %s » (au moins %s)." % (m[1], m[2]))),
    (r"Element '([^']+)' may occur at maximum (\d+) times?\.?$",
     lambda m: ("L'élément « %s » apparaît trop de fois : %s au maximum à cet endroit." % (m[1], m[2]),
                "Supprimez les occurrences en trop de « %s » pour n'en garder que %s au plus." % (m[1], m[2]))),
    (r"Element variant '([^']+)' may occur at maximum (\d+) times?\.?$",
     lambda m: ("L'élément « %s » apparaît trop de fois : %s au maximum à cet endroit." % (m[1], m[2]),
                "Gardez au plus %s occurrence de « %s » (par exemple un seul n° de TVA du même type)." % (m[2], m[1]))),
    (r"Value of '([^']+)' is not allowed\.?$",
     lambda m: ("La valeur de « %s » n'est pas autorisée dans le profil EN 16931 (valeur hors liste ou élément non prévu)." % m[1],
                "Utilisez une valeur de la liste autorisée pour « %s » ou supprimez l'élément si le profil EN 16931 ne le prévoit pas." % m[1])),
    (r"Attribute '@?([^']+)' is required in this context\.?$",
     lambda m: ("L'attribut « %s » est obligatoire à cet endroit." % m[1],
                "Ajoutez l'attribut « %s » sur l'élément concerné (par exemple format=\"102\" pour une date AAAAMMJJ, currencyID ou unitCode)." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?([\w@.:]+) should not be present\.?$",
     lambda m: ("L'élément ou attribut « %s » ne doit pas figurer dans une facture EN 16931 (il n'est pas utilisé par la norme)." % m[1],
                "Supprimez « %s » à l'endroit indiqué." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?([\w@.:]+) (?:shall|should) not be used\.?$",
     lambda m: ("L'élément « %s » ne doit pas être utilisé dans une facture EN 16931." % m[1], "Supprimez « %s » à l'endroit indiqué." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?([\w@.: ]+?) (?:shall|should) (?:exist maximum once|occur at most once|occur maximum once)\b.*$",
     lambda m: ("L'élément « %s » ne peut apparaître qu'une seule fois à cet endroit." % m[1], "Supprimez les occurrences en trop de « %s »." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?(.*?) (?:shall|must) exist (?:exactly )?once\.?$",
     lambda m: ("L'élément « %s » doit exister exactement une fois." % m[1], "Ajoutez « %s » ou supprimez les doublons." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Only one ((?:BT|BG)-\d+) element is allowed on an invoice\.?$",
     lambda m: ("Le champ %s ne peut apparaître qu'une seule fois sur la facture." % m[1], "Gardez une seule occurrence du champ %s." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?([\w@.:]+) shall be '([^']+)'\.?$",
     lambda m: ("L'élément « %s » doit valoir « %s »." % (m[1], m[2]), "Mettez « %s » dans « %s »." % (m[2], m[1]))),
    (r"(?:\[[\w-]+\]\s*-?\s*)?schemeID must be present if GlobalID is present\.?$",
     lambda m: ("Un identifiant mondial (GlobalID) est présent sans son schéma (schemeID).", "Ajoutez l'attribut schemeID (ex. 0160 pour un GTIN) sur GlobalID.")),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Each Specified Trade Allowance Charge.*shall contain (?:a |an )?(.*?)\.?$",
     lambda m: ("Chaque remise ou charge doit contenir : %s." % _trad_terme(m[1]), "Ajoutez l'information manquante dans chaque bloc SpecifiedTradeAllowanceCharge.")),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Either the IBAN or a Proprietary ID \(BT-84\) shall be used\.?$",
     lambda m: ("Le compte de paiement doit avoir un IBAN ou un identifiant propriétaire (BT-84).", "Renseignez l'IBAN (IBANID) ou l'identifiant propriétaire (ProprietaryID) du compte.")),
    (r"(?:\[[\w-]+\]\s*-?\s*)?All Payment means (?:type codes|texts) \((BT-\d+)\) shall have the same value.*$",
     lambda m: ("Tous les moyens de paiement doivent avoir la même valeur pour %s." % m[1], "Harmonisez la valeur de %s dans tous les blocs SpecifiedTradeSettlementPaymentMeans." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?(?:An? )?(?:Invoice|invoice line) shall (?:not )?contain (?:maximum|more than) one (.*?)(?: \((BG-\d+)\))?(?: with TypeCode (\d+))?\.?$",
     lambda m: ("La facture ne peut contenir qu'un seul élément « %s »%s." % (m[1], " (type %s)" % m[3] if m[3] else ""), "Gardez une seule occurrence.")),
    (r"(?:\[[\w-]+\]\s*-?\s*)?(.*?) \((BT-[\d-]+)\) shall (?:occur (?:at most|maximum) once|occur maximum once)(?: in the document)?\.?$",
     lambda m: ("Le champ %s (%s) ne peut apparaître qu'une seule fois." % (m[2], m[1]), "Gardez une seule occurrence du champ %s." % m[2])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Only one (.*?) (?:BT-\d+ )?(?:is allowed|should be present|shall be present)(?: with TypeCode (\d+))?(?: \(.*\))?\.?$",
     lambda m: ("Il ne peut y avoir qu'un seul « %s »%s." % (m[1], " (type %s)" % m[2] if m[2] else ""), "Supprimez les occurrences en trop de « %s »." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Attached document (Mime code|Filename) \((BT-[\d-]+)\) shall be provided\.?$",
     lambda m: ("Le document joint n'a pas de %s (%s)." % ("code MIME" if m[1] == "Mime code" else "nom de fichier", m[2]), "Renseignez %s (attribut %s de AttachmentBinaryObject)." % (m[2], "mimeCode" if m[1] == "Mime code" else "filename"))),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Only allowances on price a price should be present\.?$",
     lambda m: ("Seules les remises sur prix sont admises au niveau du prix.", "Retirez les charges du détail du prix (ChargeIndicator doit valoir false).")),
    (r"(?:\[[\w-]+\]\s*-?\s*)?([A-Za-z]+)should not be present\.?$",
     lambda m: ("L'élément « %s » ne doit pas figurer dans une facture EN 16931." % m[1], "Supprimez « %s »." % m[1])),
    (r"(?:\[[\w-]+\]\s*-?\s*)?Date time string with format attribute 102 shall be YYYYMMDD\.?$",
     lambda m: ("Une date au format 102 doit s'écrire AAAAMMJJ (8 chiffres).", "Écrivez la date sans séparateur, par exemple 20261231.")),
]


def _trad_terme(t):
    return {"VAT category code (BT-95)": "un code de catégorie de TVA (BT-95)", "Charge Indicator": "un indicateur de charge (ChargeIndicator : true ou false)"}.get(t, t)


def traduire_structurelle(rid, corps):
    """(cause, correction) en français pour les règles structurelles courantes ; None si le texte n'est pas reconnu."""
    txt = " ".join((corps or "").split())
    txt = _re.sub(r"^\[[^\]]*\]\s*-?\s*", "", txt) if not txt.lower().startswith("each") else _re.sub(r"^\[[^\]]*\]\s*-?\s*", "", txt)
    for motif, f in _MOTIFS:
        m = _re.match(motif, txt)
        if m:
            g = (None,) + m.groups()
            return f(g)
    return None
