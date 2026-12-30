# data/

Petits jeux de données utilisés par le poly, les slides et les TP. Les figures
sont produites par du code à partir de ces fichiers, jamais collées à la main.

## Règles

- **Le dépôt deviendra public** : n'y verser que des données redistribuables.
  - ODRÉ et éCO2mix (RTE) : Licence Ouverte, redistribuables.
  - ENTSO-E Transparency : réutilisation confirmée par l'auteur (26 décembre 2026), source à citer.
  - EPEX, EEX : licence commerciale, **jamais** dans le dépôt.
- Gros volumes : un script de téléchargement plutôt qu'un fichier versionné.
  Les fichiers téléchargés vont dans `data/telechargements/`, ignoré par git.
- Chaque jeu de données est documenté ci-dessous : source, date, traitements, licence.

## Jeux de données

### `exemple/merit-order-illustratif.csv`

- **Contenu** : capacité (GW) et coût variable (€/MWh) de six filières.
- **Source** : valeurs illustratives du TP 01 (dépôt Cours-EcoElec), capacités converties de MW en GW.
- **Usage** : module d'exemple uniquement. Ce n'est pas le système stylisé commun
  (« fil rouge »), qui reste à définir.
- **Licence** : CC BY-SA 4.0.

### `consommation/conso-electricite-secteur.csv`

- **Contenu** : consommation finale d'électricité en France par secteur
  (résidentiel, tertiaire, industrie, agriculture, non affecté), en TWh, de 2012 à 2024.
- **Source** : ODRÉ, jeu « Consommation départementale annuelle », construit à partir
  des données locales de consommation du SDES (réseaux RTE, Enedis, entreprises
  locales de distribution, EDF-SEI pour les outre-mer).
- **Traitements** : somme des départements par année et par secteur, MWh → TWh
  (`consommation/telecharger.py` régénère le fichier).
- **Précautions** : consommation livrée aux sites, hors pertes et hors secteur
  de l'énergie, donc inférieure à la consommation nationale publiée par RTE
  (environ 410 TWh contre 449 TWh en 2024). Rupture de série en 2018 (une partie
  du résidentiel reclassée en tertiaire) : comparer les années avec prudence.
- **Licence** : Licence Ouverte v2.0 (Etalab).

### `mix/mix-france.csv`

- **Contenu** : capacité installée au 31 décembre (GW) et production annuelle (TWh)
  par filière en France, de 2012 à la dernière année publiée.
- **Source** : RTE, jeux ODRÉ « Parc national annuel de production par filière » et
  « Production nationale annuelle par filière ». Toutes installations raccordées aux
  réseaux publics (RTE, Enedis, EDF SEI, entreprises locales de distribution).
- **Traitements** : MW → GW ; fioul et charbon regroupés (« charbon-fioul »)
  ; `mix/telecharger.py` régénère le fichier.
- **Précautions** : RTE a recalculé l'autoconsommation photovoltaïque ; le parc et
  la production solaires de 2022 à 2024 ont été revus à la hausse. Les données de la
  dernière année peuvent encore être révisées.
- **Licence** : Licence Ouverte v2.0 (Etalab).

### `acteurs/marche-detail-electricite.csv`

- **Contenu** : indicateurs du marché de détail de l'électricité au 30 juin 2026 :
  sites et consommation, parts des offres de marché et des fournisseurs alternatifs,
  sites résidentiels aux tarifs réglementés, nombre de fournisseurs.
- **Source** : CRE, *Observatoire des marchés de détail, deuxième trimestre 2026*
  (30 septembre 2026), synthèse et figures 4 et 5 ; saisie manuelle.
- **Précautions** : `fournisseurs_residentiels_min` compte les fournisseurs engagés
  dans les lignes directrices de la CRE et actifs auprès des résidentiels (75, plus de
  98 % des clients) : c'est un minimum. Les parts sont arrondies par la CRE.
- **Mise à jour** : chaque trimestre, depuis l'observatoire suivant.

### `acteurs/production-par-acteur.csv`

- **Contenu** : production 2025 en France des principaux producteurs identifiables
  (EDF nucléaire, EDF hydraulique, CNR), en TWh. Le reste de la production
  (« autres producteurs ») se calcule par différence avec `mix/mix-france.csv`.
- **Sources** : EDF, communiqué des résultats annuels 2025 (25 février 2026) ;
  CNR, bilan 2025 rapporté par la presse (*LyonMag*, 2026) ; RTE pour le total.
  Saisie manuelle.
