# Quick Start Guide - FIX Gateway Simulator

## 🚀 Getting Started in 3 Steps

### Step 1: Start the Gateway Simulator

Open a terminal and run:

```bash
python3 fix_gateway_simulator.py
```

You should see:

```
╔═══════════════════════════════════════════════════════════╗
║        FIX Gateway Simulator - FIXT 1.1 + FIX50SP2       ║
╚═══════════════════════════════════════════════════════════╝

2026-01-28 10:30:00 - INFO - FIX Gateway Simulator started on 0.0.0.0:9878
2026-01-28 10:30:00 - INFO - SenderCompID: FIX_GATEWAY_SIM
2026-01-28 10:30:00 - INFO - Supported: FIXT 1.1 + FIX 5.0 SP2
2026-01-28 10:30:00 - INFO - Waiting for connections...
2026-01-28 10:30:00 - INFO - Logs are being written to: fix_gateway.log
```

✅ The simulator is now running and ready to accept connections!

### Step 2: Test with Sample Client

Open a NEW terminal (keep the simulator running) and run:

```bash
python3 fix_client_test.py
```

You'll see the automated test sequence:

```
=== Sending Logon ===
>>> SENDING: 8=FIXT.1.1|9=85|35=A|...

<<< RECEIVED: 8=FIXT.1.1|9=85|35=A|...
✓ Logon accepted - session established!

=== Sending Test Request ===
>>> SENDING: 8=FIXT.1.1|9=60|35=1|...

=== Sending New Order (Buy BTC) ===
>>> SENDING: 8=FIXT.1.1|9=150|35=D|...

=== Waiting for heartbeats (10 seconds) ===

✓ Demo completed successfully!
```

### Step 3: View Detailed Logs

Check the log file to see all message details:

```bash
tail -f fix_gateway.log
```

Or for full details:

```bash
cat fix_gateway.log
```

---

## 📝 Using with Your Test Suite

### Configuration

Update your test suite with these connection parameters:

```python
FIX_HOST = 'localhost'  # or '127.0.0.1'
FIX_PORT = 9878
SENDER_COMP_ID = 'YOUR_TEST_SUITE'
TARGET_COMP_ID = 'FIX_GATEWAY_SIM'
```

### Example: Sending a Logon Message

```python
import socket

# FIX SOH delimiter
SOH = '\x01'

# Build logon message
fields = [
    '8=FIXT.1.1',                          # BeginString
    '9=85',                                 # BodyLength (calculate actual)
    '35=A',                                 # MsgType = Logon
    '49=YOUR_TEST_SUITE',                   # SenderCompID
    '56=FIX_GATEWAY_SIM',                   # TargetCompID
    '34=1',                                 # MsgSeqNum
    '52=20260128-10:30:00.123',            # SendingTime
    '98=0',                                 # EncryptMethod = None
    '108=30',                               # HeartBtInt = 30 seconds
    '1137=9',                               # DefaultApplVerID = FIX50SP2
    '10=123'                                # CheckSum (calculate actual)
]

message = SOH.join(fields) + SOH

# Connect and send
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect(('localhost', 9878))
sock.sendall(message.encode('utf-8'))

# Receive response
response = sock.recv(4096)
print(response.decode('utf-8'))
```

---

## 🎯 Interactive Testing Mode

For manual testing, use interactive mode:

```bash
python3 fix_client_test.py interactive
```

Available commands:
- `h` - Send heartbeat
- `t` - Send test request  
- `o` - Send new order (interactive prompts)
- `l` - Logout and disconnect
- `q` - Quit

Example session:

```
>>> o
Symbol (BTC/USD): ETH/USD
Side (1=Buy, 2=Sell) [1]: 2
Quantity [1.0]: 5.0
Price [50000]: 3000

>>> SENDING: 8=FIXT.1.1|9=150|35=D|11=ORD_1738060800123|55=ETH/USD|54=2|38=5.0|...
```

---

## 🔍 What to Check in Logs

### 1. Message Validation

Look for validation status:

```
Validation: Valid
```

Or error messages:

```
Validation failed: Missing SendingTime (tag 52)
```

### 2. Sequence Numbers

