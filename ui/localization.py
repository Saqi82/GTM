"""Apply the selected UI locale to Flet controls recursively."""

import strings_en
import strings_ur


def translation_map() -> dict[str, str]:
    mapping = {}
    for name in vars(strings_ur):
        if name.isupper() and isinstance(getattr(strings_ur, name), str):
            english = getattr(strings_en, name, None)
            if isinstance(english, str):
                mapping[getattr(strings_ur, name)] = english
    return mapping


def _replace(value, mapping):
    if isinstance(value, str):
        return mapping.get(value, value)
    return value


def localize_control(control, language: str):
    if language != "en" or control is None:
        return control

    mapping = translation_map()
    for attribute in (
        "text", "value", "label", "hint_text", "tooltip", "bar_hint_text",
        "title", "content",
    ):
        if hasattr(control, attribute):
            try:
                value = getattr(control, attribute)
                setattr(control, attribute, _replace(value, mapping))
            except (AttributeError, RuntimeError, TypeError):
                pass

    for attribute in ("controls", "actions", "destinations", "options", "tabs"):
        if hasattr(control, attribute):
            try:
                for child in list(getattr(control, attribute) or []):
                    localize_control(child, language)
            except (AttributeError, RuntimeError, TypeError):
                pass

    for attribute in ("content", "leading", "trailing"):
        if hasattr(control, attribute):
            try:
                child = getattr(control, attribute)
                if hasattr(child, "controls") or hasattr(child, "content"):
                    localize_control(child, language)
            except (AttributeError, RuntimeError, TypeError):
                pass
    return control