- **Précautions** : chiffres communiqués par les entreprises. La production éolienne,
  solaire et thermique d'EDF en France n'est pas publiée séparément (le chiffre
  « éolien et solaire » d'EDF couvre le groupe, hors de France compris) : elle est
  comptée dans « autres producteurs », ce qui sous-estime la part d'EDF.

### `consommation/courbe-charge-2025.csv`

- **Contenu** : consommation nationale horaire en 2025 (GW, heure locale de Paris).
- **Source** : RTE, « Données éCO2mix nationales consolidées et définitives » (ODRÉ).
- **Traitements** : pas de 15 ou 30 minutes moyenné par heure, MW → GW ;
  `consommation/telecharger_courbe.py ANNÉE` régénère le fichier. L'heure du passage
  à l'heure d'été n'existe pas (8 759 heures).
- **Licence** : Licence Ouverte v2.0 (Etalab).

### `consommation/temperature-2025.csv`

- **Contenu** : température moyenne quotidienne de la France métropolitaine en 2025 (°C).
- **Sources** : Météo-France, « Données climatologiques de base - quotidiennes »
  (data.gouv.fr), champ TNTXM ; pondération : consommation électrique résidentielle et
  tertiaire par département (SDES, via ODRÉ).
- **Traitements** : moyenne des stations de chaque département (stations de plus de
  800 m exclues), puis moyenne des départements pondérée par leur consommation
  résidentielle et tertiaire. `consommation/telecharger_temperature.py ANNÉE` régénère
  le fichier (fichiers Météo-France mis en cache dans `data/telechargements/`).
- **Précautions** : construction propre au cours, proche dans l'esprit de la
  température de référence de RTE mais pas identique.
- **Licence** : Licence Ouverte v2.0 (Etalab).

### `consommation/thermosensibilite-rte.csv`

- **Contenu** : thermosensibilité hivernale de la consommation française publiée par RTE
  (2,4 GW par degré perdu en vague de froid).
- **Source** : RTE, *L'équilibre offre-demande d'électricité pour l'hiver 2021-2022*
  (novembre 2021), entrée `rte-hiver-2021-2022` de `commun/biblio.bib` ; saisie manuelle.
- **Précautions** : chiffre de référence repris par RTE d'un bilan à l'autre depuis
  2017 ; pas de valeur plus récente trouvée dans les publications de 2025-2026.

### `couts/prix-gaz-co2.csv`

- **Contenu** : prix annuels publiés par la CRE, 2022 à 2025 : gaz naturel au PEG
  (`gaz_eur_mwh`, €/MWh de gaz, moyenne des prix *day-ahead*) et quota de CO₂
  (`co2_eur_t`, €/t, moyenne du contrat de référence de décembre de l'année), avec le
  minimum et le maximum de l'année pour le CO₂ (`co2_min`, `co2_max`), et l'écart
  moyen entre le TTF et le PEG *day-ahead* (`ecart_ttf_peg`, €/MWh).
- **Sources** : CRE, *La surveillance et le fonctionnement des marchés de gros de
  l'électricité et du gaz naturel*, rapports 2022 (§ 3 p. 31 : CO₂ 81,3 €/t, maximum
  98 €/t le 19 août, gaz 98,1 €/MWh), 2023 (p. 33 : CO₂ 85,3 €/t entre 66,4 et
  100,3), 2024 (p. 84 : CO₂ 66,5 €/t entre 52,4 et 77,5) et 2025 (rapport n° 2026-07,
  synthèse p. 13, p. 64 et annexe : CO₂ 74,9 €/t entre 61,1 et 88,5, gaz 2023-2025).
  Entrée `cre-surveillance-2025` de `commun/biblio.bib`. Saisie manuelle.
- **Précautions** : gaz 2023 révisé de 38,8 (rapport 2023) à 38,9 €/MWh (rapport
  2025), valeur la plus récente retenue. Minimum 2022 du CO₂ non publié (« sous la
  barre des 60 € »). Prix sources EEX, ICE et Argus, publiés sous forme agrégée par
  la CRE seulement : aucune série quotidienne ou mensuelle du quota sous licence ouverte.
- **Mise à jour** : chaque année, depuis le rapport de surveillance suivant.

### `couts/prix-gaz-ttf-mensuel.csv`

- **Contenu** : prix mensuel du gaz naturel en Europe, d'avril 2015 au dernier mois
  publié : `gaz_usd_mmbtu` ($/mmbtu), `usd_par_eur`, `gaz_eur_mwh` (€/MWh PCS).
- **Sources** : Banque mondiale, *Commodity Price Data* (Pink Sheet), série « Natural
  gas, Europe », TTF néerlandais depuis avril 2015, CC BY 4.0. BCE, taux de change
  EUR/USD mensuel moyen (série EXR.M.USD.EUR.SP00.A).
- **Traitements** : conversion $/mmbtu → €/MWh (1 mmbtu = 0,293071 MWh), au taux du
  mois. `couts/telecharger.py` régénère le fichier (`uv run data/couts/telecharger.py`).
  L'adresse du classeur de la Banque mondiale change chaque année.
- **Précautions** : la Banque mondiale ne précise pas le contrat (*day-ahead* ou mois
  suivant). Ses moyennes annuelles sont plus proches du contrat du mois suivant :
  132 €/MWh en 2022, contre 120 €/MWh pour le TTF *day-ahead* (PEG *day-ahead* plus
  écart TTF-PEG, CRE). Écart de l'ordre de 1 €/MWh avec les moyennes PEG de la CRE (hub
  différent), sauf en 2022 où le PEG a coté en moyenne 22,3 €/MWh sous le TTF (CRE,
  rapport 2022).

