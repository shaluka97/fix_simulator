#!/usr/bin/env python3
"""
Custom FIX Fields Configuration
Define your custom fields, validation rules, and message-specific requirements here.
"""

from typing import Dict, List, Optional, Callable, Any
from enum import Enum


class FieldType(Enum):
    """Field data types"""
    STRING = "string"
    INT = "int"
    FLOAT = "float"
    CHAR = "char"
    UTCTIMESTAMP = "utctimestamp"
    UTCDATE = "utcdate"
    BOOLEAN = "boolean"
    MULTIVALUE = "multivalue"


class CustomField:
    """Definition of a custom FIX field"""
    
    def __init__(self, 
                 tag: int, 
                 name: str, 
                 field_type: FieldType,
                 required: bool = False,
                 values: Optional[List[str]] = None,
                 validator: Optional[Callable[[str], bool]] = None,
                 description: str = ""):
        self.tag = tag
        self.name = name
        self.field_type = field_type
        self.required = required
        self.values = values  # Allowed values (for enums)
        self.validator = validator  # Custom validation function
        self.description = description
    
    def validate(self, value: str) -> tuple[bool, str]:
        """Validate field value"""
        if not value and self.required:
            return False, f"Required field {self.name} ({self.tag}) is missing"
        
        if not value:
            return True, "OK"
        
        # Type validation
        try:
            if self.field_type == FieldType.INT:
                int(value)
            elif self.field_type == FieldType.FLOAT:
                float(value)
            elif self.field_type == FieldType.CHAR:
                if len(value) != 1:
                    return False, f"{self.name} must be a single character"
            elif self.field_type == FieldType.BOOLEAN:
                if value not in ['Y', 'N']:
                    return False, f"{self.name} must be Y or N"
        except ValueError:
            return False, f"{self.name} has invalid {self.field_type.value} format"
        
        # Enum validation
        if self.values and value not in self.values:
            return False, f"{self.name} must be one of {self.values}, got {value}"
        
        # Custom validation
        if self.validator and not self.validator(value):
            return False, f"{self.name} failed custom validation"
        
        return True, "OK"


# ============================================================================
# DEFINE YOUR CUSTOM FIELDS HERE
# ============================================================================

