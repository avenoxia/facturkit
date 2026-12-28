"""Ligne de commande : facturkit valider | lot | convertir | profils | licence | ressources."""
import argparse, html, json, os, sys
from pathlib import Path

from . import __version__, messages, ressources
from .api import PROFILS, valider


def _gravite(c, langue):
    return messages.GRAVITES.get(langue, {}).get(c["gravite"], c["gravite"])


def rapport_html(rap, marque=None):
    """Rapport HTML autonome ; `marque` (marque blanche) réservée à l'édition commerciale."""
    titre = html.escape(marque or "facturkit"); langue = rap["langue"]
    fmt, profil, *colonnes = messages.RAPPORT[langue]
    lignes = "".join(f"<tr><td>{html.escape(_gravite(c, langue))}</td><td>{html.escape(c['code'])}</td><td>{html.escape(c['message'])}</td>"
                     f"<td>{html.escape(c['emplacement'] or '')}</td></tr>" for c in rap["constats"])
    return (f'<!DOCTYPE html><html lang="{langue}"><head><meta charset="utf-8"><title>{titre} — {html.escape(rap["verdict_libelle"])}</title></head>'
            f'<body><h1>{titre}</h1><p>{fmt} : {html.escape(str(rap["format"]))} · {profil} : {html.escape(str(rap["profil"]))}</p>'
            f'<p><strong>{html.escape(rap["verdict_libelle"])}</strong></p><table><tr>{"".join(f"<th>{x}</th>" for x in colonnes)}</tr>{lignes}</table>'
            f'<p><small>{html.escape(rap["mention"])}</small></p>' + ("" if marque else f"<p><small>facturkit {__version__}</small></p>") + "</body></html>")


def _cle():
    from .licence import verifier
    c = os.environ.get("FACTURKIT_CLE")
    return verifier(c) if c else (False, "aucune clé")


ANGLAIS = {"validate": "valider", "batch": "lot", "convert": "convertir", "profiles": "profils", "license": "licence", "resources": "ressources"}


def main(argv=None):
    p = argparse.ArgumentParser(prog="facturkit", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--langue", "--lang", choices=("fr", "en", "de"), help="fr par défaut, en avec les commandes anglaises / en by default with English commands")
    s = p.add_subparsers(dest="action", required=True)
    v = s.add_parser("valider", aliases=["validate"], help="contrôler une facture / check one invoice"); v.add_argument("fichier", type=Path); v.add_argument("--format", choices=("json", "texte", "text", "html"), default="texte")
    v.add_argument("--france", action="store_true", help="contrôles BR-FR FNFE-MPE")
    v.add_argument("--marque", help="marque blanche du rapport HTML (édition commerciale)")
    l = s.add_parser("lot", aliases=["batch"], help="contrôler un dossier / check a folder"); l.add_argument("dossier", type=Path); l.add_argument("sortie", type=Path)
    c = s.add_parser("convertir", aliases=["convert"], help="convertir / convert"); c.add_argument("sortie", type=Path); c.add_argument("fichiers", type=Path, nargs="+")
    s.add_parser("profils", aliases=["profiles"], help="formats pris en charge / supported formats")
    li = s.add_parser("licence", aliases=["license"], help="vérifier une clé / check a key"); li.add_argument("cle")
    r = s.add_parser("ressources", aliases=["resources"], help="règles officielles / official rules"); r.add_argument("--installer-depuis", type=Path); r.add_argument("--sommes", type=Path)
    r.add_argument("--telecharger", "--download", action="store_true", help="télécharge les règles officielles EN 16931 et XRechnung (4 Mo) / download the official EN 16931 and XRechnung rules (4 MB)")
    a = p.parse_args(argv)
    francaise = ANGLAIS.get(a.action, a.action)
    a.langue = a.langue or ("fr" if francaise == a.action else "en")
    a.action = francaise
    if a.action == "valider":
        rap = valider(a.fichier.read_bytes(), a.langue, a.fichier.name, france=a.france)
        if a.format == "json":
            print(json.dumps(rap, ensure_ascii=False, indent=1))
        elif a.format == "html":
            if a.marque and not _cle()[0]:
                print("La marque blanche demande une clé commerciale (FACTURKIT_CLE).", file=sys.stderr); return 3
            print(rapport_html(rap, a.marque))
        else:
            print(f"{a.fichier.name} : {rap['verdict_libelle']} ({rap['format']}, {rap['profil']})")
            for x in rap["constats"]:
                print(f"  [{_gravite(x, a.langue)}] {x['code']} : {x['message']}")
        return {"valide": 0, "invalide": 1}.get(rap["verdict"], 2)
    if a.action == "lot":
        from .lot import valider_lot
        try:
            print(json.dumps(valider_lot(a.dossier, a.sortie, a.langue, _cle()[0]), ensure_ascii=False))
        except PermissionError as e:
            print(e, file=sys.stderr); return 3
        return 0
    if a.action == "convertir":
        from . import _international as inter
        print(json.dumps([str(x) for x in inter.convert(a.fichiers, a.sortie)], ensure_ascii=False)); return 0
    if a.action == "profils":
        for x in PROFILS:
            print(f"{x['etat']:<18} {x['format']} — {x['preuve']}")
        return 0
    if a.action == "licence":
        from .licence import verifier
        ok, info = verifier(a.cle)
        print(json.dumps({"valide": ok, "detail": info}, ensure_ascii=False)); return 0 if ok else 1
    if a.action == "ressources":
        if a.installer_depuis:
            print(json.dumps(ressources.installer(a.installer_depuis, a.sommes), ensure_ascii=False))
        if a.telecharger:
            try:
                print(json.dumps(ressources.telecharger(), ensure_ascii=False))
            except (ConnectionError, ValueError) as e:
                print(e, file=sys.stderr); return 1
        for x in ressources.etat():
            print(f"{'ok ' if x['present'] else 'ABSENT'} {x['composant']} — {x['role']}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