### `couts/prix-co2-trimestriel.csv`

- **Contenu** : prix trimestriel moyen du quota européen de CO₂ (EUA), en €/t, du
  premier trimestre 2009 au dernier trimestre observé (`trimestre`, `co2_eur_t`).
- **Source** : Banque centrale européenne, hypothèses techniques des projections
  macroéconomiques des services de l'Eurosystème (jeu de données MPD, série
  `MPD.Q.U2.ETS.E.S26.0000`, projections de septembre 2026). Réutilisation libre avec
  mention de la source (politique de réutilisation des statistiques de la BCE).
  `couts/telecharger_co2.py` régénère le fichier (`uv run data/couts/telecharger_co2.py`).
- **Précautions** : chaque exercice de projection publie une nouvelle version de la
  série (constante `VINTAGE` du script). Les trimestres projetés (statut « F ») sont
  écartés. Moyennes annuelles proches de celles de la CRE (`prix-gaz-co2.csv`) : 80,9
  contre 81,3 €/t en 2022, 83,6 contre 85,3 en 2023. Pas de données avant 2009 (phase 1
  du marché, 2005-2007, aux quotas non reportables).

### `couts/centrales-gaz.csv` et `couts/gaz-naturel.csv`

- **Contenu** : rendement sur pouvoir calorifique inférieur (`rendement_pci`) et coût
  variable d'exploitation et de maintenance (VOM, €/MWh électrique) des CCG et des TAC.
  Constantes du gaz naturel : facteur d'émission (tCO₂/MWh PCI) et rapport PCI/PCS.
  `pyelec.dispatch.load_gas_plants` en déduit rendement et facteur d'émission par
  MWh PCS, l'unité des prix du gaz.
- **Sources** :
  - rendements (55 % et 35 %) : CRE, rapport de surveillance 2025, note 85 p. 77,
    « rendement théorique », base non précisée, lue ici en PCI (convention usuelle) ;
  - facteur d'émission : GIEC, lignes directrices 2006, vol. 2, tableau 1.4,
    56 100 kgCO₂/TJ PCI, soit 0,202 tCO₂/MWh PCI (`giec-2006-energie`) ;
  - rapport PCI/PCS de 0,9 : ADEME, Base Carbone, combustion du gaz naturel
    0,181 kgCO₂e/kWh PCS et 0,201 kgCO₂e/kWh PCI (`ademe-base-carbone`) ;
  - VOM : ENTSO-E, *ERAA 2024, Annex 1: Assumptions*, tableau 15 (CCGT 2,3 à
    2,7 €/MWh, milieu de fourchette retenu, OCGT 2,4 €/MWh), `entsoe-eraa-2024-hypotheses`.
- **Précautions** : la CRE retient 0,198 tCO₂ par MWh de gaz avec un rendement de
  55 %, sans préciser la base. Le cours travaille en base cohérente (tout par MWh PCS),
  d'où un coût variable plus élevé d'environ 8 % que celui de la CRE. Une centrale
  réelle s'écarte des valeurs de référence selon son âge, sa charge et ses démarrages.

### `exemple/parc-court-terme.csv` et `exemple/demande-court-terme.csv`

- **Contenu** : parc illustratif du module court terme, capacité disponible (GW) de
  huit paliers (renouvelables, fil de l'eau, nucléaire, lacs à valeur d'usage moyenne,
  CCG, stations de transfert d'énergie par pompage ou STEP, lacs à valeur d'usage
  haute, TAC) et valeur d'usage (€/MWh) de ceux qui
  n'achètent pas de combustible. Le coût variable des CCG et des TAC est calculé
  depuis `couts/`.
  Demande illustrative pour deux situations : usages non flexibles (GW, valorisés
  à la VOLL) et largeur de la partie flexible (GW).
- **Source** : valeurs choisies pour l'exemple, ordres de grandeur d'une heure
  d'hiver en France sans prétention de réalisme. Les valeurs d'usage du nucléaire et
  des lacs et des STEP ne sont pas calculées : celles des lacs sont choisies juste sous
  le coût variable des CCG (valeur moyenne) et des TAC (valeur haute), celle des STEP
  entre les deux, ordre vérifié par
  `tests/test_dispatch.py` à chaque mise à jour des prix du gaz et du CO₂.
