# FIX Gateway Simulator - FIXT 1.1 + FIX 5.0 SP2

A comprehensive FIX protocol gateway simulator for testing FIX client implementations without connecting to actual trading gateways.

## Features

✅ **Full Session Management**
- Logon/Logout handling
- Session sequence number tracking
- Heartbeat monitoring and generation
- Test request/response handling

✅ **Message Validation**
- Validates required FIX header fields
- Checksum verification
- Sequence number tracking
- Comprehensive error reporting

✅ **Protocol Support**
- FIXT 1.1 (Transport layer)
- FIX 5.0 SP2 (Application layer)
- Standard FIX message types

✅ **Logging & Inspection**
- Detailed message logging (console + file)
- Human-readable message display
- Raw FIX format inspection
- Validation status reporting

✅ **Supported Message Types**
- Logon (A)
- Logout (5)
- Heartbeat (0)
- TestRequest (1)
- Reject (3)
- New Order Single (D)
- And more...

## Quick Start

### 1. Start the Gateway Simulator

```bash
# Basic usage (default port 9878)
python3 fix_gateway_simulator.py

# Custom configuration
python3 fix_gateway_simulator.py --host 0.0.0.0 --port 9878 --sender-comp-id MY_GATEWAY
```

**Options:**
- `--host`: Host to bind to (default: 0.0.0.0)
- `--port`: Port to listen on (default: 9878)
- `--sender-comp-id`: SenderCompID for the gateway (default: FIX_GATEWAY_SIM)

### 2. Test with the Sample Client

**Demo Mode** (Automated test sequence):
```bash
python3 fix_client_test.py
```

**Interactive Mode** (Manual testing):
```bash
python3 fix_client_test.py interactive
```

In interactive mode, use these commands:
- `h` - Send heartbeat
- `t` - Send test request
- `o` - Send new order
- `l` - Logout and disconnect
- `q` - Quit

## How It Works

### Connection Flow

```
1. Client connects to simulator
2. Client sends Logon message
3. Simulator validates and responds with Logon
4. Session established - heartbeats begin
5. Client can send FIX messages
6. Simulator logs and validates all messages
7. Client sends Logout
8. Simulator acknowledges and closes session
```

### Message Inspection

All received messages are logged in detail:

```
================================================================================
RECEIVED from ('127.0.0.1', 52134)
Message Type: Logon
Raw: 8=FIXT.1.1 | 9=85 | 35=A | 49=TEST_CLIENT | 56=FIX_GATEWAY_SIM | ...
Details: {'Tag_8': 'FIXT.1.1', 'Tag_35': 'A', 'MsgType': 'Logon', ...}
Validation: Valid
================================================================================
```

## Configuration

### Gateway Configuration

The simulator accepts these parameters:

```python
simulator = FIXGatewaySimulator(
    host='0.0.0.0',           # Bind address
    port=9878,                 # Listen port
    sender_comp_id='GATEWAY'   # SenderCompID
)
```

### Client Configuration

When connecting your test suite:

```python
# Example connection parameters
HOST = 'localhost'
PORT = 9878
SENDER_COMP_ID = 'YOUR_CLIENT'    # Your client ID
TARGET_COMP_ID = 'FIX_GATEWAY_SIM' # Gateway ID (default)
```

## Message Format

### FIX Message Structure

```
8=FIXT.1.1|9=<length>|35=<msgtype>|49=<sender>|56=<target>|34=<seqnum>|52=<time>|...|10=<checksum>|
```

**Key Fields:**
- `8` = BeginString (FIXT.1.1)
- `9` = BodyLength
- `35` = MsgType
- `49` = SenderCompID
- `56` = TargetCompID
- `34` = MsgSeqNum
- `52` = SendingTime
- `10` = CheckSum

### Logon Message Example

```
8=FIXT.1.1|9=85|35=A|49=CLIENT|56=GATEWAY|34=1|52=20260128-10:30:00.123|98=0|108=30|1137=9|10=123|
```

Fields:
- `35=A` - Message type (Logon)
- `98=0` - EncryptMethod (None)
- `108=30` - HeartBtInt (30 seconds)
- `1137=9` - DefaultApplVerID (FIX50SP2)

### New Order Single Example

```
8=FIXT.1.1|9=150|35=D|49=CLIENT|56=GATEWAY|34=5|52=20260128-10:30:05.456|11=ORD123|55=BTC/USD|54=1|38=1.0|40=2|44=50000|59=0|60=20260128-10:30:05|10=234|
```

Fields:
- `35=D` - Message type (New Order Single)
- `11=ORD123` - ClOrdID
- `55=BTC/USD` - Symbol
- `54=1` - Side (1=Buy)
- `38=1.0` - OrderQty
- `40=2` - OrdType (Limit)
- `44=50000` - Price

## Integrating with Your Test Suite

### Python Example

