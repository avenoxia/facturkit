"""Rendu texte (Markdown) d'un rapport JSON."""
LIBELLE = {"conforme": "CONFORME aux contrôles techniques", "non_conforme": "NON CONFORME", "incoherences": "Techniquement valide, INCOHÉRENCES détectées",
           "non_verifiable": "NON VÉRIFIABLE (un contrôle est indisponible)"}


def rapport_texte(r):
    l = ["# Rapport de validation : %s" % r["fichier"]["nom"], "",
         "Format : %s — Profil : %s" % (r["format"] or "non détecté", r["profil"] or "-"),
         "Verdict : **%s** (%d erreur(s), %d avertissement(s))" % (LIBELLE[r["verdict"]], r["erreurs"], r["avertissements"]), "", "## Contrôles"]
    for c in r["controles"]:
        l.append("- %s : %s%s" % (c["nom"], c["statut"], " (%s)" % c["detail"] if c["detail"] else ""))
    if r["constats"]:
        l += ["", "## Constats"]
        for c in r["constats"]:
            l.append("")
            l.append("### [%s] %s%s" % (c["gravite"].upper(), c["code"], " — champ %s%s" % (c["champ"], " (%s)" % c["libelle_champ"] if c["libelle_champ"] else "") if c["champ"] else ""))
            l.append("- Cause : " + c["cause"])
            l.append("- Correction conseillée : " + c["correction"])
            if c["emplacement"]:
                l.append("- Emplacement : " + c["emplacement"])
    l += ["", "---", r["mention"]]
    return "\n".join(l) + "\n"
