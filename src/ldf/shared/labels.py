ESTIMATOR_LABELS = {
    "book-factor": "portfolio-factor",
    "oracle-status-book": "oracle-status-portfolio",
}


def estimator_label(name: str) -> str:
    return ESTIMATOR_LABELS.get(name, name)


def estimator_gloss(name: str) -> str:
    label = estimator_label(name)
    return f"`{label}`" if label == name else f"`{label}` (`{name}` in the code)"