```python
import socket

# Connect to simulator
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect(('localhost', 9878))

# Build logon message
logon = "8=FIXT.1.1\x019=85\x0135=A\x0149=YOUR_CLIENT\x0156=FIX_GATEWAY_SIM\x0134=1\x0152=20260128-10:30:00.123\x0198=0\x01108=30\x011137=9\x0110=123\x01"

# Send to simulator
sock.sendall(logon.encode('utf-8'))

# Receive response
response = sock.recv(4096)
print(response.decode('utf-8'))
```

### Java Example

```java
Socket socket = new Socket("localhost", 9878);
OutputStream out = socket.getOutputStream();
InputStream in = socket.getInputStream();

// Build and send logon
String logon = "8=FIXT.1.1\u00019=85\u000135=A...";
out.write(logon.getBytes());

// Read response
byte[] buffer = new byte[4096];
int bytesRead = in.read(buffer);
String response = new String(buffer, 0, bytesRead);
```

## Validation Features

The simulator validates:

1. **Required Header Fields**
   - BeginString (8)
   - BodyLength (9)
   - MsgType (35)
   - SenderCompID (49)
   - TargetCompID (56)
   - MsgSeqNum (34)
   - SendingTime (52)

2. **Checksum Verification**
   - Calculates expected checksum
   - Compares with received checksum
   - Rejects invalid messages

3. **Sequence Numbers**
   - Tracks incoming sequence
   - Logs sequence gaps
   - Maintains outgoing sequence

4. **Session Management**
   - Requires logon before other messages
   - Monitors heartbeat intervals
   - Detects connection timeouts

## Heartbeat Mechanism

### How Heartbeats Work

1. Client specifies `HeartBtInt` in logon (e.g., 30 seconds)
2. Both sides must send a message within the interval
3. If no application messages, send heartbeat (MsgType=0)
4. If no message received for 2.5x interval, connection is dead

### Heartbeat Flow

```
Time    Client              Gateway
0s      --> Logon (HB=30)
        <-- Logon (HB=30)
30s     --> Heartbeat
60s                         <-- Heartbeat
90s     --> Heartbeat
```

## Logging

### Log Files

All activity is logged to `fix_gateway.log`:

```
2026-01-28 10:30:00,123 - INFO - FIX Gateway Simulator started on 0.0.0.0:9878
2026-01-28 10:30:15,456 - INFO - New connection from ('127.0.0.1', 52134)
2026-01-28 10:30:16,789 - INFO - RECEIVED from ('127.0.0.1', 52134)
2026-01-28 10:30:16,790 - INFO - Message Type: Logon
2026-01-28 10:30:16,791 - INFO - Validation: Valid
2026-01-28 10:30:16,792 - INFO - Logon successful - session established
```

### Console Output

Real-time message display:

```
================================================================================
RECEIVED from ('127.0.0.1', 52134)
Message Type: NewOrderSingle
Raw: 8=FIXT.1.1 | 9=150 | 35=D | 49=TEST_CLIENT | ...
Details: {'Tag_11': 'ORD123', 'Tag_55': 'BTC/USD', ...}
Validation: Valid
================================================================================

New Order: ClOrdID=ORD123, Symbol=BTC/USD, Side=1=Buy, Qty=1.0
Order received and logged (no execution in simulator mode)

================================================================================
SENDING to ('127.0.0.1', 52134)
Message Type: Heartbeat
Raw: 8=FIXT.1.1 | 9=60 | 35=0 | 49=FIX_GATEWAY_SIM | ...
================================================================================
```

## Testing Scenarios

### 1. Valid Message Flow

```bash
# Terminal 1: Start simulator
python3 fix_gateway_simulator.py

# Terminal 2: Run test
python3 fix_client_test.py
```

Expected: All messages validated and logged successfully.

### 2. Invalid Checksum

Send a message with wrong checksum:

```python
# Deliberately corrupt checksum
msg = "8=FIXT.1.1\x019=50\x0135=0\x0149=CLIENT\x0156=GATEWAY\x0134=1\x0152=20260128-10:30:00\x0110=999\x01"
```

Expected: Simulator sends Reject message with reason "Invalid checksum".

### 3. Missing Required Field

Send message without SendingTime (52):

```python
# Missing tag 52
msg = "8=FIXT.1.1\x019=45\x0135=0\x0149=CLIENT\x0156=GATEWAY\x0134=1\x0110=123\x01"
```

Expected: Simulator sends Reject with reason "Missing SendingTime (tag 52)".

### 4. Sequence Number Gap

Send messages with sequence jump:

```python
# Send seq 1, then seq 5 (skipping 2-4)
```

Expected: Simulator logs warning about sequence gap but continues.

### 5. Connection Timeout

Connect, logon, then stop sending messages:

Expected: After 2.5 × HeartBtInt, simulator logs warning about potential dead connection.

## Troubleshooting

### Connection Refused

**Problem:** Cannot connect to simulator

