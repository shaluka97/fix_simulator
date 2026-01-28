# Adding Custom Fields to FIX Gateway Simulator

## Overview

This enhanced gateway simulator supports custom FIX fields, allowing you to simulate your gateway's proprietary fields and validation rules. This guide shows you how to add, configure, and validate custom fields.

## Quick Start

### 1. Define Your Custom Fields

Edit `custom_fields.py` and add your fields to the `CUSTOM_FIELDS` dictionary:

```python
CUSTOM_FIELDS = {
    5000: CustomField(
        tag=5000,
        name="YourFieldName",
        field_type=FieldType.STRING,
        required=False,
        values=["VALUE1", "VALUE2"],  # Optional: allowed values
        validator=your_custom_validator,  # Optional: custom validation function
        description="Description of your field"
    ),
}
```

### 2. Configure Message Requirements

Specify which messages require your custom fields:

```python
MESSAGE_CUSTOM_FIELDS = {
    'A': {  # Logon
        'required': [5000],  # Must be present
        'optional': [5001, 5002],  # May be present
    },
    'D': {  # New Order
        'required': [],
        'optional': [5000, 5001],
    },
}
```

### 3. Run Enhanced Gateway

```bash
python3 fix_gateway_simulator_enhanced.py
```

### 4. Test with Custom Fields

```bash
python3 fix_client_custom_fields.py
```

---

## Complete Example: Adding a Custom Field

Let's add a "TradingLimitLevel" field that restricts trading based on user tier.

### Step 1: Define the Field

```python
# In custom_fields.py, add to CUSTOM_FIELDS:

5020: CustomField(
    tag=5020,
    name="TradingLimitLevel",
    field_type=FieldType.INT,
    required=False,
    validator=lambda x: 1 <= int(x) <= 10,  # Must be 1-10
    description="Trading limit tier (1=lowest, 10=highest)"
),
```

### Step 2: Add Validation Logic (Optional)

```python
def validate_trading_limit(value: str) -> bool:
    """Validate trading limit level"""
    try:
        level = int(value)
        return 1 <= level <= 10
    except:
        return False

# Assign to field
CUSTOM_FIELDS[5020].validator = validate_trading_limit
```

### Step 3: Require in Logon Message

```python
MESSAGE_CUSTOM_FIELDS = {
    'A': {  # Logon
        'required': [5020],  # TradingLimitLevel required at login
        'optional': [],
    },
}
```

### Step 4: Use in Client

```python
# In your test client:
fields = {
    98: '0',
    108: 30,
    1137: '9',
    5020: '5',  # TradingLimitLevel = 5
}
msg = build_message('A', fields)
```

### Step 5: Add Business Logic (Optional)

In `fix_gateway_simulator_enhanced.py`, modify `handle_new_order`:

```python
def handle_new_order(self, msg: FIXMessage):
    # Get trading limit from session
    trading_limit = self.session_data.get(5020)
    
    if trading_limit:
        limit_level = int(trading_limit)
        order_value = float(msg.get(38)) * float(msg.get(44, 0))
        
        # Example: Tier 1-3 limited to $1000, Tier 4-7 to $10k, Tier 8-10 unlimited
        if limit_level <= 3 and order_value > 1000:
            logger.warning(f"Order exceeds limit for tier {limit_level}")
            self.send_reject(msg, "Order value exceeds trading limit")
            return
        elif limit_level <= 7 and order_value > 10000:
            logger.warning(f"Order exceeds limit for tier {limit_level}")
            self.send_reject(msg, "Order value exceeds trading limit")
            return
    
    # Continue with normal order handling
    # ...
```

---

## Field Types

### Available Field Types

```python
class FieldType(Enum):
    STRING = "string"          # Text field
    INT = "int"                # Integer number
    FLOAT = "float"            # Decimal number
    CHAR = "char"              # Single character
    UTCTIMESTAMP = "utctimestamp"  # UTC timestamp
    UTCDATE = "utcdate"        # UTC date
    BOOLEAN = "boolean"        # Y/N flag
    MULTIVALUE = "multivalue"  # Multiple values separated by space
```

### Type Examples