# Example: Custom fields for a cryptocurrency exchange
CUSTOM_FIELDS = {
    # Trading-specific fields
    5000: CustomField(
        tag=5000,
        name="TradingSessionID",
        field_type=FieldType.STRING,
        required=False,
        values=["REGULAR", "PRE_MARKET", "POST_MARKET"],
        description="Trading session identifier"
    ),
    
    5001: CustomField(
        tag=5001,
        name="AccountType",
        field_type=FieldType.STRING,
        required=False,
        values=["SPOT", "MARGIN", "FUTURES", "OPTIONS"],
        description="Type of trading account"
    ),
    
    5002: CustomField(
        tag=5002,
        name="RiskLevel",
        field_type=FieldType.INT,
        required=False,
        validator=lambda x: 1 <= int(x) <= 5,
        description="Risk level (1-5)"
    ),
    
    5003: CustomField(
        tag=5003,
        name="MaxLeverage",
        field_type=FieldType.FLOAT,
        required=False,
        validator=lambda x: float(x) > 0,
        description="Maximum leverage allowed"
    ),
    
    5004: CustomField(
        tag=5004,
        name="APIKey",
        field_type=FieldType.STRING,
        required=False,
        description="API authentication key"
    ),
    
    5005: CustomField(
        tag=5005,
        name="ClientIP",
        field_type=FieldType.STRING,
        required=False,
        description="Client IP address"
    ),
    
    5006: CustomField(
        tag=5006,
        name="AllowShortSelling",
        field_type=FieldType.BOOLEAN,
        required=False,
        description="Allow short selling (Y/N)"
    ),
    
    5007: CustomField(
        tag=5007,
        name="MinOrderValue",
        field_type=FieldType.FLOAT,
        required=False,
        description="Minimum order value"
    ),
    
    5008: CustomField(
        tag=5008,
        name="MaxOrderValue",
        field_type=FieldType.FLOAT,
        required=False,
        description="Maximum order value"
    ),
    
    5009: CustomField(
        tag=5009,
        name="OrderSource",
        field_type=FieldType.STRING,
        required=False,
        values=["WEB", "MOBILE", "API", "FIX"],
        description="Source of the order"
    ),
    
    5010: CustomField(
        tag=5010,
        name="UserID",
        field_type=FieldType.STRING,
        required=False,
        description="User identifier"
    ),
    
    # Cryptocurrency-specific fields
    6000: CustomField(
        tag=6000,
        name="WalletAddress",
        field_type=FieldType.STRING,
        required=False,
        description="Cryptocurrency wallet address"
    ),
    
    6001: CustomField(
        tag=6001,
        name="NetworkFee",
        field_type=FieldType.FLOAT,
        required=False,
        description="Blockchain network fee"
    ),
    
    6002: CustomField(
        tag=6002,
        name="Confirmations",
        field_type=FieldType.INT,
        required=False,
        description="Number of blockchain confirmations"
    ),
    
    6003: CustomField(
        tag=6003,
        name="TokenType",
        field_type=FieldType.STRING,
        required=False,
        values=["ERC20", "BEP20", "TRC20", "NATIVE"],
        description="Token standard type"
    ),
    
    # Risk management fields
    7000: CustomField(
        tag=7000,
        name="StopLossPrice",
        field_type=FieldType.FLOAT,
        required=False,
        description="Stop loss trigger price"
    ),
    
    7001: CustomField(
        tag=7001,
        name="TakeProfitPrice",
        field_type=FieldType.FLOAT,
        required=False,
        description="Take profit target price"
    ),
    
    7002: CustomField(
        tag=7002,
        name="TrailingStopPercent",
        field_type=FieldType.FLOAT,
        required=False,
        validator=lambda x: 0 < float(x) <= 100,
        description="Trailing stop percentage (0-100)"
    ),
    
    # Compliance fields
    8000: CustomField(
        tag=8000,
        name="KYCStatus",
        field_type=FieldType.STRING,
        required=False,
        values=["VERIFIED", "PENDING", "REJECTED", "NOT_REQUIRED"],
        description="KYC verification status"
    ),
    
    8001: CustomField(
        tag=8001,
        name="JurisdictionCode",
        field_type=FieldType.STRING,
        required=False,
        description="Regulatory jurisdiction code"
    ),
    
    8002: CustomField(
        tag=8002,
        name="ComplianceID",
        field_type=FieldType.STRING,
        required=False,
        description="Compliance tracking identifier"
    ),
}


# ============================================================================
# MESSAGE-SPECIFIC FIELD REQUIREMENTS
# ============================================================================

# Define which custom fields are required/allowed for specific message types
MESSAGE_CUSTOM_FIELDS = {
    'A': {  # Logon
        'required': [5004, 5005],  # APIKey, ClientIP
        'optional': [5001, 5010, 8000],  # AccountType, UserID, KYCStatus
    },
    'D': {  # New Order Single
        'required': [5009],  # OrderSource
        'optional': [5001, 5002, 5003, 5006, 5007, 5008, 5010,
                    7000, 7001, 7002],  # Various trading and risk fields
    },
    'F': {  # Order Cancel Request
        'required': [],
        'optional': [5010],  # UserID
    },
    'G': {  # Order Cancel/Replace Request
        'required': [],
        'optional': [5010, 7000, 7001],  # UserID, StopLoss, TakeProfit
    },
}


# ============================================================================
# CUSTOM VALIDATION FUNCTIONS
# ============================================================================

def validate_api_key(api_key: str) -> bool:
    """Custom validation for API key format"""
    # Example: API key must be 32 characters alphanumeric
    return len(api_key) == 32 and api_key.isalnum()


def validate_wallet_address(address: str) -> bool:
    """Custom validation for wallet address"""
    # Example: Bitcoin address validation (simplified)
    if len(address) < 26 or len(address) > 35:
        return False
    return address.startswith('1') or address.startswith('3') or address.startswith('bc1')


def validate_ip_address(ip: str) -> bool:
    """Validate IPv4 address"""
    try:
        parts = ip.split('.')
        if len(parts) != 4:
            return False
        return all(0 <= int(part) <= 255 for part in parts)
    except:
        return False