- **Licence** : CC BY-SA 4.0.

### `exemple/ordres-bourse.csv`

- **Contenu** : six ordres élémentaires d'une enchère illustrative (sens, volume en
  MW, prix limite en €/MWh : maximal à l'achat, minimal à la vente).
- **Source** : valeurs choisies pour l'exemple (un vendeur servi en partie).
- **Licence** : CC BY-SA 4.0.

### `exemple/stockage-moyens.csv`, `exemple/stockage-batterie.csv` et `exemple/stockage-demande.csv`

- **Contenu** : trois cas de formation des prix avec un stockage, sur douze heures.
  Moyens : capacité (GW) et coût variable (€/MWh) de deux moyens de production et d'un
  effacement. Batterie : puissance (GW), énergie (GWh), rendement aller-retour.
  Demande : demande horaire (GW) de chaque cas.
- **Source** : valeurs choisies pour l'exemple, reprises d'un cours antérieur de
  l'auteur (CentraleSupélec). Dispatch et prix calculés par `pyelec.storage`.
- **Licence** : CC BY-SA 4.0.

### `exemple/interconnexion-parc.csv` et `exemple/interconnexion-cas.csv`

- **Contenu** : deux pays reliés par une interconnexion. Parc : moyens de production
  de chaque pays (capacité en unités arbitraires, coût variable en €/MWh). Cas :
  demande de chaque pays et capacité d'échange (mêmes unités), pour les pays isolés,
  une interconnexion saturée et une interconnexion non saturée.
- **Source** : valeurs choisies pour l'exemple, reprises d'un cours antérieur de
  l'auteur (CentraleSupélec). Prix, flux et rente de congestion calculés par
  `pyelec.interconnection`.
- **Licence** : CC BY-SA 4.0.

### `exemple/portefeuille-bourse.csv`

- **Contenu** : portefeuille illustratif d'un acteur sur la bourse, pour un quart
  d'heure : un parc éolien et un cycle combiné (puissance disponible en MW), et la
  demande de ses clients quand il est aussi fournisseur (ligne `demande`). Coût
  variable de l'éolien nul, celui du cycle combiné calculé depuis `couts/`.
- **Source** : valeurs choisies pour l'exemple, d'après la logique des exemples
  charbon et gaz d'un cours antérieur de l'auteur.
- **Licence** : CC BY-SA 4.0.

### `exemple/parc-solaire.csv`

- **Contenu** : coûts du solaire photovoltaïque au sol pour l'étude de cas « EnR et
  investissement », mêmes colonnes que `exemple/parc-long-terme.csv` : investissement
  (900 €/kW), coûts fixes d'exploitation (22,5 €/kW/an), durée de vie (30 ans), taux
  d'actualisation (7 %, celui des filières thermiques), coût variable nul.
- **Source** : CRE, *État des lieux des appels d'offres PPE2* (rapport n° 2026-01,
  15 janvier 2026), p. 15-16, projets au sol retenus jusqu'en juin 2025 : CAPEX
  « proche de 900 €/kWc », OPEX de 20 à 25 €/kWc/an (milieu de la fourchette retenu).
  Entrée `cre-ao-ppe2-2026` de `commun/biblio.bib`. Saisie manuelle.
- **Précautions** : coûts déclarés par les candidats aux appels d'offres, en €/kWc
  (puissance crête), assimilés ici à des €/kW. Durée de vie de 30 ans retenue pour le
  cours (le contrat de soutien dure 20 ans). Le solaire sur bâtiment coûte plus cher
  (environ 1 150 €/kWc).

### `production/solaire-2025.csv`

- **Contenu** : production solaire nationale horaire en 2025 (GW, heure locale de
  Paris), mêmes heures que `consommation/courbe-charge-2025.csv`.
- **Source** : RTE, « Données éCO2mix nationales consolidées et définitives » (ODRÉ).
- **Traitements** : pas de 30 minutes moyenné par heure, MW → GW ;
  `production/telecharger_solaire.py ANNÉE` régénère le fichier.
- **Précautions** : `pyelec.case_study.load_solar_profile` en déduit un facteur de
  charge horaire en divisant par la moyenne des capacités installées en début et en fin
  d'année (`mix/mix-france.csv`), le parc ayant crû d'environ 6 GW en 2025. Total
  annuel (32,5 TWh) proche de la production annuelle publiée (32,9 TWh).
- **Licence** : Licence Ouverte v2.0 (Etalab).

### `production/reponse-meteo-2025.csv`

- **Contenu** : pour chaque heure de 2025 (UTC), production éolienne et solaire de la
  France (GW), vent à 100 m (m/s) et rayonnement (W/m²) moyens sur le territoire.
