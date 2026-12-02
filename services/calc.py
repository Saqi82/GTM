"""Money rules. Integers only (rupees). Nothing here is stored in the DB."""


def validate_amounts(kiraya: int, advance: int, commission: int) -> None:
    for n, v in (("kiraya", kiraya), ("advance", advance), ("commission", commission)):
        if not isinstance(v, int) or isinstance(v, bool):
            raise ValueError(f"{n} must be an integer")
        if v < 0:
            raise ValueError(f"{n} cannot be negative")
    if commission > kiraya:
        raise ValueError("commission cannot be more than kiraya")
    if advance > kiraya:
        raise ValueError("advance cannot be more than kiraya")


def gari_milega(kiraya: int, commission: int) -> int:
    return kiraya - commission


def party_baqaya(kiraya: int, advance: int, paid_from_party: int = 0) -> int:
    return kiraya - advance - paid_from_party


def gari_baqaya(kiraya: int, commission: int, paid_to_driver: int = 0) -> int:
    return (kiraya - commission) - paid_to_driver


def adda_cash(advance: int, from_party: int = 0, to_driver: int = 0) -> int:
    return advance + from_party - to_driver


def status(g_baqaya: int, p_baqaya: int) -> str:
    if g_baqaya == 0 and p_baqaya == 0:
        return "Clear"
    if g_baqaya > 0:
        return "Gari baqi"
    return "Party baqi"
