"""Contrôle additionnel France, artefacts FNFE-MPE installés séparément."""
from lxml import etree
from . import ressources
from ._international import read_xml, detect
from ._moteur import moteur, briques

SVRL = "{http://purl.oclc.org/dsdl/svrl}"


def appliquer(octets, rapport):
    """Ajoute les résultats BR-FR au rapport de validation technique."""
    try:
        pdf = octets.startswith(b"%PDF-")
        if pdf:
            xml, _, _ = moteur._extraire_pdf(octets, moteur.Rapport("facture", len(octets)))
        else:
            xml = octets
        racine = read_xml(xml)
        xml = etree.tostring(racine, encoding="utf-8")
        genre, indice = detect(racine)
        famille, profil, _ = moteur.detecter_profil(racine)
        if genre == "inconnu":
            raise ValueError("Format non pris en charge")
        if "extended-ctc-fr" in indice.lower():
            dossier = f"{famille}/EXTENDED-CTC-FR"
        elif pdf or indice.startswith("urn:factur-x"):
            if profil not in ("basicwl", "en16931", "extended"):
                raise ValueError("Profil Factur-X hors périmètre BR-FR")
            dossier = f"Factur-X/{profil.upper()}"
        else:
            dossier = f"{famille}/EN16931"
        base = ressources.dossier() / "br-fr" / dossier / "2xslt"
        feuilles = [base / f"BR-FR-Flux2-Schematron-{famille}{suffixe}.xslt"
                    for suffixe in ("", "_WARNING")]
        constats = {}
        for feuille in feuilles:
            svrl = etree.fromstring(briques.transformer(str(feuille), xml).encode())
            if svrl.tag != SVRL + "schematron-output":
                raise ValueError("Sortie SVRL invalide")
            for e in svrl.iter(SVRL + "failed-assert"):
                code = e.get("id", "BR-FR")
                gravite = "avertissement" if e.get("flag") == "warning" or "_WARNING" in feuille.name else "erreur"
                cle = (code, e.get("location", ""))
                if cle in constats:
                    continue
                constats[cle] = {"code": code, "gravite": gravite,
                                 "message": "".join(e.itertext()).strip(), "correction": "", "champ": "",
                                 "emplacement": cle[1], "detail_source": "FNFE-MPE v1.4.0.04"}
        rapport["constats"].extend(constats.values())
        echec = any(c["gravite"] == "erreur" for c in constats.values())
        rapport["controles"].append({"nom": "BR-FR FNFE-MPE v1.4.0.04", "statut": "erreur" if echec else "ok"})
        if echec:
            rapport["verdict"] = "invalide"
    except Exception as exc:
        rapport["controles"].append({"nom": "BR-FR FNFE-MPE", "statut": "indisponible", "detail": str(exc)})
        if rapport["verdict"] != "invalide":
            rapport["verdict"] = "non_verifiable"
    return rapport
