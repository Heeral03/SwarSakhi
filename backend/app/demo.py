"""The two demo ASHAs. Mock people with mock PINs, shown on the login screen so a judge can
log in. Never use PINs written in code for real accounts."""

from typing import NamedTuple


class DemoAsha(NamedTuple):
    name: str
    village_or_ward: str
    pin: str


# Invented mothers for the seeded demo babies. No surnames: many surnames tell a person's
# caste, which this app does not collect.
MOTHERS = (
    "पूजा देवी", "रेखा कुमारी", "कविता देवी", "अनीता कुमारी",
    "गीता देवी", "ममता कुमारी", "सीमा देवी", "किरण कुमारी",
)
HISTORY_MOTHERS = ("शांति देवी", "बबीता कुमारी")  # with saved visits: scripts/seed_demo.py
# Invented pregnant women, two for each demo ASHA: scripts/seed_demo.py
PREGNANT_MOTHERS = (("लक्ष्मी देवी", "राधा कुमारी"), ("सरिता देवी", "नीलम कुमारी"))

# Placeholder names used by earlier versions, and what `make seed` renames them to.
OLD_NAMES = {f"Mock Mother {n}": (name, f"Mock Baby {n}") for n, name in enumerate(MOTHERS, start=1)} | {
    f"नमूना माँ {n}": (name, None) for n, name in enumerate(HISTORY_MOTHERS, start=1)
}

DEMO_ASHAS = (
    DemoAsha("आशा देवी", "मानपुरा", "1111"),
    DemoAsha("सुनीता", "रामगढ़", "2222"),
)
