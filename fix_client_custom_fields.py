#!/usr/bin/env python3
"""
Test Client with Custom Fields Support
Demonstrates how to send custom FIX fields
"""

import socket
import time
import threading
from datetime import datetime
from collections import OrderedDict


class CustomFieldsClient:
    """FIX client with custom fields support"""
    
    SOH = '\x01'
    
    def __init__(self, host='localhost', port=9878, 
                 sender_comp_id='TEST_CLIENT', target_comp_id='FIX_GATEWAY_SIM'):
        self.host = host
        self.port = port
        self.sender_comp_id = sender_comp_id
        self.target_comp_id = target_comp_id
        
        self.socket = None
        self.seq_num = 1
        self.running = False
        self.logged_on = False
        
        self.heartbeat_interval = 30
        self.last_sent_time = time.time()
        self.last_received_time = time.time()
    
    def connect(self):
        """Connect to FIX gateway"""
        print(f"Connecting to {self.host}:{self.port}...")
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.connect((self.host, self.port))
        self.running = True
        print("Connected!")
        
        receiver = threading.Thread(target=self.receive_messages)
        receiver.daemon = True
        receiver.start()
    
    def disconnect(self):
        """Disconnect"""
        self.send_logout("Client disconnect")
        time.sleep(1)
        self.running = False
        if self.socket:
            self.socket.close()
    
    def build_message(self, msg_type, fields):
        """Build FIX message with custom fields"""
        msg_fields = OrderedDict()
        
        # Header
        msg_fields[8] = 'FIXT.1.1'
        msg_fields[35] = msg_type
        msg_fields[49] = self.sender_comp_id
        msg_fields[56] = self.target_comp_id
        msg_fields[34] = str(self.seq_num)
        msg_fields[52] = datetime.utcnow().strftime('%Y%m%d-%H:%M:%S.%f')[:-3]
        
        # Body fields (including custom)
        for tag, value in fields.items():
            if tag not in [8, 9, 10, 35, 49, 56, 34, 52]:
                msg_fields[tag] = str(value)
        
        # Build body
        body_fields = {k: v for k, v in msg_fields.items() if k not in [8, 9, 10]}
        body = ''.join([f"{tag}={value}{self.SOH}" for tag, value in body_fields.items()])
        body_length = len(body)
        
        # Build without checksum
        msg_without_checksum = f"8={msg_fields[8]}{self.SOH}9={body_length}{self.SOH}{body}"
        
        # Calculate checksum
        checksum = sum(ord(c) for c in msg_without_checksum) % 256
        checksum_str = f"{checksum:03d}"
        
        complete_msg = f"{msg_without_checksum}10={checksum_str}{self.SOH}"
        
        self.seq_num += 1
        return complete_msg
    
    def send_message(self, msg):
        """Send message"""
        print(f"\n>>> SENDING: {msg.replace(self.SOH, '|')}")
        self.socket.sendall(msg.encode('utf-8'))
        self.last_sent_time = time.time()
    
    def send_logon_with_custom_fields(self):
        """Send logon with custom fields"""
        fields = {
            98: '0',           # EncryptMethod
            108: self.heartbeat_interval,  # HeartBtInt
            1137: '9',         # DefaultApplVerID
            # Custom fields
            5004: 'abc123def456ghi789jkl012mno345pq',  # APIKey (32 chars)
            5005: '192.168.1.100',  # ClientIP
            5001: 'SPOT',      # AccountType
            5010: 'user123',   # UserID
            8000: 'VERIFIED',  # KYCStatus
        }
        
        print("\n=== Sending Logon with Custom Fields ===")
        print("Standard fields: EncryptMethod, HeartBtInt, DefaultApplVerID")
        print("Custom fields:")
        print("  5004: APIKey = abc123def456ghi789jkl012mno345pq")
        print("  5005: ClientIP = 192.168.1.100")
        print("  5001: AccountType = SPOT")
        print("  5010: UserID = user123")
        print("  8000: KYCStatus = VERIFIED")
        
        msg = self.build_message('A', fields)
        self.send_message(msg)
    
    def send_new_order_with_custom_fields(self, symbol='BTC/USD', side='1', 
                                         qty='1.0', price='50000'):
        """Send new order with custom fields"""
        cl_ord_id = f"ORD_{int(time.time()*1000)}"
        
        fields = {
            # Standard order fields
            11: cl_ord_id,
            55: symbol,
            54: side,
            38: qty,
            40: '2',  # Limit order
            44: price,
            59: '0',  # Day order
            60: datetime.utcnow().strftime('%Y%m%d-%H:%M:%S'),
            
            # Custom trading fields
            5009: 'API',       # OrderSource
            5001: 'SPOT',      # AccountType
            5002: '3',         # RiskLevel (1-5)
            5010: 'user123',   # UserID
            
            # Custom risk management fields
            7000: str(float(price) * 0.95),  # StopLoss (5% below)
            7001: str(float(price) * 1.10),  # TakeProfit (10% above)
            7002: '2.5',       # TrailingStopPercent
        }
        
        print("\n=== Sending New Order with Custom Fields ===")
        print(f"Standard: ClOrdID={cl_ord_id}, Symbol={symbol}, Side={side}, Qty={qty}, Price={price}")
        print("Custom fields:")
        print("  5009: OrderSource = API")
        print("  5001: AccountType = SPOT")
        print("  5002: RiskLevel = 3")
        print("  5010: UserID = user123")
        print(f"  7000: StopLoss = {fields[7000]}")
        print(f"  7001: TakeProfit = {fields[7001]}")
        print("  7002: TrailingStopPercent = 2.5")
        
        msg = self.build_message('D', fields)
        self.send_message(msg)
        return cl_ord_id
    
    def send_heartbeat(self, test_req_id=None):
        """Send heartbeat"""
        fields = {}
        if test_req_id:
            fields[112] = test_req_id
        msg = self.build_message('0', fields)
        self.send_message(msg)
    
    def send_logout(self, text="Goodbye"):
        """Send logout"""
        fields = {58: text}
        msg = self.build_message('5', fields)
        self.send_message(msg)
    
    def receive_messages(self):
        """Receive messages"""
        buffer = ""
        
        while self.running:
            try:
                data = self.socket.recv(4096)
                if not data:
                    print("Connection closed by server")
                    self.running = False
                    break
                
                buffer += data.decode('utf-8', errors='ignore')
                
                while '10=' in buffer:
                    checksum_pos = buffer.find('10=')
                    next_soh = buffer.find(self.SOH, checksum_pos)
                    
                    if next_soh == -1:
                        break
                    
                    msg_str = buffer[:next_soh + 1]
                    buffer = buffer[next_soh + 1:]
                    
                    self.process_message(msg_str)
                    self.last_received_time = time.time()
            
            except Exception as e:
                if self.running:
                    print(f"Error receiving: {e}")
                break
    
    def process_message(self, msg_str):
        """Process message"""
        print(f"\n<<< RECEIVED: {msg_str.replace(self.SOH, '|')}")
        
        fields = {}
        parts = msg_str.split(self.SOH)
        for part in parts:
            if '=' in part:
                tag, value = part.split('=', 1)
                fields[int(tag)] = value
        
        msg_type = fields.get(35, '')
        
        if msg_type == 'A':
            print("✓ Logon accepted - session established!")
            self.logged_on = True
            
            # Check if custom fields were echoed back
            if 5004 in fields or 5005 in fields:
                print("✓ Custom fields were echoed in response!")
        
        elif msg_type == '0':
            print("✓ Heartbeat received")
        elif msg_type == '1':
            test_req_id = fields.get(112)
            print(f"✓ TestRequest received: {test_req_id}")
            self.send_heartbeat(test_req_id)
        elif msg_type == '5':
            print("✓ Logout acknowledged")
            self.running = False
        elif msg_type == '3':
            reason = fields.get(58, 'Unknown')
            print(f"✗ Message rejected: {reason}")
    
    def heartbeat_monitor(self):
        """Monitor heartbeats"""
        while self.running:
            time.sleep(1)
            
            if not self.logged_on:
                continue
            
            current_time = time.time()
            time_since_sent = current_time - self.last_sent_time
            
            if time_since_sent >= self.heartbeat_interval:
                self.send_heartbeat()


