from tools.schemas import SupportedCrop


CROP_LABELS: dict[SupportedCrop, str] = {
    "rice": "Rice",
    "wheat": "Wheat",
    "tomato": "Tomato",
    "maize": "Maize",
    "chickpea": "Gram (Chickpea)",
    "rapeseed_mustard": "Rapeseed Mustard",
}


def crop_choices() -> list[str]:
    return list(CROP_LABELS.values())


def crop_value(label: str) -> SupportedCrop:
    for value, crop_label in CROP_LABELS.items():
        if crop_label == label:
            return value
    raise ValueError(f"Unknown crop label: {label}")
