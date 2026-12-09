"""Introduction de parcours : dates, adresse et plan des séances."""

from pyelec import track


def test_date_en_francais():
    assert track.french_date("2026-12-09", "matin") == "mercredi 9 décembre, matin"
    assert track.french_date("2027-01-01") == "vendredi 1er janvier"


def test_adresse_du_parcours():
    assert track.track_url("SES-Rennes-2026").endswith("/index.html#/parcours/SES-Rennes-2026")


def test_plan_des_seances():
    sessions = track.sessions("SES-Rennes-2026")
    assert len(sessions) == 4
    court_terme = dict(sessions[0]["modules"])["Équilibre de court terme et formation des prix"]
    assert "Effets des stockages et des interconnexions" in court_terme