def demo_custom_fields():
    """Demo with custom fields"""
    print("""
╔═══════════════════════════════════════════════════════════╗
║       Custom Fields Test Client Demo                     ║
╚═══════════════════════════════════════════════════════════╝
    """)
    
    client = CustomFieldsClient()
    
    try:
        # Connect
        client.connect()
        
        # Start heartbeat
        hb_thread = threading.Thread(target=client.heartbeat_monitor)
        hb_thread.daemon = True
        hb_thread.start()
        
        # Send logon with custom fields
        client.send_logon_with_custom_fields()
        time.sleep(2)
        
        if client.logged_on:
            # Send orders with custom fields
            print("\n" + "="*60)
            client.send_new_order_with_custom_fields(
                symbol='BTC/USD', 
                side='1',  # Buy
                qty='0.5', 
                price='50000'
            )
            time.sleep(2)
            
            print("\n" + "="*60)
            client.send_new_order_with_custom_fields(
                symbol='ETH/USD', 
                side='2',  # Sell
                qty='10', 
                price='3000'
            )
            time.sleep(2)
            
            # Wait for heartbeats
            print("\n=== Waiting 5 seconds ===")
            time.sleep(5)
        
        # Disconnect
        print("\n=== Logging out ===")
        client.disconnect()
        
        print("\n✓ Demo completed!")
        print("\nCheck the gateway logs to see custom field validation and processing.")
    
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        client.running = False