```python
# String field
5000: CustomField(
    tag=5000,
    name="Username",
    field_type=FieldType.STRING,
),

# Integer field
5001: CustomField(
    tag=5001,
    name="AccountID",
    field_type=FieldType.INT,
),

# Float field
5002: CustomField(
    tag=5002,
    name="MaxLeverage",
    field_type=FieldType.FLOAT,
    validator=lambda x: float(x) > 0,
),

# Enum field (restricted values)
5003: CustomField(
    tag=5003,
    name="AccountStatus",
    field_type=FieldType.STRING,
    values=["ACTIVE", "SUSPENDED", "CLOSED"],
),

# Boolean field
5004: CustomField(
    tag=5004,
    name="AllowShortSelling",
    field_type=FieldType.BOOLEAN,  # Must be Y or N
),

# Character field
5005: CustomField(
    tag=5005,
    name="PriorityFlag",
    field_type=FieldType.CHAR,  # Single character
    values=["H", "M", "L"],  # High, Medium, Low
),
```

---

## Custom Validators

### Simple Validator

```python
def validate_order_id(value: str) -> bool:
    """Order ID must be 10 alphanumeric characters"""
    return len(value) == 10 and value.isalnum()

CUSTOM_FIELDS[5100] = CustomField(
    tag=5100,
    name="InternalOrderID",
    field_type=FieldType.STRING,
    validator=validate_order_id,
)
```

### Complex Validator

```python
def validate_crypto_wallet(address: str) -> bool:
    """Validate cryptocurrency wallet address"""
    # Bitcoin address validation
    if address.startswith('1') or address.startswith('3'):
        return 26 <= len(address) <= 35
    # Ethereum address validation
    elif address.startswith('0x'):
        return len(address) == 42 and all(c in '0123456789abcdefABCDEF' for c in address[2:])
    return False

CUSTOM_FIELDS[6000] = CustomField(
    tag=6000,
    name="WalletAddress",
    field_type=FieldType.STRING,
    validator=validate_crypto_wallet,
)
```

### Range Validator

```python
def validate_percentage(value: str) -> bool:
    """Must be between 0 and 100"""
    try:
        val = float(value)
        return 0 <= val <= 100
    except:
        return False

CUSTOM_FIELDS[7000] = CustomField(
    tag=7000,
    name="StopLossPercent",
    field_type=FieldType.FLOAT,
    validator=validate_percentage,
)
```

### Conditional Validator

```python
def validate_price(value: str, symbol: str = None) -> bool:
    """Validate price based on symbol"""
    try:
        price = float(value)
        if price <= 0:
            return False
        
        # Example: Crypto prices have different ranges
        if symbol and 'BTC' in symbol:
            return 1000 <= price <= 200000  # BTC range
        elif symbol and 'ETH' in symbol:
            return 100 <= price <= 10000    # ETH range
        
        return True
    except:
        return False
```

---

## Tag Number Ranges

Use these ranges to organize your custom fields:

```
Standard FIX:    1-4999      (Reserved by FIX protocol)
Your Custom:     5000-9999   (Available for custom use)
Organizational:  10000+      (Available for custom use)
```

### Recommended Organization

```python
# Trading fields: 5000-5999
5000-5099: Account management
5100-5199: Order parameters
5200-5299: Risk management
5300-5399: Trading sessions

# Cryptocurrency: 6000-6999
6000-6099: Wallet management
6100-6199: Blockchain data
6200-6299: Token information

# Risk/Compliance: 7000-7999
7000-7099: Risk limits
7100-7199: Compliance data
7200-7299: Regulatory fields

# System/Infrastructure: 8000-8999
8000-8099: Authentication
8100-8199: Routing
8200-8299: Performance
```

---

## Message-Specific Configuration

### Require Fields for Specific Messages

```python
MESSAGE_CUSTOM_FIELDS = {
    'A': {  # Logon
        'required': [5004, 5005],  # APIKey, ClientIP required
        'optional': [5001, 8000],  # AccountType, KYCStatus optional
    },
    
    'D': {  # New Order Single
        'required': [5009],        # OrderSource required
        'optional': [5001, 5002, 5003, 7000, 7001],  # Various optional
    },
    
    'F': {  # Order Cancel
        'required': [],
        'optional': [5010],  # UserID
    },
}
```

