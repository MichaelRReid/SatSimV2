"""UCI message validator. All messages are validated on creation and ingestion."""

from .schema_loader import validate_xml, get_validation_errors

class UCIValidationError(Exception):
    def __init__(self, message: str, errors: list):
        super().__init__(message)
        self.errors = errors

def validate_message_xml(xml_str: str, raise_on_error: bool = False) -> tuple:
    """Validate UCI XML. Returns (is_valid, errors_list)."""
    is_valid = validate_xml(xml_str)
    errors = [] if is_valid else get_validation_errors(xml_str)
    if not is_valid and raise_on_error:
        raise UCIValidationError(f"UCI validation failed: {errors}", errors)
    return is_valid, errors
