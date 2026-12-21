"""Serveur HTTP (bibliothèque standard) : page gratuite, API JSON à clés, quotas. Écoute sur 127.0.0.1 par défaut ; aucun stockage de fichier."""
import json, os, sys, threading
from email import message_from_bytes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from . import MENTION, VERSION, briques, cles, moteur
from .texte import rapport_texte

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "web")
LECTURES = threading.BoundedSemaphore(4)  # corps de requête lus en même temps (mémoire bornée : 4 x ~51 Mo au pire)
CORPS_MAX = moteur.TAILLE_MAX * 5 + 1024 * 1024
_simultanes = threading.BoundedSemaphore(int(os.environ.get("VALIDFACTURE_SIMULTANES", 2)))
ENTETES = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY", "Cache-Control": "no-store",
           "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'"}


def fichiers_multipart(type_contenu, corps):
    msg = message_from_bytes(b"Content-Type: " + type_contenu.encode() + b"\r\n\r\n" + corps)
    sortie = []
    if msg.is_multipart():
        for p in msg.get_payload():
            nom = p.get_filename()
            if nom is not None or p.get_param("name", header="content-disposition") in ("fichier", "fichiers", "file"):
                sortie.append((nom or "facture", p.get_payload(decode=True) or b""))
    return sortie


def etat():
    return {"service": "ValidFacture", "version": VERSION, "mention": MENTION,
            "briques": {"xsd_et_regles_facturx": bool(briques.dossier_facturx()), "regles_en16931_cii": bool(briques.xslt_cen("CII")),
                        "regles_en16931_ubl": bool(briques.xslt_cen("UBL")), "pdfa_verapdf": bool(briques.verapdf())},
            "paiement": "non branché (aucune société) : les plans payants sont attribués manuellement tant que le paiement n'est pas en ligne"}