- **Sources** : production, RTE, « Données éCO2mix nationales consolidées et définitives »
  (ODRÉ). Météo, réanalyse ERA5 du service Copernicus sur le changement climatique.
- **Traitements** : production de 30 minutes moyennée par heure. Météo lue dans le store
  du projet EnerCast, qui moyenne la grille ERA5 sur la France.
  `production/extraire_reponse_meteo.py ANNÉE` régénère le fichier, avec un accès au store.
- **Précautions** : une seule valeur de vent et de rayonnement pour tout le pays, sans
  pondération par l'implantation des parcs, d'où une partie de la dispersion. Le parc
  solaire croît en cours d'année. La production inclut les arrêts volontaires.
- **Licence** : production, Licence Ouverte v2.0. Météo, licence Copernicus, avec la
  mention « contient des informations modifiées du service Copernicus sur le changement
  climatique ».

### `exploitation/panne-golfech-2-annonces.csv`

- **Contenu** : arrêt fortuit du réacteur Golfech 2, le 14 octobre 2026 à 1 h 05. Les douze
  versions du message d'indisponibilité : publication, fin annoncée, puissance. Heure de Paris.
- **Source** : EDF, « Indisponibilités des moyens de production de EDF SA » (open data EDF),
  message 05470_EDF_T_00334186, publié au titre du règlement REMIT.
- **Traitements** : `exploitation/telecharger_panne.py` régénère le fichier. EDF retire le
  message trois mois après la fin de l'arrêt : ne pas supprimer le fichier versionné.
- **Licence** : Licence Ouverte v2.0 (Etalab).

### `exploitation/panne-golfech-2-production.csv`

- **Contenu** : production de Golfech 2 du 1er septembre au 31 octobre 2026 (MW, pas de 15 minutes,
  heure de Paris).
- **Source** : ENTSO-E Transparency Platform, production réalisée par groupe (16.1.A).
- **Traitements** : lue dans le store du projet EnerCast par
  `exploitation/extraire_production_groupe.py`. Production nulle quand seule la
  consommation des auxiliaires du groupe est publiée. Heure répétée du 25 octobre gardée une
  seule fois.
- **Licence** : conditions d'ENTSO-E, réutilisation confirmée par l'auteur (26 décembre 2026).

### `exploitation/frequence-2026-10-14.csv` et `exploitation/frequence-distribution-2026-10.csv`

- **Contenu** : fréquence du réseau synchrone d'Europe continentale (Hz). Premier fichier :
  chaque seconde, de 0 h 30 à 1 h 30 (heure de Paris), la nuit de l'arrêt de Golfech 2.
  Second fichier : octobre 2026, nombre de secondes par classe de 5 mHz (valeur centrale).
- **Source** : Energy-Charts (Fraunhofer ISE), mesure à Fribourg-en-Brisgau,
  [API publique](https://api.energy-charts.info/).
- **Traitements** : `exploitation/telecharger_frequence.py` régénère les deux fichiers.
- **Limites** : une seule mesure, en Allemagne. La fréquence est la même dans toute la zone à
  quelques oscillations près, dans les premières secondes d'un incident.
- **Licence** : CC BY 4.0, mention « Energy-Charts » (conditions générales de l'API).

### `exploitation/erreurs-prevision-2026.csv`

- **Contenu** : prévision de la veille et réalisé en France, de janvier à novembre 2026
  (GW, moyennes horaires, heure UTC) : consommation, éolien (terrestre et en mer), solaire.
- **Source** : ENTSO-E Transparency Platform, données publiées par RTE (6.1.A, 6.1.B, 14.1.D,
  16.1.B&C).
- **Traitements** : lues dans le store du projet EnerCast par
  `exploitation/extraire_erreurs_prevision.py`. Jours où la prévision solaire publiée est
  nulle toute la journée écartés (liste affichée par le script). Année 2025 non retenue :
  prévision éolienne et solaire décalée d'environ une heure de juillet à décembre.
- **Limites** : le réalisé tient compte des arrêts volontaires d'éoliennes et de panneaux aux
  prix négatifs, que la prévision n'anticipe pas toujours. Réalisé récent révisable.
- **Licence** : conditions d'ENTSO-E, réutilisation confirmée par l'auteur (26 décembre 2026).

### `exemple/parc-long-terme.csv`

- **Contenu** : options d'investissement du module long terme (TAC, CCG, nucléaire) :
  coût d'investissement (`investissement`, €/kW, hors intérêts intercalaires), coûts
  fixes d'exploitation (`exploitation_fixe`, €/kW/an), durée de vie (ans), taux
  d'actualisation, coût variable (€/MWh) du nucléaire. Le coût variable des CCG et des
  TAC est calculé depuis `couts/` (`pyelec.investment.load_options`).
- **Sources** :
  - TAC et CCG : ENTSO-E, *ERAA 2024, Annex 1: Assumptions*, figures 16 et 17
    (valeurs par défaut 2026 des nouvelles centrales, lues sur les graphiques :
    investissement d'environ 520 €/kW pour les TAC et 900 €/kW pour les CCG, coûts
    fixes d'exploitation d'environ 21 et 34 €/kW/an), `entsoe-eraa-2024-hypotheses` ;
  - nucléaire : hypothèse de l'auteur du type EPR2, 8,3 €/W (8 300 €/kW) et 100 €/kW/an
    de coûts fixes d'exploitation. Ordre de grandeur cohérent avec le programme de six EPR2 de 1 670 MW :
    devis EDF de 72,8 Md€ de 2020 (décembre 2025) et estimation de la Cour des comptes
    de 79,9 Md€ de 2023 (janvier 2025), hors frais financiers, soit 7,3 à 8 €/W ;
  - durées de vie (30 ans pour le gaz, 60 ans pour le nucléaire), taux de 7 % et coût
    variable du nucléaire : hypothèses du cours.
- **Précautions** : valeurs lues sur des graphiques (ERAA) ou arrondies. Le taux
  unique simplifie : l'ERAA retient des taux propres à chaque pays et à chaque filière.
- **Licence** : CC BY-SA 4.0.

### `couts/securite-approvisionnement.csv`

- **Contenu** : valeur de l'énergie non distribuée retenue en France (VOLL,
  33 000 €/MWh) et critère de sécurité d'approvisionnement (2 heures de délestage et
  3 heures de défaillance par an en espérance).