### Multiple Required Fields

```python
'A': {  # Logon must have all of these
    'required': [
        5004,  # APIKey
        5005,  # ClientIP
        5010,  # UserID
        8000,  # KYCStatus
    ],
    'optional': [5001, 5002],
},
```

### No Custom Fields Required

```python
'0': {  # Heartbeat - no custom fields needed
    'required': [],
    'optional': [],
},
```

---

## Advanced Features

### 1. Session-Level Data

Store custom field data at session level:

```python
def handle_logon(self, msg: FIXMessage):
    # Store custom fields for later use
    custom_fields = msg.get_custom_fields()
    self.session_data.update(custom_fields)
    
    # Later, access in order handling:
    account_type = self.session_data.get(5001)  # AccountType from logon
```

### 2. Field Dependencies

Validate fields that depend on each other:

```python
def validate_custom_fields(msg_type: str, fields: Dict[int, str]):
    # If StopLoss is present, TakeProfit should be too
    if 7000 in fields and 7001 not in fields:
        return False, ["StopLoss requires TakeProfit"]
    
    # If leverage > 1, must specify risk level
    if 5003 in fields:
        leverage = float(fields[5003])
        if leverage > 1 and 5002 not in fields:
            return False, ["High leverage requires RiskLevel field"]
    
    return True, []
```

### 3. Dynamic Validation

Validate based on message content:

```python
def validate_order_custom_fields(msg: FIXMessage) -> tuple[bool, str]:
    """Custom validation for order messages"""
    
    # Get order details
    order_qty = float(msg.get(38, 0))
    price = float(msg.get(44, 0))
    order_value = order_qty * price
    
    # Check custom limit field
    max_order_value = msg.get(5008)  # MaxOrderValue
    if max_order_value and order_value > float(max_order_value):
        return False, f"Order value ${order_value} exceeds limit ${max_order_value}"
    
    # Check risk level vs order size
    risk_level = msg.get(5002)  # RiskLevel
    if risk_level:
        level = int(risk_level)
        if level <= 2 and order_value > 1000:
            return False, f"Risk level {level} limited to $1000 orders"
    
    return True, "OK"
```

### 4. Echo Fields in Response

Configure which custom fields to echo back:

```python
# In gateway startup:
simulator = FIXGatewaySimulator(
    host='0.0.0.0',
    port=9878,
    sender_comp_id='GATEWAY',
    echo_custom_fields=[5001, 5004, 5010]  # Echo these back in logon response
)
```

---

## Testing Custom Fields

### Test Valid Fields

```bash
python3 fix_client_custom_fields.py
```

Expected: All messages accepted, custom fields logged.

### Test Invalid Fields

```bash
python3 fix_client_custom_fields.py test-invalid
```

Expected: Rejection messages for invalid field values.

### View Field Reference

```bash
python3 fix_gateway_simulator_enhanced.py --show-custom-fields
```

Displays all configured custom fields and their properties.

---

## Real-World Examples

### Example 1: Cryptocurrency Exchange

```python
# Wallet and token fields
CUSTOM_FIELDS = {
    6000: CustomField(
        tag=6000,
        name="DepositAddress",
        field_type=FieldType.STRING,
        required=False,
        validator=validate_crypto_address,
    ),
    
    6001: CustomField(
        tag=6001,
        name="WithdrawalAddress",
        field_type=FieldType.STRING,
        required=False,
        validator=validate_crypto_address,
    ),
    
    6002: CustomField(
        tag=6002,
        name="NetworkFee",
        field_type=FieldType.FLOAT,
        required=False,
    ),
    
    6003: CustomField(
        tag=6003,
        name="TokenStandard",
        field_type=FieldType.STRING,
        values=["ERC20", "BEP20", "TRC20", "NATIVE"],
    ),
}
```

### Example 2: Risk Management