class Gestionnaire(BaseHTTPRequestHandler):
    magasin = None
    server_version = "ValidFacture"
    timeout = 30  # délai par socket (anti « slowloris »)
    sys_version = ""

    def log_message(self, fmt, *a):  # pas d'adresses IP ni de noms de fichiers dans les journaux
        sys.stderr.write("%s %s\n" % (self.command, urlparse(self.path).path))

    def _envoyer(self, code, corps, type_c="application/json; charset=utf-8", extra=None):
        if not isinstance(corps, bytes):
            corps = (corps if isinstance(corps, str) else json.dumps(corps, ensure_ascii=False)).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", type_c)
        self.send_header("Content-Length", str(len(corps)))
        for k, v in {**ENTETES, **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    _avant_erreur = None

    def _erreur(self, code, message, extra=None):
        if self._avant_erreur:  # recrédit éventuel AVANT la réponse (pas de course avec le client)
            cb, self._avant_erreur = self._avant_erreur, None
            cb()
        self._envoyer(code, {"erreur": message}, extra=extra)

    def _ip(self):
        # Derrière un reverse proxy de confiance (VALIDFACTURE_PROXY_CONFIANCE=1), on lit la dernière adresse de X-Forwarded-For
        # (celle ajoutée par le proxy). Sinon l'en-tête est ignoré (falsifiable).
        if os.environ.get("VALIDFACTURE_PROXY_CONFIANCE") == "1":
            xff = self.headers.get("X-Forwarded-For", "")
            if xff.strip():
                return xff.split(",")[-1].strip()[:64]
        return self.client_address[0]

    def _cle(self):
        a = self.headers.get("Authorization", "")
        if a.lower().startswith("bearer "):
            return a[7:].strip()
        return self.headers.get("X-API-Key", "").strip() or None

    def _corps(self, lot=False):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        maxi = CORPS_MAX if lot else min(CORPS_MAX, moteur.TAILLE_MAX + 1024 * 1024)
        if n < 0 or n > maxi:
            self._erreur(413, "Corps de requête trop volumineux (maximum %d Mo par fichier)." % (moteur.TAILLE_MAX // 1048576))
            return None
        if not LECTURES.acquire(blocking=False):
            self._erreur(503, "Service occupé : réessayez dans quelques secondes.")
            return None
        try:
            return self.rfile.read(n)
        finally:
            LECTURES.release()

    def _fichiers(self, lot=False):
        corps = self._corps(lot)
        if corps is None:
            return None
        tc = self.headers.get("Content-Type", "")
        if tc.startswith("multipart/form-data"):
            try:
                return fichiers_multipart(tc, corps)
            except Exception:
                self._erreur(400, "Requête multipart illisible.")
                return None
        nom = self.headers.get("X-Nom-Fichier", "facture")
        return [(nom, corps)]

    def _rendre(self, resultats, fmt, extra=None):
        if fmt == "texte":
            self._envoyer(200, "\n\n".join(rapport_texte(r) for r in resultats), "text/markdown; charset=utf-8", extra)
        elif len(resultats) == 1 and not self.path.split("?")[0].endswith("/lot"):
            self._envoyer(200, resultats[0], extra=extra)
        else:
            self._envoyer(200, {"resultats": resultats}, extra=extra)

    def _valider(self, fichiers, fmt, extra=None, si_occupe=None):
        if not _simultanes.acquire(blocking=False):
            if si_occupe:
                si_occupe()  # recrédite avant de répondre (pas de course avec le client)
            self._erreur(503, "Service occupé : réessayez dans quelques secondes.", {"Retry-After": "5"})
            return False
        try:
            res = [moteur.valider(d, n) for n, d in fichiers]
        finally:
            _simultanes.release()
        self._rendre(res, fmt, extra)
        return True

    # ----- routes
    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            return self._fichier("index.html", "text/html; charset=utf-8")
        if u.path == "/app.js":
            return self._fichier("app.js", "application/javascript; charset=utf-8")
        if u.path in ("/docs", "/docs.html"):
            return self._fichier("docs.html", "text/html; charset=utf-8")
        if u.path == "/openapi.json":
            return self._fichier("openapi.json", "application/json; charset=utf-8")
        if u.path == "/api/v1/etat":
            return self._envoyer(200, etat())
        if u.path == "/api/v1/usage":
            us = self.magasin.usage(self._cle() or "")
            return self._envoyer(200, us) if us else self._erreur(401, "Clé d'API absente ou invalide.")
        self._erreur(404, "Page inconnue.")

    do_HEAD = do_GET

    def _fichier(self, nom, type_c):
        try:
            with open(os.path.join(WEB, nom), "rb") as f:
                self._envoyer(200, f.read(), type_c)
        except OSError:
            self._erreur(404, "Fichier introuvable.")

    def do_POST(self):
        u = urlparse(self.path)
        fmt = (parse_qs(u.query).get("format") or ["json"])[0]
        if fmt not in ("json", "texte"):
            return self._erreur(400, "format : json ou texte.")
        if u.path == "/api/v1/cles":
            if not self.magasin.limite_jour("cles", self._ip(), cles.CLES_PAR_MOIS_ET_IP, mensuel=True):
                return self._erreur(429, "Une seule clé gratuite par adresse et par mois. Retrouvez votre clé existante ou revenez le mois prochain.")
            cle = self.magasin.creer_cle("gratuit")
            return self._envoyer(201, {"cle": cle, "plan": "gratuit", "quota_mensuel": cles.PLANS["gratuit"]["quota_mensuel"],
                                       "avertissement": "Conservez cette clé : elle n'est affichée qu'une seule fois et ne peut pas être retrouvée."})
        if u.path == "/api/v1/abonnement":
            return self._erreur(503, "Le paiement en ligne n'est pas encore disponible ; le plan gratuit reste utilisable.")
        if u.path == "/gratuit/valider":
            if not self.magasin.limite_jour("web", self._ip(), cles.WEB_PAR_JOUR):
                return self._erreur(429, "Limite gratuite atteinte (%d fichiers par jour). Revenez demain ou utilisez une clé d'API." % cles.WEB_PAR_JOUR)
            rendre = lambda: self.magasin.rembourser_limite("web", self._ip())
            self._avant_erreur = rendre
            f = self._fichiers()
            if f is None:
                return
            if len(f) != 1:
                return self._erreur(400, "Un seul fichier par contrôle sur la page gratuite.")
            return self._valider(f, fmt)
        if u.path in ("/api/v1/valider", "/api/v1/lot"):
            cle = self._cle()
            plan = self.magasin.plan_de(cle)
            if plan is None:
                return self._erreur(401, "Clé d'API absente ou invalide (en-tête Authorization: Bearer <clé>).")
            lot = u.path.endswith("/lot")
            f = self._fichiers(lot)
            if f is None:
                return
            if not f or (not lot and len(f) != 1):
                return self._erreur(400, "Envoyez un fichier (corps brut ou champ multipart « fichier »)." if not lot else "Envoyez au moins un fichier.")
            if len(f) > cles.PLANS[plan]["lot_max"]:
                return self._erreur(400, "Trop de fichiers : maximum %d par requête pour le plan %s." % (cles.PLANS[plan]["lot_max"], plan))
            ok, us = self.magasin.consommer(cle, len(f))
            if not ok:
                return self._erreur(429, "Quota mensuel insuffisant (%d restant(s) sur %d)." % (us["restant"], us["quota"]),
                                    {"X-Quota-Restant": str(us["restant"])})
            try:
                self._valider(f, fmt, {"X-Quota-Restant": str(us["restant"])}, lambda: self.magasin.rembourser(cle, len(f)))
            except Exception:
                self.magasin.rembourser(cle, len(f))
                raise
            return
        self._erreur(404, "Route inconnue.")


def creer_serveur(hote="127.0.0.1", port=8731, magasin=None):
    if hote not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("VALIDFACTURE_AUTORISER_HOTE"):
        raise SystemExit("Par prudence, le serveur n'écoute que sur 127.0.0.1 (placez-le derrière un reverse proxy TLS).")
    Gestionnaire.magasin = magasin or cles.Magasin()
    return ThreadingHTTPServer((hote, port), Gestionnaire)
