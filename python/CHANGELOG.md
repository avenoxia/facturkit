# Historique

## 0.1.5

- Rapports en anglais et en allemand : le texte de la règle officielle est affiché dans le message, avec les titres et la mention traduits.
- Commandes anglaises : `validate`, `batch`, `convert`, `profiles`, `license`, `resources`, en anglais par défaut. Les commandes françaises ne changent pas.

## 0.1.4

- Clé publique de production pour vérifier les licences commerciales, et texte de la licence clarifié.
- `facturkit ressources --telecharger` (ou `--download`) installe les règles officielles EN 16931 (CEN 1.3.17) et XRechnung (KoSIT, 31/08/2026), après contrôle de leur empreinte.

## 0.1.3

- Factur-X : l'identifiant légal écrit est le SIREN (9 chiffres, schéma 0002), même si un SIRET est fourni.
- saxonche : les versions concernées par l'alerte de sécurité de l'éditeur sont exclues.
- Mode d'emploi en anglais et en français, avec un exemple complet et la liste des règles à installer.

## 0.1.2

- Générateur PDF Factur-X (PDF/A-3) : police incluse, factures longues sur plusieurs pages ; schémas lisibles sous Windows malgré les chemins longs.
- Distribution wheel et sdist, vérification des versions par étiquette et Trusted Publishing.