- **Source** : CRE, délibération n° 2022-152 du 25 mai 2022 (estimation de RTE, méthode
  du coût direct, coupures de deux heures en hiver), entrée `cre-2022-152` de
  `commun/biblio.bib` ; code de l'énergie, article D. 141-12-6. Saisie manuelle.
- **Précautions** : la VOLL dépend fortement de la méthode (9 k€/MWh par le
  consentement à payer, 46 k€/MWh par le consentement à accepter, même étude). Elle
  doit être réestimée au moins tous les cinq ans (méthodologie de l'ACER).

### `couts/voll-secteurs.csv` et `couts/voll-variantes.csv`

- **Contenu** : VOLL estimées par RTE (k€/MWh) pour cinq secteurs (agriculture,
  infrastructure, tertiaire, industrie, résidentiel), et variantes de l'estimation
  d'ensemble : consentement à payer, consentement à accepter, avec et sans prévenance
  la veille, estimation précédente de 2011.
- **Source** : RTE, *Proposition pour la mise à jour du critère de sécurité du système
  électrique français* (2022) : figure 3 p. 13 (VOLL sectorielles, méthode du coût
  direct), p. 13 (9 et 46 k€/MWh), p. 14 (41 et 25 k€/MWh), p. 15 (environ 20 k€/MWh
  en 2011). Entrée `rte-critere-securite-2022` de `commun/biblio.bib`. Saisie manuelle,
  valeurs lues sur les étiquettes de la figure.
- **Précautions** : la moyenne des VOLL sectorielles, pondérée par la consommation sur
  le réseau de distribution, donne la VOLL retenue (33 k€/MWh,
  `securite-approvisionnement.csv`). Les poids ne sont pas publiés. Incertitude de
  l'ordre de ± 20 % (intervalle de confiance à 95 %).

### `exemple/semaine-vent.csv`

- **Contenu** : semaine stylisée, prix journalier (€/MWh) et production éolienne
  (fraction de la puissance installée). Exemple du prix capté, module long terme.
- **Source** : valeurs choisies pour l'exemple : prix bas les jours de vent, production
  moyenne de 26 % de la puissance, proche du productible des parcs récents
  (`couts/eolien-terrestre.csv`).
- **Licence** : CC BY-SA 4.0.

### `couts/eolien-terrestre.csv`

- **Contenu** : éolien terrestre en France : investissement (€/kW), productible
  (heures équivalentes pleine puissance par an), prix moyen pondéré des projets retenus
  aux appels d'offres (€/MWh).
- **Source** : CRE, *État des lieux des appels d'offres PPE2*, rapport n° 2026-01
  (15 janvier 2026), p. 14 et 15 : CAPEX de 1 700 à 1 800 €/kW (milieu retenu),
  productible de près de 2 300 h, prix moyen des lauréats d'environ 87 €/MWh (figure 5,
  86,62 €/MWh à la dernière période, stable depuis mi-2023). Entrée `cre-ao-ppe2-2026`
  de `commun/biblio.bib`. Saisie manuelle.
- **Précautions** : prix en euros courants, avant indexation. Le prix des lauréats sert
  d'ordre de grandeur du LCOE : c'est le prix garanti qui rend les projets rentables.

### `previsions/erreur-previsions-2025.csv`

