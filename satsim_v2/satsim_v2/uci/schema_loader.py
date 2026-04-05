"""Loads and caches the UCI XSD schema for message validation."""

import os
from lxml import etree

_schema_cache = None

def get_uci_schema() -> etree.XMLSchema:
    global _schema_cache
    if _schema_cache is None:
        schema_path = os.path.join(os.path.dirname(__file__), '..', '..', 'schemas', 'uci_v6.xsd')
        schema_path = os.path.normpath(schema_path)
        with open(schema_path, 'rb') as f:
            schema_doc = etree.parse(f)
        _schema_cache = etree.XMLSchema(schema_doc)
    return _schema_cache

def validate_xml(xml_str: str) -> bool:
    """Validate an XML string against the UCI schema. Returns True if valid."""
    schema = get_uci_schema()
    try:
        doc = etree.fromstring(xml_str.encode('utf-8') if isinstance(xml_str, str) else xml_str)
        return schema.validate(doc)
    except etree.XMLSyntaxError:
        return False

def get_validation_errors(xml_str: str) -> list:
    """Return list of validation error strings."""
    schema = get_uci_schema()
    try:
        doc = etree.fromstring(xml_str.encode('utf-8') if isinstance(xml_str, str) else xml_str)
        schema.validate(doc)
        return [str(e) for e in schema.error_log]
    except etree.XMLSyntaxError as e:
        return [str(e)]