**Solutions:**
- Check simulator is running: `netstat -an | grep 9878`
- Verify port is not in use
- Check firewall settings
- Try localhost instead of 0.0.0.0

### Messages Not Received

**Problem:** Simulator doesn't log received messages

**Solutions:**
- Verify SOH delimiter (`\x01` or chr(1))
- Check message has valid checksum
- Ensure complete message (ends with checksum field)
- View raw bytes: `print(repr(message))`

### Invalid Checksum

**Problem:** All messages rejected with checksum error

**Solutions:**
- Calculate checksum over everything before `10=` field
- Use modulo 256: `sum(ord(c) for c in msg) % 256`
- Format as 3 digits: `f"{checksum:03d}"`
- Include SOH characters in calculation

### Session Not Established

**Problem:** Logon sent but no response

**Solutions:**
- Check SenderCompID and TargetCompID match
- Verify BeginString is `FIXT.1.1`
- Ensure all required fields present
- Check log file for error messages

## Advanced Usage

### Custom Message Handlers

Extend the simulator to handle custom message types:

```python
class CustomFIXSession(FIXSession):
    def process_message(self, msg_str: str):
        msg = FIXMessage(msg_str)
        msg_type = msg.get_msg_type()
        
        if msg_type == 'G':  # OrderCancelReplaceRequest
            self.handle_cancel_replace(msg)
        else:
            super().process_message(msg_str)
    
    def handle_cancel_replace(self, msg: FIXMessage):
        # Custom handling
        logger.info(f"Cancel/Replace: {msg.get(11)}")
```

### Multiple Sessions

The simulator supports multiple concurrent sessions:

```python
# Client 1 connects
# Client 2 connects
# Both can trade simultaneously
```

Each session maintains independent:
- Sequence numbers
- Heartbeat intervals
- Connection state

### Persistence

To persist sequence numbers across restarts:

```python
import json

class PersistentFIXSession(FIXSession):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.load_state()
    
    def load_state(self):
        try:
            with open('session_state.json', 'r') as f:
                state = json.load(f)
                self.incoming_seq_num = state.get('in_seq', 1)
                self.outgoing_seq_num = state.get('out_seq', 1)
        except FileNotFoundError:
            pass
    
    def save_state(self):
        state = {
            'in_seq': self.incoming_seq_num,
            'out_seq': self.outgoing_seq_num
        }
        with open('session_state.json', 'w') as f:
            json.dump(state, f)
```

## FIX Protocol Reference

### Common Message Types

| MsgType | Name                    | Direction      |
|---------|-------------------------|----------------|
| 0       | Heartbeat               | Both           |
| 1       | TestRequest             | Both           |
| 2       | ResendRequest           | Both           |
| 3       | Reject                  | Both           |
| 5       | Logout                  | Both           |
| A       | Logon                   | Both           |
| D       | NewOrderSingle          | Client→Gateway |
| F       | OrderCancelRequest      | Client→Gateway |
| G       | OrderCancelReplaceReq   | Client→Gateway |
| 8       | ExecutionReport         | Gateway→Client |
| 9       | OrderCancelReject       | Gateway→Client |

### Key Field Tags

| Tag | Name           | Description                    |
|-----|----------------|--------------------------------|
| 8   | BeginString    | Protocol version               |
| 9   | BodyLength     | Message body length            |
| 35  | MsgType        | Message type                   |
| 49  | SenderCompID   | Sender's identifier            |
| 56  | TargetCompID   | Recipient's identifier         |
| 34  | MsgSeqNum      | Message sequence number        |
| 52  | SendingTime    | Time of message transmission   |
| 10  | CheckSum       | Three-byte checksum            |
| 98  | EncryptMethod  | Encryption method (0=None)     |
| 108 | HeartBtInt     | Heartbeat interval (seconds)   |
| 112 | TestReqID      | Test request identifier        |
| 1137| DefaultApplVer | Application version (9=FIX50SP2)|

## FAQ

**Q: Can I use this with production systems?**
A: No! This is a simulator for testing only. Never connect test code to production gateways.

**Q: Does it execute orders?**
A: No. The simulator logs orders but doesn't execute them or maintain an order book.

**Q: Can I modify it for FIX 4.4?**
A: Yes. Change BeginString to `FIX.4.4` and remove the DefaultApplVerID field.

**Q: How do I test error scenarios?**
A: Send invalid messages deliberately (wrong checksum, missing fields, etc.) to test your error handling.

**Q: Can it handle binary data?**
A: FIX is text-based with SOH delimiters. Binary data must be base64-encoded in appropriate fields.

## License

This tool is provided as-is for testing purposes. Use at your own risk.

## Contributing

Feel free to extend this simulator with:
- Additional message type handlers
- Order book simulation
- Market data generation
- Replay functionality
- Performance testing tools

## Support

For issues or questions:
1. Check the log file: `fix_gateway.log`
2. Enable debug logging
3. Review the FIX protocol specification
4. Test with the sample client first

---

**Happy Testing! 🚀**
