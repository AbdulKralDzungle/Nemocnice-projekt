def load_hospital(path: str) -> Hospital:
    ...


def load_settings(path: str) -> SearchConfig:
    ...


def save_configuration(hospital, config, path: str) -> None:
    ...


def validate_configuration(hospital, config) -> bool:
    ...
