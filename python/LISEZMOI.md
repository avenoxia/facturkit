# facturkit

Create Factur-X PDFs and check electronic invoices on your own computer. Nothing is uploaded.

Formats: Factur-X / ZUGFeRD 2.x, XRechnung 3.0, EN 16931 (CII and UBL), Peppol BIS Billing 3. Reports in English, French and German.

This is a technical check, not a certification. [Mode d'emploi en français plus bas.](#en-français)

## Create a Factur-X PDF

```sh
pip install "facturkit[pdf]"
```

```python
from facturkit import pdfgen

invoice = {
    "numero": "2026-001",
    "date": "2026-12-26",
    "vendeur": {"nom": "Example Seller", "siret": "73282932000074", "tva": "FR44732829320",
                "adresse": {"rue": "1 rue du Test", "cp": "75001", "ville": "Paris", "pays": "FR"}},
    "acheteur": {"nom": "Example Buyer",
                 "adresse": {"rue": "2 rue du Test", "cp": "69001", "ville": "Lyon", "pays": "FR"}},
    "lignes": [{"nom": "Consulting", "qte": "2", "prix": "50.00", "tva": "20"}],
    "paiement": {"iban": "FR7630006000011234567890189", "echeance": "2027-01-26"},
}
pdf, xml = pdfgen.generer_pdf(invoice, "EN16931", "en")
open("invoice.pdf", "wb").write(pdf)
```

Profiles: `MINIMUM`, `BASICWL`, `BASIC`, `EN16931`, `EXTENDED`. Languages: `en`, `fr`, `de`. Totals and VAT are calculated for you.

## Check an invoice

```sh
facturkit --langue en valider invoice.pdf
facturkit --langue en valider invoice.xml --format json
facturkit --langue en lot folder results
```

```python
import facturkit
report = facturkit.valider(open("invoice.pdf", "rb").read(), "en")
print(report["verdict"])   # valide, invalide or non_verifiable
```

Exit codes: 0 valid, 1 invalid, 2 could not be fully checked.

## Install the official rules

**Without them, facturkit finds errors but never says "valid": the answer is "not verifiable".** They are published by other organisations and are not included.

For Factur-X, ZUGFeRD, EN 16931 and XRechnung, one command downloads the CEN and KoSIT files (4 MB, fixed versions, checksums verified):

```
facturkit ressources --download
```

For the rest, put the files in `~/.local/share/facturkit`, or in the folder named by `FACTURKIT_RESSOURCES`. `facturkit ressources` shows what is missing.

| To check | Install |
|---|---|
| Factur-X, ZUGFeRD, EN 16931 | `briques/cen-cii` and `briques/cen-ubl`: CEN EN 16931 validation files |
| Factur-X 1.10 | `facturx-1.10`: the five official profile folders |
| PDF/A-3 | Java 11 or later, veraPDF, and `VERAPDF` set to its program |
| XRechnung | `configuration.zip`: KoSIT validator configuration for XRechnung |
| Peppol BIS Billing 3 | `configuration.zip`, and the two compiled files in `peppol/` |
| CII to UBL conversion | `cii2ubl.jar` and Java |

`facturkit ressources --installer-depuis FOLDER` copies them from a folder you prepared. Nothing is downloaded unless you ask for it, and no invoice is ever sent.

## Limits

- The community edition checks folders of up to 100 files.
- French reform rules (BR-FR) are optional and partly covered. Other national rules are not included.
- A valid result does not guarantee that a platform or a customer will accept the invoice.

## Licence

AGPL-3.0-or-later, or a commercial licence: see `LICENCE-COMMERCIALE.md`.

---

## En français

facturkit crée des PDF Factur-X et contrôle les factures électroniques sur votre ordinateur. Rien n'est envoyé. C'est un contrôle technique, pas une certification.

- Créer : `pip install "facturkit[pdf]"`, puis l'exemple Python ci-dessus avec la langue `"fr"`.
- Contrôler : `facturkit valider facture.pdf`, ou `facturkit lot dossier resultats` pour un dossier.
- Codes de retour : 0 valide, 1 invalide, 2 contrôle incomplet.
- **Sans les règles officielles, l'outil signale des erreurs mais ne répond jamais « valide ».** `facturkit ressources --telecharger` installe celles du CEN et de KoSIT (Factur-X, EN 16931, XRechnung) ; pour le reste, voir le tableau ci-dessus.
- Le SIREN est écrit à partir du SIRET fourni.
- Limites : règles françaises BR-FR facultatives et partielles ; un résultat valide ne garantit pas l'acceptation par une plateforme.
