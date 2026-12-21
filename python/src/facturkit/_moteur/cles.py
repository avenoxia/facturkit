"""Clés d'API, plans et quotas (SQLite local, aucune donnée personnelle : pas d'e-mail, adresses IP seulement hachées avec un sel)."""
import hashlib, hmac, os, secrets, sqlite3, threading, time
from datetime import datetime, timezone

# Hypothèses de prix à tester (PERIMETRE.md) ; le paiement n'est pas branché tant qu'il n'y a pas de société.
PLANS = {
    "gratuit": {"quota_mensuel": 100, "prix_eur_mois": 0, "lot_max": 5},
    "starter": {"quota_mensuel": 2000, "prix_eur_mois": 12, "lot_max": 20},
    "pro": {"quota_mensuel": 10000, "prix_eur_mois": 39, "lot_max": 50},
}
WEB_PAR_JOUR = 20
CLES_PAR_MOIS_ET_IP = 1  # une clé gratuite par adresse et par mois : empêche de multiplier les quotas gratuits
_verrou = threading.Lock()


def _maintenant():
    return datetime.now(timezone.utc)


class Magasin:
    def __init__(self, chemin=None):
        chemin = chemin or os.environ.get("VALIDFACTURE_DB") or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "validfacture.db")
        if chemin != ":memory:":
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
        self.db = sqlite3.connect(chemin, check_same_thread=False)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS cles (empreinte TEXT PRIMARY KEY, plan TEXT NOT NULL, cree TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
          CREATE TABLE IF NOT EXISTS usage (empreinte TEXT, periode TEXT, n INTEGER NOT NULL, PRIMARY KEY (empreinte, periode));
          CREATE TABLE IF NOT EXISTS limites (cle TEXT, jour TEXT, n INTEGER NOT NULL, PRIMARY KEY (cle, jour));
          CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);""")
        r = self.db.execute("SELECT v FROM meta WHERE k='sel'").fetchone()
        if r is None:
            self.db.execute("INSERT INTO meta VALUES ('sel', ?)", (secrets.token_hex(16),))
            self.db.commit()
            r = self.db.execute("SELECT v FROM meta WHERE k='sel'").fetchone()
        self.sel = r[0].encode()

    # --- clés
    @staticmethod
    def empreinte(cle):
        return hashlib.sha256(cle.encode()).hexdigest()

    def creer_cle(self, plan="gratuit"):
        if plan not in PLANS:
            raise ValueError("plan inconnu : %s" % plan)
        cle = "vf_" + secrets.token_hex(16)
        with _verrou:
            self.db.execute("INSERT INTO cles VALUES (?,?,?,1)", (self.empreinte(cle), plan, _maintenant().isoformat(timespec="seconds")))
            self.db.commit()
        return cle

    def plan_de(self, cle):
        if not cle:
            return None
        r = self.db.execute("SELECT plan, active FROM cles WHERE empreinte=?", (self.empreinte(cle),)).fetchone()
        return r[0] if r and r[1] else None

    def changer_plan(self, cle, plan):
        if plan not in PLANS:
            raise ValueError("plan inconnu")
        with _verrou:
            n = self.db.execute("UPDATE cles SET plan=? WHERE empreinte=?", (plan, self.empreinte(cle))).rowcount
            self.db.commit()
        return n == 1

    def revoquer(self, cle):
        with _verrou:
            n = self.db.execute("UPDATE cles SET active=0 WHERE empreinte=?", (self.empreinte(cle),)).rowcount
            self.db.commit()
        return n == 1

    # --- quotas
    def usage(self, cle):
        plan = self.plan_de(cle)
        if plan is None:
            return None
        periode = _maintenant().strftime("%Y-%m")
        r = self.db.execute("SELECT n FROM usage WHERE empreinte=? AND periode=?", (self.empreinte(cle), periode)).fetchone()
        quota = PLANS[plan]["quota_mensuel"]
        n = r[0] if r else 0
        return {"plan": plan, "periode": periode, "utilise": n, "quota": quota, "restant": max(0, quota - n)}

    def consommer(self, cle, n=1):
        """Retire n validations du quota mensuel. Retourne (ok, usage) ; n'est pas débité si le quota ne suffit pas."""
        with _verrou:
            u = self.usage(cle)
            if u is None:
                return False, None
            if u["utilise"] + n > u["quota"]:
                return False, u
            self.db.execute("INSERT INTO usage VALUES (?,?,?) ON CONFLICT(empreinte, periode) DO UPDATE SET n = n + ?",
                            (self.empreinte(cle), u["periode"], n, n))
            self.db.commit()
        u["utilise"] += n
        u["restant"] -= n
        return True, u

    def rembourser(self, cle, n=1):
        with _verrou:
            self.db.execute("UPDATE usage SET n = MAX(0, n - ?) WHERE empreinte=? AND periode=?", (n, self.empreinte(cle), _maintenant().strftime("%Y-%m")))
            self.db.commit()

    def rembourser_limite(self, nature, ip):
        h = hmac.new(self.sel, (nature + "|" + ip).encode(), "sha256").hexdigest()
        with _verrou:
            self.db.execute("UPDATE limites SET n = MAX(0, n - 1) WHERE cle=? AND jour=?", (h, _maintenant().strftime("%Y-%m-%d")))
            self.db.commit()

    def limite_jour(self, nature, ip, maxi, mensuel=False):
        """Compteur journalier par adresse IP hachée (non réversible, sel local). Retourne True si autorisé."""
        h = hmac.new(self.sel, (nature + "|" + ip).encode(), "sha256").hexdigest()
        jour = _maintenant().strftime("%Y-%m" if mensuel else "%Y-%m-%d")
        with _verrou:
            self.db.execute("DELETE FROM limites WHERE jour < ? AND length(jour) = ?", (jour, len(jour)))
            r = self.db.execute("SELECT n FROM limites WHERE cle=? AND jour=?", (h, jour)).fetchone()
            if r and r[0] >= maxi:
                self.db.commit()
                return False
            self.db.execute("INSERT INTO limites VALUES (?,?,1) ON CONFLICT(cle, jour) DO UPDATE SET n = n + 1", (h, jour))
            self.db.commit()
        return True
