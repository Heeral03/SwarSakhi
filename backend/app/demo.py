"""The two demo ASHAs. Mock people with mock PINs, shown on the login screen so a judge can
log in. Never use PINs written in code for real accounts."""

from typing import NamedTuple


class DemoAsha(NamedTuple):
    name: str
    village_or_ward: str
    pin: str


# Invented mothers for the seeded demo babies. No surnames: many surnames tell a person's
# caste, which this app does not collect.
# Six for each demo ASHA, in the order of the seed's babies.
MOTHERS = (
    ("पूजा देवी", "रेखा कुमारी", "कविता देवी", "अनीता कुमारी", "गीता देवी", "ममता कुमारी"),
    ("सीमा देवी", "किरण कुमारी", "सुमन देवी", "रीता कुमारी", "मीना देवी", "ज्योति कुमारी"),
)
# The first eight in the order earlier versions numbered them, for renaming their rows.
_EARLIER = (
    "पूजा देवी", "रेखा कुमारी", "कविता देवी", "अनीता कुमारी",
    "गीता देवी", "ममता कुमारी", "सीमा देवी", "किरण कुमारी",
)
HISTORY_MOTHERS = ("शांति देवी", "बबीता कुमारी")  # with saved visits: scripts/seed_demo.py
# Invented pregnant women, two for each demo ASHA: scripts/seed_demo.py
PREGNANT_MOTHERS = (("लक्ष्मी देवी", "राधा कुमारी"), ("सरिता देवी", "नीलम कुमारी"))

# Both spellings of every invented demo person and village, written by hand.
ENGLISH = {
    "आशा देवी": "Asha Devi", "सुनीता": "Sunita", "मानपुरा": "Manpura", "रामगढ़": "Ramgarh",
    "पूजा देवी": "Pooja Devi", "रेखा कुमारी": "Rekha Kumari", "कविता देवी": "Kavita Devi",
    "अनीता कुमारी": "Anita Kumari", "गीता देवी": "Geeta Devi", "ममता कुमारी": "Mamta Kumari",
    "सीमा देवी": "Seema Devi", "किरण कुमारी": "Kiran Kumari", "शांति देवी": "Shanti Devi",
    "बबीता कुमारी": "Babita Kumari", "लक्ष्मी देवी": "Lakshmi Devi", "राधा कुमारी": "Radha Kumari",
    "सरिता देवी": "Sarita Devi", "नीलम कुमारी": "Neelam Kumari", "सुमन देवी": "Suman Devi",
    "रीता कुमारी": "Reeta Kumari", "मीना देवी": "Meena Devi", "ज्योति कुमारी": "Jyoti Kumari",
}

# Placeholder names used by earlier versions, and what `make seed` renames them to.
OLD_NAMES = {f"Mock Mother {n}": (name, f"Mock Baby {n}") for n, name in enumerate(_EARLIER, start=1)} | {
    f"नमूना माँ {n}": (name, None) for n, name in enumerate(HISTORY_MOTHERS, start=1)
}

DEMO_ASHAS = (
    DemoAsha("आशा देवी", "मानपुरा", "1111"),
    DemoAsha("सुनीता", "रामगढ़", "2222"),
)
