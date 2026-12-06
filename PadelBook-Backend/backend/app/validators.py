import re
from datetime import date, datetime, time

from flask import request

from .errors import AppError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9 ]{8,20}$")


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("invalid_json", "Un corps JSON (objet) est attendu.", 400)
    return data


class Validator:
    """Accumule les erreurs de champs puis lève une seule AppError 422."""

    def __init__(self, data):
        if not isinstance(data, dict):
            raise AppError("invalid_json", "Un corps JSON (objet) est attendu.", 400)
        self.data = data
        self.errors = {}

    def _fail(self, key, message):
        self.errors.setdefault(key, message)

    def _raw(self, key, required):
        value = self.data.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            if required:
                self._fail(key, "Champ obligatoire.")
            return None
        return value

    def string(self, key, *, required=True, min_len=1, max_len=255, default=None):
        value = self._raw(key, required)
        if value is None:
            return default
        if not isinstance(value, str):
            self._fail(key, "Texte attendu.")
            return default
        value = value.strip()
        if len(value) < min_len:
            self._fail(key, f"Minimum {min_len} caractères.")
        elif len(value) > max_len:
            self._fail(key, f"Maximum {max_len} caractères.")
        return value

    def email(self, key, *, required=True):
        value = self.string(key, required=required, max_len=254)
        if value is None:
            return None
        if not EMAIL_RE.match(value):
            self._fail(key, "Adresse e-mail invalide.")
            return None
        return value.lower()

    def phone(self, key, *, required=False):
        value = self.string(key, required=required, max_len=30)
        if value and not PHONE_RE.match(value):
            self._fail(key, "Numéro de téléphone invalide.")
            return None
        return value or None

    def password(self, key, min_len):
        value = self._raw(key, True)
        if value is None:
            return None
        if not isinstance(value, str):
            self._fail(key, "Texte attendu.")
            return None
        if len(value) < min_len:
            self._fail(key, f"Minimum {min_len} caractères.")
        elif len(value) > 128:
            self._fail(key, "Maximum 128 caractères.")
        return value

    def integer(self, key, *, required=True, min_value=None, default=None):
        value = self._raw(key, required)
        if value is None:
            return default
        if isinstance(value, bool):
            self._fail(key, "Entier attendu.")
            return default
        try:
            number = int(value)
        except (TypeError, ValueError):
            self._fail(key, "Entier attendu.")
            return default
        if min_value is not None and number < min_value:
            self._fail(key, f"Doit être supérieur ou égal à {min_value}.")
        return number

    def decimal(self, key, *, required=True, min_value=None, default=None):
        value = self._raw(key, required)
        if value is None:
            return default
        if isinstance(value, bool):
            self._fail(key, "Nombre attendu.")
            return default
        try:
            number = float(value)
        except (TypeError, ValueError):
            self._fail(key, "Nombre attendu.")
            return default
        if min_value is not None and number < min_value:
            self._fail(key, f"Doit être supérieur ou égal à {min_value}.")
        return number

    def choice(self, key, choices, *, required=True, default=None):
        value = self._raw(key, required)
        if value is None:
            return default
        if not isinstance(value, str) or value.strip().lower() not in choices:
            self._fail(key, "Valeur autorisée : " + ", ".join(choices) + ".")
            return default
        return value.strip().lower()

    def date(self, key, *, required=True):
        value = self._raw(key, required)
        if value is None:
            return None
        try:
            return date.fromisoformat(str(value))
        except ValueError:
            self._fail(key, "Date invalide (format AAAA-MM-JJ).")
            return None

    def time(self, key, *, required=True):
        value = self._raw(key, required)
        if value is None:
            return None
        try:
            return datetime.strptime(str(value)[:5], "%H:%M").time()
        except ValueError:
            self._fail(key, "Heure invalide (format HH:MM).")
            return None

    def hhmm(self, key, *, required=True):
        parsed = self.time(key, required=required)
        return parsed.strftime("%H:%M") if isinstance(parsed, time) else None

    def raise_if_errors(self):
        if self.errors:
            raise AppError("validation_error", "Données invalides.", 422, self.errors)
