# facturkit

Validation de factures électroniques Factur-X, ZUGFeRD, XRechnung, EN 16931 et Peppol BIS Billing 3 (UBL, CII). Rapports FR/EN/DE, lots reprenables, CLI.

Contrôle technique, pas une certification.

Double licence : AGPL-3.0-or-later ou licence commerciale (LICENCE-COMMERCIALE.md).

### Factur-X 1.10
Pour activer les artefacts de validation Factur-X 1.10, placer les cinq dossiers de profils officiels (`0_Factur-X_1.10.0_MINIMUM` à `4_Factur-X_1.10.0_EXTENDED`, avec XSD, XSLT et listes de codes) sous `FACTURKIT_RESSOURCES/facturx-1.10`. Les contrôles indiquent explicitement la version de règles utilisée. Sans ce dossier, le moteur utilise les artefacts du paquet factur-x installé. Les ressources externes sont à installer séparément.
