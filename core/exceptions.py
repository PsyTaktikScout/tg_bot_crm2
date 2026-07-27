class BotError(Exception):
    """Base exception for all bot errors."""


class ClassificationError(BotError):
    """Raised when message classification fails."""


class ActionError(BotError):
    """Raised when a target action fails (Stripe, Sheets, etc.)."""


class ConfigError(BotError):
    """Raised when configuration is invalid or missing."""


class ModuleError(BotError):
    """Raised when a module fails to load or execute."""


class StripeError(ActionError):
    """Raised when a Stripe API call fails."""


class SheetsError(ActionError):
    """Raised when a Google Sheets API call fails."""
