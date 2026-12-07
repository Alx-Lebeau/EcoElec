"""Palette et libellés des filières, communs au poly, aux slides et aux TP.

Teintes de la convention éCO2mix (RTE), familière du public : nucléaire jaune,
hydraulique bleu, gaz rouge, solaire orange, éolien vert d'eau ; adoucies
pour une charte plus moderne (les TP d'origine utilisaient des couleurs
saturées). Toute modification se fait ici et nulle part ailleurs.
"""

COLORS: dict[str, str] = {
    "nucleaire": "#f0b429",
    "hydraulique": "#3b7fc4",
    "fil-eau": "#7fb0e0",
    "lacs-moyen": "#3b7fc4",
    "lacs-haut": "#24578f",
    "step": "#5b5fc7",
    "gaz": "#d9534f",
    "ccg": "#d9534f",
    "tac": "#9b2c2c",
    "renouvelable": "#4fb3a9",
    "solaire": "#f28c28",
    "eolien": "#4fb3a9",
    "echanges": "#94a3b8",
    "imports": "#94a3b8",
    "exports": "#94a3b8",
    "charbon-fioul": "#7a6a5f",
    "bioenergies": "#6aa84f",
    "stockage": "#c77dba",
    "END": "#1f2937",
    "delestage": "#1f2937",
}


# Libellés affichés (légendes, tableaux) ; les identifiants restent sans accents.
LABELS: dict[str, str] = {
    "nucleaire": "Nucléaire",
    "hydraulique": "Hydraulique",
    "fil-eau": "Fil de l'eau",
    "lacs-moyen": "Lacs : valeur d'usage moyenne",
    "lacs-haut": "Lacs : valeur d'usage haute",
    "step": "STEP",
    "gaz": "Gaz",
    "ccg": "CCG",
    "tac": "TAC",
    "renouvelable": "Renouvelables",
    "solaire": "Solaire",
    "eolien": "Éolien",
    "echanges": "Échanges",
    "imports": "Imports",
    "exports": "Exports",
    "charbon-fioul": "Charbon et fioul",
    "bioenergies": "Bioénergies",
    "stockage": "Stockage",
    "END": "Énergie non distribuée",
    "delestage": "Délestage",
}


# Familles de filières : paliers regroupés sous un même titre (vignettes du planificateur).
FAMILIES: dict[str, str] = {
    "fil-eau": "hydraulique",
    "lacs-moyen": "hydraulique",
    "lacs-haut": "hydraulique",
    "step": "hydraulique",
}


def family(tech: str) -> str | None:
    """Famille d'une filière (`None` si elle n'en a pas)."""
    return FAMILIES.get(tech)


def label(tech: str) -> str:
    """Libellé d'une filière (l'identifiant lui-même si aucun libellé n'est défini)."""
    return LABELS.get(tech, tech)


def color(tech: str) -> str:
    """Couleur d'une filière ; erreur explicite si la filière n'a pas de couleur."""
    try:
        return COLORS[tech]
    except KeyError:
        known = ", ".join(sorted(COLORS))
        raise KeyError(
            f"Pas de couleur pour la filière « {tech} ». Filières connues : {known}"
        ) from None


# Secteurs de consommation (mêmes règles : identifiants sans accents).
SECTOR_COLORS: dict[str, str] = {
    "residentiel": "#4f6fd6",
    "tertiaire": "#2aa39a",
    "industrie": "#e0883a",
    "agriculture": "#7cb342",
    "infrastructure": "#8e6cc0",
    "non-affecte": "#a7b0be",
}
SECTOR_LABELS: dict[str, str] = {
    "residentiel": "Résidentiel",
    "tertiaire": "Tertiaire",
    "industrie": "Industrie",
    "agriculture": "Agriculture",
    "infrastructure": "Infrastructure",
    "non-affecte": "Non affecté",
}