- **Contenu** : erreur absolue moyenne des prévisions météorologiques horaires de 2025
  selon leur échéance (1 à 7 jours) : température à 2 m (°C), moyenne de huit grandes
  agglomérations, et vent à 100 m (m/s), moyenne de cinq zones de parcs éoliens.
- **Source** : Open-Meteo, archive des prévisions passées (*Previous Runs API*),
  modèle IFS du Centre européen de prévision météorologique à moyen terme (CEPMMT) à
  0,25°, entrée `open-meteo-previous-runs` de `commun/biblio.bib`.
- **Traitements** : chaque prévision émise N jours plus tôt est comparée à la
  prévision du jour même, prise comme référence (pas aux observations). Points et
  calcul dans `previsions/telecharger.py ANNÉE`, qui régénère le fichier.
- **Précautions** : ordre de grandeur de la dégradation des prévisions avec
  l'échéance, pas une mesure de la qualité des prévisions de RTE. Erreur à J-1 sous
  estimée par rapport aux observations (référence elle-même prévue).
- **Licence** : CC BY 4.0 (Open-Meteo, données ouvertes du CEPMMT).

### `exploitation/echeances-equilibrage.csv`

- **Contenu** : échéances de la séquence d'équilibrage en France : `jour` (-1 : la veille,
  0 : le jour de livraison) et `heure` (heure de Paris), ou `avant_livraison_min` (minutes
  avant le début du quart d'heure livré). Saisie manuelle, consultée le 20 décembre 2026.
- **Sources** (colonne `source`) :
  - `rte-services-systeme` : RTE, portail services, [services système
    fréquence](https://www.services-rte.com/en/learn-more-about-our-services/providing-frequency-ancillary-services.html) ;
  - `rte-reserve-tertiaire` : RTE, portail services, [appels d'offres de réserve
    tertiaire](https://www.services-rte.com/en/learn-more-about-our-services/respond-to-the-manual-frequency.html) ;
  - `rte-regles-0` : RTE, règles de marché, dispositions générales, version du 1er janvier
    2026 (heure limite d'accès au réseau, délai de neutralisation) ;
  - `rte-regles-2` : RTE, règles de marché, chapitre 2, version du 1er janvier 2026, article
    2.J.3.1.1 pour la mFRR. Même délai pour l'aFRR dans le projet de chapitre 4 annexé à la
    délibération 2024-44 de la CRE ;
  - `rte-rapport-regles` : RTE, rapport d'accompagnement annexé à la délibération 2024-45 de
    la CRE (échange avec la plateforme MARI) ;
  - `nordpool-france` : Nord Pool, *Product specifications, French market area*, 22 janvier
    2025 ;
  - `nemo-mccg` : comité des bourses européennes, [webinaire du 22 octobre
    2026](https://nemo-committee.eu/assets/files/mccg-22nd-october-2026-supporting-document.pdf) :
    les frontières françaises ne figurent pas parmi celles passées à 30 minutes.
- **Précautions** : la fenêtre opérationnelle de 1 h 15 suppose les programmes déclarés au
  quart d'heure, prévus par RTE pour début 2026 ([demande de dérogation de
  2025](https://www.cre.fr/fileadmin/Documents/Deliberations/2025/250723_2025-198_Derogation_RTE_saisine.pdf)).
  Mise en service non confirmée par une source de RTE.
- **Licence** : horaires cités avec leur source.

### `exemple/reserve-parc.csv` et `exemple/reserve-besoin.csv`

- **Contenu** : parc stylisé de l'exemple du coût d'opportunité de la réserve : capacité (GW),
  coût variable (€/MWh), puissance minimale et part maximale de réserve (% de la capacité) de
  quatre moyens. Demande et besoin de réserve (GW).
- **Source** : valeurs choisies pour l'exemple. Parts de réserve dans les fourchettes en 30
  secondes de `exploitation/capacites-reglage.csv`, puissances minimales de l'AIE (2018).
- **Usage** : `pyelec.reserves.dispatch_with_reserve`, module équilibrage.
- **Licence** : CC BY-SA 4.0.

### `exemple/reserve-centrale.csv`

- **Contenu** : centrale stylisée qui se met en position d'offrir de la réserve : puissances
  maximale et minimale (MW), rampe (% de la puissance maximale par minute), délai (minutes),
  coût variable quand elle est rentable et quand elle est trop chère, prix spot (€/MWh).
- **Source** : valeurs choisies pour l'exemple. Rampe et puissance minimale (arrondie) d'un cycle
  combiné, d'après `exploitation/capacites-reglage.csv`. Délai de l'aFRR.
- **Usage** : `pyelec.reserves.position_steps`, module équilibrage.
- **Licence** : CC BY-SA 4.0.

### `exploitation/besoins-reserve.csv` et `exploitation/besoins-mfrr-hiver-2026.csv`

- **Contenu** : premier fichier, besoin de RTE en 2025 par réserve (MW), délai de mobilisation
  complète (minutes), coût total (M€) et prix
  moyen (k€/MW sur l'année). Second fichier, besoin cible de mFRR par tranche de 4 heures, du
  18 novembre 2026 au 31 mars 2027 (MW, hausse et baisse). Saisie manuelle.
- **Sources** : RTE, [rapport d'équilibrage
  2026](https://www.services-rte.com/files/live/sites/services-rte/files/pdf/balancing-report-2026.pdf),
  section 4.2 ; RTE, portail services, [réserve
  tertiaire](https://www.services-rte.com/en/learn-more-about-our-services/respond-to-the-manual-frequency.html),
  consulté le 20 décembre 2026. Le rapport donne 1 500 MW pour la mFRR et la RR réunies (24 M€,
  16 k€/MW) : partage de 1 000 et 500 MW d'après la délibération 2025-224 de la CRE.
  Délais de la mFRR (réserve rapide, 13 minutes) et de la RR (réserve complémentaire, 30 minutes) :
  règles RR-RC, [délibération 2026-57 de la
  CRE](https://www.cre.fr/fileadmin/Documents/Deliberations/2026/260305_2026-57_Regles_RR-RC.pdf).
  Délais de la FCR (30 secondes) et de l'aFRR (5 minutes) : valeurs usuelles des produits européens.
- **Limites** : la cible de l'hiver 2026-2027 n'est pas le volume acheté, RTE y passe
  progressivement.
- **Licence** : chiffres cités avec leur source.

### `exploitation/capacites-reglage.csv`

- **Contenu** : capacité de variation par moyen, en % de la puissance nominale : en 30
  secondes, rampe par minute, puissance minimale, ou bande de réglage secondaire.
- **Sources** :
  - variation en 30 secondes et rampe (TAC, CCG, charbon, nucléaire) : AEN, *Nuclear Energy and
    Renewables*, 2012, tableau ES.1, d'après le JRC (2010). « Jusqu'à 5 % » saisi de 0 à 5 ;
  - hydraulique de lac (0 à 100 % en 5 minutes) et puissances minimales (valeur basse du parc
    existant, arrondie) : AIE, *Status of Power System Transformation 2018, Technical Annexes*,
    tableaux B.1, B.3, B.5, B.7 et B.10 ;
  - `nucleaire-france` : AEN, *Technical and Economic Aspects of Load Following with Nuclear
    Power Plants*, 2011, tableau 2.1 (2 % en primaire, 3 % pour le palier N4 ; 3 à 5 % en
    secondaire) ;
  - minimum exigé (`pyelec.balancing.REQUIRED`) : RTE, documentation technique de référence,
    article 5.1.1 (2,5 % en primaire, demi-bande de 4,5 % en secondaire).
- **Précautions** : fourchettes internationales anciennes, pas les capacités certifiées du parc
  français, que RTE ne publie pas par filière dans les documents consultés. L'AIE donne des
  rampes plus faibles pour les centrales à gaz existantes (2 à 4 % par minute pour les CCG).
- **Licence** : chiffres cités avec leur source.

### `exploitation/demarrage-centrales.csv`

- **Contenu** : délai de démarrage (minutes, minimum et maximum de la fourchette) par
  filière et état thermique : à chaud (arrêt récent), tiède, à froid (arrêt de
  plusieurs jours). Une seule valeur (`tous`) quand le délai ne dépend pas de la
  durée d'arrêt (turbine à combustion, hydraulique).
- **Source** : Agence internationale de l'énergie (AIE), *Status of Power System
  Transformation 2018, Technical Annexes*, entrée `iea-flexibility-annexes-2018` de
  `commun/biblio.bib` : technologies déployées des tableaux B.1 (charbon
  supercritique), B.3 (turbine à combustion de grande taille), B.5 (cycle combiné),
  B.7 (réacteur à eau légère) et B.10 (grande hydraulique de lacs, de 0 à 100 % en
  5 minutes). Saisie manuelle.
- **Précautions** : fourchettes internationales, pas les valeurs du parc français.
  Le catalogue technologique de l'Agence danoise de l'énergie (repris par PyPSA
  *technology-data*) donne des ordres de grandeur cohérents pour les turbines à gaz et
  les cycles combinés. Le PEMMDB du TYNDP 2024 (ENTSO-E) publie les rampes et
  puissances minimales du parc français, mais pas les délais de démarrage.
- **Licence** : chiffres cités avec leur source (rapport © OCDE/AIE 2018).

## À migrer

- Consommation France et disponibilités horaires 2024 des TP (source ENTSO-E
  Transparency) : conditions de réutilisation et origine des disponibilités
  constantes (nucléaire, hydraulique, gaz) à documenter avant migration.