```python
# Risk and compliance fields
CUSTOM_FIELDS = {
    7000: CustomField(
        tag=7000,
        name="DailyVolumeLimit",
        field_type=FieldType.FLOAT,
        required=False,
    ),
    
    7001: CustomField(
        tag=7001,
        name="DailyVolumeUsed",
        field_type=FieldType.FLOAT,
        required=False,
    ),
    
    7002: CustomField(
        tag=7002,
        name="MaxPositionSize",
        field_type=FieldType.FLOAT,
        required=False,
    ),
    
    7003: CustomField(
        tag=7003,
        name="RiskScore",
        field_type=FieldType.INT,
        validator=lambda x: 0 <= int(x) <= 100,
    ),
}
```

### Example 3: Multi-Market Trading

```python
# Market and venue fields
CUSTOM_FIELDS = {
    5500: CustomField(
        tag=5500,
        name="TradingVenue",
        field_type=FieldType.STRING,
        values=["SPOT", "FUTURES", "OPTIONS", "PERPETUAL"],
        required=True,  # Must specify venue
    ),
    
    5501: CustomField(
        tag=5501,
        name="MarketSegment",
        field_type=FieldType.STRING,
        values=["RETAIL", "INSTITUTIONAL", "PRO"],
    ),
    
    5502: CustomField(
        tag=5502,
        name="ExchangeCode",
        field_type=FieldType.STRING,
        description="Exchange/venue identifier",
    ),
}
```

---

## Debugging

### Enable Debug Logging

```python
# In fix_gateway_simulator_enhanced.py
logging.basicConfig(level=logging.DEBUG)
```

### Check Field Processing

Look for these log messages:

```
INFO - Custom fields enabled: 20 fields available
INFO - Custom Fields:
INFO -   TradingLimitLevel (5020): Trading limit tier = 5
INFO - Validation: Valid
```

### View Custom Field Errors

```
WARNING - Validation failed: RiskLevel (5002) has invalid int format
WARNING - Validation failed: AccountType must be one of ['SPOT', 'MARGIN', 'FUTURES', 'OPTIONS'], got INVALID
```

---

## Best Practices

### 1. **Use Meaningful Tag Numbers**

```python
# Good: Organized by category
5000-5099: Account fields
5100-5199: Order fields

# Bad: Random numbers
5000, 5873, 5234, 6012  # Hard to organize
```

### 2. **Provide Clear Descriptions**

```python
# Good
description="Maximum leverage allowed for this account (1.0 - 100.0)"

# Bad
description="Max lev"  # Too short, unclear
```

### 3. **Validate Thoroughly**

```python
# Good: Multiple validation layers
field_type=FieldType.FLOAT,  # Type check
validator=lambda x: 1.0 <= float(x) <= 100.0,  # Range check

# Bad: No validation
field_type=FieldType.STRING,  # Could be anything
```

### 4. **Document Dependencies**

```python
# Document field relationships
"""
Field 5002 (RiskLevel) is required when:
- Field 5003 (MaxLeverage) > 1.0
- Field 5001 (AccountType) = "MARGIN"
"""
```

### 5. **Test All Scenarios**

- Valid values
- Invalid values
- Missing required fields
- Field dependencies
- Edge cases

---

## Troubleshooting

### Custom Fields Not Recognized

**Problem:** Fields are sent but not logged as custom

**Solution:**
- Verify field is defined in `CUSTOM_FIELDS`
- Check `custom_fields.py` is in same directory
- Restart gateway after changes

### Validation Always Fails

**Problem:** Valid values rejected

**Solution:**
- Check validator function logic
- Test validator independently:
  ```python
  validator = CUSTOM_FIELDS[5000].validator
  print(validator("test_value"))  # Should return True
  ```
- Check field type matches value format

### Required Fields Not Enforced

**Problem:** Messages accepted without required custom fields

**Solution:**
- Verify field is in `MESSAGE_CUSTOM_FIELDS['X']['required']`
- Check message type matches (e.g., 'A' for Logon)
- Restart gateway after configuration changes

---

## Summary

1. **Define** fields in `custom_fields.py`
2. **Configure** message requirements
3. **Validate** with custom validators
4. **Test** with sample client
5. **Monitor** gateway logs

Custom fields give you complete control over your gateway simulation, allowing you to test real-world scenarios with your proprietary field requirements!

---

**Questions?** Check the example fields in `custom_fields.py` for reference implementations.