def test_invalid_custom_fields():
    """Test invalid custom field values"""
    print("""
╔═══════════════════════════════════════════════════════════╗
║       Testing Invalid Custom Fields                       ║
╚═══════════════════════════════════════════════════════════╝
    """)
    
    client = CustomFieldsClient()
    
    try:
        client.connect()
        
        # Test 1: Invalid API key (wrong length)
        print("\n=== Test 1: Invalid API Key (too short) ===")
        fields = {
            98: '0',
            108: 30,
            1137: '9',
            5004: 'short_key',  # Should be 32 chars
            5005: '192.168.1.100',
        }
        msg = client.build_message('A', fields)
        client.send_message(msg)
        time.sleep(2)
        
        # Test 2: Invalid IP address
        print("\n=== Test 2: Invalid IP Address ===")
        fields = {
            98: '0',
            108: 30,
            1137: '9',
            5004: 'abc123def456ghi789jkl012mno345pq',
            5005: '999.999.999.999',  # Invalid IP
        }
        msg = client.build_message('A', fields)
        client.send_message(msg)
        time.sleep(2)
        
        # Test 3: Invalid enum value
        print("\n=== Test 3: Invalid Account Type ===")
        fields = {
            98: '0',
            108: 30,
            1137: '9',
            5004: 'abc123def456ghi789jkl012mno345pq',
            5005: '192.168.1.100',
            5001: 'INVALID_TYPE',  # Should be SPOT, MARGIN, FUTURES, or OPTIONS
        }
        msg = client.build_message('A', fields)
        client.send_message(msg)
        time.sleep(2)
        
        print("\n✓ Invalid field tests completed")
        print("Check the gateway logs to see rejection messages")
        
        client.disconnect()
    
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        client.running = False


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'test-invalid':
        test_invalid_custom_fields()
    else:
        demo_custom_fields()
