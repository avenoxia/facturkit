"""Validation par lots, reprenable : un journal JSONL (une ligne par fichier, clé = SHA-256) permet d'interrompre et de reprendre
sans refaire les fichiers déjà traités. Sorties : resultats.csv et synthese.json."""
import csv, hashlib, json
from pathlib import Path

from .api import valider

EXTENSIONS = {".pdf", ".xml"}
LIMITE_COMMUNAUTAIRE = 100  # au-delà, une clé commerciale est demandée (fonction premium « gros lots »)


def fichiers(dossier):
    return sorted(p for p in Path(dossier).rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONS)


def valider_lot(dossier, sortie, langue="fr", cle_valide=False, limite=LIMITE_COMMUNAUTAIRE, arret_apres=None):
    sortie = Path(sortie); sortie.mkdir(parents=True, exist_ok=True)
    liste = fichiers(dossier)
    if len(liste) > limite and not cle_valide:
        raise PermissionError(f"{len(liste)} fichiers : l'édition communautaire traite {limite} fichiers par lot ; une clé commerciale lève la limite.")
    journal = sortie / "journal.jsonl"
    faits = {}
    if journal.exists():
        for ligne in journal.read_text(encoding="utf-8").splitlines():
            if ligne.strip():
                x = json.loads(ligne); faits[x["sha256"]] = x
    traites = 0
    with journal.open("a", encoding="utf-8") as j:
        for f in liste:
            octets = f.read_bytes()
            h = hashlib.sha256(octets).hexdigest()
            if h in faits:
                continue
            if arret_apres is not None and traites >= arret_apres:
                break  # simulation d'interruption (tests)
            r = valider(octets, langue, f.name)
            x = {"fichier": str(f.relative_to(dossier)), "sha256": h, "format": r["format"], "profil": r["profil"], "verdict": r["verdict"],
                 "erreurs": sum(1 for c in r["constats"] if c["gravite"] == "erreur"), "codes": sorted({c["code"] for c in r["constats"] if c["gravite"] == "erreur"})}
            j.write(json.dumps(x, ensure_ascii=False) + "\n"); j.flush()
            faits[h] = x; traites += 1
    lignes = sorted(faits.values(), key=lambda x: x["fichier"])
    with (sortie / "resultats.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["fichier", "format", "profil", "verdict", "erreurs", "codes"])
        for x in lignes:
            w.writerow([x["fichier"], x["format"], x["profil"], x["verdict"], x["erreurs"], " ".join(x["codes"])])
    synth = {"fichiers": len(lignes), "traites_cette_fois": traites}
    for x in lignes:
        synth[x["verdict"]] = synth.get(x["verdict"], 0) + 1
    (sortie / "synthese.json").write_text(json.dumps(synth, ensure_ascii=False, indent=1), encoding="utf-8")
    return synth