Verify sequence tracking:

```
INFO - Sequence number gap: expected 3, got 5
```

### 3. Heartbeats

Check heartbeat activity:

```
INFO - Heartbeat received
INFO - Sent heartbeat
```

### 4. Session Lifecycle

Monitor connection status:

```
INFO - New connection from ('127.0.0.1', 52134)
INFO - Logon successful - session established
INFO - Logout request: Client disconnect
INFO - Closing session with ('127.0.0.1', 52134)
```

---

## ⚠️ Common Issues and Solutions

### Issue 1: Connection Refused

**Symptom:** `ConnectionRefusedError: [Errno 111] Connection refused`

**Solution:**
- Ensure simulator is running first
- Check port 9878 is not in use: `netstat -an | grep 9878`
- Try connecting to `127.0.0.1` instead of `localhost`

### Issue 2: Invalid Checksum

**Symptom:** `Validation failed: Invalid checksum`

**Solution:**
- Calculate checksum correctly: `sum(ord(c) for c in msg_before_checksum) % 256`
- Format as 3 digits: `f"{checksum:03d}"`
- Include all SOH characters in calculation

### Issue 3: No Response

**Symptom:** Message sent but no response received

**Solution:**
- Check required fields are present (8, 9, 35, 49, 56, 34, 52, 10)
- Verify message ends with checksum field and SOH
- Look for errors in fix_gateway.log

### Issue 4: Heartbeat Timeout

**Symptom:** `No message received for X seconds - connection may be dead`

**Solution:**
- Send heartbeats within the HeartBtInt interval
- Implement heartbeat monitoring in your client
- Check network connectivity

---

## 📊 Testing Checklist

Use this checklist to verify your test suite:

- [ ] Successfully connects to simulator
- [ ] Sends valid logon with correct fields
- [ ] Receives and parses logon response
- [ ] Implements heartbeat mechanism
- [ ] Handles received heartbeats
- [ ] Sends test requests when needed
- [ ] Validates message checksums
- [ ] Tracks sequence numbers
- [ ] Sends properly formatted orders
- [ ] Handles session rejects
- [ ] Performs graceful logout

---

## 🛠️ Customization

### Change Port

```bash
python3 fix_gateway_simulator.py --port 9999
```

### Change Gateway ID

```bash
python3 fix_gateway_simulator.py --sender-comp-id MY_CUSTOM_GATEWAY
```

### Bind to Specific Interface

```bash
python3 fix_gateway_simulator.py --host 192.168.1.100
```

---

## 📚 Next Steps

1. **Read the README.md** for comprehensive documentation
2. **Review fix_client_test.py** for implementation examples
3. **Check fix_gateway.log** for detailed message traces
4. **Adapt the code** for your specific testing needs

---

## 💡 Pro Tips

1. **Keep the simulator running** while developing your test suite
2. **Use interactive mode** to test edge cases manually
3. **Monitor the log file** in real-time with `tail -f fix_gateway.log`
4. **Test invalid messages** to verify error handling
5. **Check sequence numbers** to ensure proper tracking

---

## 🎓 Learning Resources

**FIX Protocol Basics:**
- BeginString: Protocol version (FIXT.1.1)
- BodyLength: Length of message body
- MsgType: Type of message (A=Logon, D=Order, etc.)
- CheckSum: Integrity check (sum of bytes % 256)

**Session Flow:**
```
1. Connect → 2. Logon → 3. Messages → 4. Heartbeats → 5. Logout → 6. Disconnect
```

**Required Fields (Every Message):**
- 8 (BeginString)
- 9 (BodyLength)
- 35 (MsgType)
- 49 (SenderCompID)
- 56 (TargetCompID)
- 34 (MsgSeqNum)
- 52 (SendingTime)
- 10 (CheckSum)

---

## ✅ Success Indicators

Your test suite is working correctly if you see:

✅ "Logon successful - session established" in logs
✅ Regular heartbeat exchanges
✅ "Validation: Valid" for all messages
✅ Correct sequence number tracking
✅ Clean logout on disconnect

---

**Need Help?** Check the detailed README.md or review the log file for errors.

**Happy Testing! 🚀**