# You can add custom validators to fields
CUSTOM_FIELDS[5004].validator = validate_api_key
CUSTOM_FIELDS[5005].validator = validate_ip_address
CUSTOM_FIELDS[6000].validator = validate_wallet_address


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_custom_field(tag: int) -> Optional[CustomField]:
    """Get custom field definition by tag"""
    return CUSTOM_FIELDS.get(tag)


def get_required_custom_fields(msg_type: str) -> List[int]:
    """Get required custom fields for a message type"""
    return MESSAGE_CUSTOM_FIELDS.get(msg_type, {}).get('required', [])


def get_optional_custom_fields(msg_type: str) -> List[int]:
    """Get optional custom fields for a message type"""
    return MESSAGE_CUSTOM_FIELDS.get(msg_type, {}).get('optional', [])


def validate_custom_fields(msg_type: str, fields: Dict[int, str]) -> tuple[bool, List[str]]:
    """Validate all custom fields in a message"""
    errors = []
    
    # Check required custom fields
    required = get_required_custom_fields(msg_type)
    for tag in required:
        if tag not in fields:
            field = get_custom_field(tag)
            if field:
                errors.append(f"Required custom field missing: {field.name} ({tag})")
    
    # Validate present custom fields
    for tag, value in fields.items():
        field = get_custom_field(tag)
        if field:
            is_valid, error_msg = field.validate(value)
            if not is_valid:
                errors.append(error_msg)
    
    return len(errors) == 0, errors


def get_custom_field_description(tag: int) -> str:
    """Get human-readable description of custom field"""
    field = get_custom_field(tag)
    if not field:
        return f"Unknown custom field ({tag})"
    
    desc = f"{field.name} ({tag}): {field.description}"
    if field.required:
        desc += " [REQUIRED]"
    if field.values:
        desc += f" - Allowed values: {', '.join(field.values)}"
    
    return desc


def print_custom_fields_reference():
    """Print reference guide for all custom fields"""
    print("\n" + "="*80)
    print("CUSTOM FIELDS REFERENCE")
    print("="*80)
    
    categories = {
        "Trading Fields (5000-5999)": range(5000, 6000),
        "Cryptocurrency Fields (6000-6999)": range(6000, 7000),
        "Risk Management Fields (7000-7999)": range(7000, 8000),
        "Compliance Fields (8000-8999)": range(8000, 9000),
    }
    
    for category, tag_range in categories.items():
        fields_in_category = [f for t, f in CUSTOM_FIELDS.items() if t in tag_range]
        if fields_in_category:
            print(f"\n{category}")
            print("-" * 80)
            for field in fields_in_category:
                req = "[REQUIRED]" if field.required else "[OPTIONAL]"
                print(f"  {field.tag}: {field.name} {req}")
                print(f"      Type: {field.field_type.value}")
                if field.values:
                    print(f"      Values: {', '.join(field.values)}")
                if field.description:
                    print(f"      {field.description}")
                print()
    
    print("="*80 + "\n")


def print_message_requirements(msg_type: str):
    """Print custom field requirements for a message type"""
    print(f"\nCustom Fields for Message Type '{msg_type}':")
    print("-" * 60)
    
    required = get_required_custom_fields(msg_type)
    if required:
        print("\nREQUIRED:")
        for tag in required:
            field = get_custom_field(tag)
            if field:
                print(f"  {tag}: {field.name} - {field.description}")
    
    optional = get_optional_custom_fields(msg_type)
    if optional:
        print("\nOPTIONAL:")
        for tag in optional:
            field = get_custom_field(tag)
            if field:
                print(f"  {tag}: {field.name} - {field.description}")
    
    print()


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

if __name__ == '__main__':
    # Print reference guide
    print_custom_fields_reference()
    
    # Print requirements for specific messages
    print_message_requirements('A')  # Logon
    print_message_requirements('D')  # New Order Single
    
    # Example validation
    test_fields = {
        5004: "abc123def456ghi789jkl012mno345pq",  # Valid API key (32 chars)
        5005: "192.168.1.100",  # Valid IP
        5001: "SPOT",  # Valid account type
        5009: "API",  # Valid order source
        5002: "3",  # Valid risk level
    }
    
    is_valid, errors = validate_custom_fields('D', test_fields)
    print("\nValidation Test:")
    print(f"Valid: {is_valid}")
    if errors:
        print("Errors:")
        for error in errors:
            print(f"  - {error}")
