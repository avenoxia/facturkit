"""Ligne de commande : valider un fichier, lancer le serveur local, gérer les clés."""
import argparse, json, sys
from . import moteur
from .texte import rapport_texte


def main(argv=None):
    ap = argparse.ArgumentParser(prog="validfacture", description="Contrôle technique de factures électroniques (Factur-X, CII, UBL). Pas une certification.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    v = sp.add_parser("valider", help="valider un ou plusieurs fichiers")
    v.add_argument("fichiers", nargs="+")
    v.add_argument("--format", choices=["texte", "json"], default="texte")
    s = sp.add_parser("serveur", help="page web + API sur 127.0.0.1")
    s.add_argument("--port", type=int, default=8731)
    k = sp.add_parser("cle", help="créer une clé d'API")
    k.add_argument("--plan", default="gratuit")
    p = sp.add_parser("plan", help="changer le plan d'une clé (attribution manuelle tant que le paiement n'est pas branché)")
    p.add_argument("cle")
    p.add_argument("plan")
    a = ap.parse_args(argv)
    if a.cmd == "valider":
        res = []
        for f in a.fichiers:
            try:
                with open(f, "rb") as h:
                    res.append(moteur.valider(h.read(), f))
            except OSError as e:
                print("Erreur : %s" % e, file=sys.stderr)
                return 2
        if a.format == "json":
            print(json.dumps(res if len(res) > 1 else res[0], ensure_ascii=False, indent=2))
        else:
            for r in res:
                print(rapport_texte(r))
        return 1 if any(r["verdict"] in ("non_conforme", "incoherences") for r in res) else 0
    from . import cles
    if a.cmd == "cle":
        print(cles.Magasin().creer_cle(a.plan))
        return 0
    if a.cmd == "plan":
        ok = cles.Magasin().changer_plan(a.cle, a.plan)
        print("plan modifié" if ok else "clé inconnue")
        return 0 if ok else 1
    from .serveur import creer_serveur
    srv = creer_serveur(port=a.port)
    print("ValidFacture sur http://127.0.0.1:%d (Ctrl+C pour arrêter)" % a.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
