"""Clés de licence commerciale vérifiées hors ligne (signature Ed25519, RFC 8032, implémentation Python pure, sans dépendance).
Format : base64url(JSON) "." base64url(signature). L'édition communautaire (AGPL) n'a besoin d'aucune clé."""
import base64, hashlib, json
from datetime import date

CLE_PUBLIQUE = "dJhLqk1tyero-11T7PXuVHELzlcEFry-fJoYvsPuHl4"  # écrite par outils/emettre_cle.py --initialiser (clé de TEST à remplacer avant vente)

CLES_PUBLIQUES_SUPPLEMENTAIRES = ()  # rotation : clés publiques de production encore valides

p = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
d = -121665 * pow(121666, p - 2, p) % p
I = pow(2, (p - 1) // 4, p)


def _H(m):
    return hashlib.sha512(m).digest()


def _xrecover(y):
    xx = (y * y - 1) * pow(d * y * y + 1, p - 2, p)
    x = pow(xx, (p + 3) // 8, p)
    if (x * x - xx) % p:
        x = x * I % p
    if x % 2:
        x = p - x
    return x


By = 4 * pow(5, p - 2, p) % p
B = (_xrecover(By), By, 1, _xrecover(By) * By % p)


def _add(P, Q):
    A, Bb = (P[1] - P[0]) * (Q[1] - Q[0]) % p, (P[1] + P[0]) * (Q[1] + Q[0]) % p
    C, D = 2 * P[3] * Q[3] * d % p, 2 * P[2] * Q[2] % p
    E, F, G, Hh = Bb - A, D - C, D + C, Bb + A
    return (E * F % p, G * Hh % p, F * G % p, E * Hh % p)


def _mul(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _enc(P):
    zi = pow(P[2], p - 2, p)
    x, y = P[0] * zi % p, P[1] * zi % p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _dec(s):
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    if y >= p:
        raise ValueError("point invalide")
    x = _xrecover(y)
    if (x & 1) != sign:
        x = p - x
    P = (x, y, 1, x * y % p)
    if (-x * x + y * y - 1 - d * x * x * y * y) % p:
        raise ValueError("point hors courbe")
    return P


def _eq(P, Q):
    return (P[0] * Q[2] - Q[0] * P[2]) % p == 0 and (P[1] * Q[2] - Q[1] * P[2]) % p == 0


def _secret(sk):
    h = _H(sk)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def publique(sk):
    return _enc(_mul(_secret(sk)[0], B))


def signer(sk, m):
    a, prefix = _secret(sk)
    A = _enc(_mul(a, B))
    r = int.from_bytes(_H(prefix + m), "little") % L
    R = _enc(_mul(r, B))
    k = int.from_bytes(_H(R + A + m), "little") % L
    return R + int.to_bytes((r + k * a) % L, 32, "little")


def verifier_signature(pk, m, sig):
    if len(sig) != 64 or len(pk) != 32:
        return False
    try:
        R, A = _dec(sig[:32]), _dec(pk)
    except ValueError:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= L:
        return False
    k = int.from_bytes(_H(sig[:32] + pk + m), "little") % L
    return _eq(_mul(s, B), _add(R, _mul(k, A)))


def _b64d(t):
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def b64e(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def identifiant_cle(cle_publique):
    """Empreinte SHA-256 de la clé publique brute, identifiant signé par l'émetteur."""
    return hashlib.sha256(_b64d(cle_publique)).hexdigest()


def verifier(cle, aujourdhui=None, cle_publique=None):
    """Renvoie (valide, données ou motif). Les anciennes licences utilisent la clé active."""
    try:
        charge, sig = cle.strip().split(".")
        brut = _b64d(charge)
        data = json.loads(brut)
        if not isinstance(data, dict):
            raise ValueError("charge")
        active = cle_publique or CLE_PUBLIQUE
        autorisees = (active,) if cle_publique else (active, *CLES_PUBLIQUES_SUPPLEMENTAIRES)
        cles = {identifiant_cle(pk): pk for pk in autorisees}
        kid = data.get("kid", identifiant_cle(active))
        if not isinstance(kid, str) or kid not in cles:
            return False, "identifiant de clé inconnu"
        pk = _b64d(cles[kid])
        signature = _b64d(sig)
    except (ValueError, TypeError, AttributeError):
        return False, "format de clé invalide"
    if not verifier_signature(pk, brut, signature):
        return False, "signature invalide"
    if data.get("produit") != "facturkit":
        return False, "clé d'un autre produit"
    try:
        expiration = date.fromisoformat(data.get("expire", ""))
    except (ValueError, TypeError):
        return False, "date d'expiration invalide"
    if (aujourdhui or date.today()) > expiration:
        return False, "clé expirée"
    return True, data
