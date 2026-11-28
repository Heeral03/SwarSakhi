"""The two demo ASHAs. Mock people with mock PINs, shown on the login screen so a judge can
log in. Never use PINs written in code for real accounts."""

from typing import NamedTuple


class DemoAsha(NamedTuple):
    name: str
    village_or_ward: str
    pin: str


DEMO_ASHAS = (
    DemoAsha("आशा देवी", "मानपुरा", "1111"),
    DemoAsha("सुनीता", "रामगढ़", "2222"),
)
