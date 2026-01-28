#!/usr/bin/env python3
"""
Sample FIX Client - for testing the FIX Gateway Simulator
"""

import socket
import time
import threading
from datetime import datetime
from collections import OrderedDict


class SimpleFIXClient:
    """Simple FIX client for testing"""
    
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
        
        # Start receiver thread
        receiver = threading.Thread(target=self.receive_messages)
        receiver.daemon = True
        receiver.start()
    
    def disconnect(self):
        """Disconnect from gateway"""
        self.send_logout("Client disconnect")
        time.sleep(1)
        self.running = False
        if self.socket:
            self.socket.close()
    
    def build_message(self, msg_type, fields):
        """Build a FIX message"""
        msg_fields = OrderedDict()
        
        # Header
        msg_fields[8] = 'FIXT.1.1'  # BeginString
        msg_fields[35] = msg_type  # MsgType
        msg_fields[49] = self.sender_comp_id  # SenderCompID
        msg_fields[56] = self.target_comp_id  # TargetCompID
        msg_fields[34] = str(self.seq_num)  # MsgSeqNum
        msg_fields[52] = datetime.utcnow().strftime('%Y%m%d-%H:%M:%S.%f')[:-3]  # SendingTime
        
        # Body fields
        for tag, value in fields.items():
            if tag not in [8, 9, 10, 35, 49, 56, 34, 52]:
                msg_fields[tag] = str(value)
        
        # Build body
        body_fields = {k: v for k, v in msg_fields.items() if k not in [8, 9, 10]}
        body = ''.join([f"{tag}={value}{self.SOH}" for tag, value in body_fields.items()])
        
        # Calculate body length
        body_length = len(body)
        
        # Build message without checksum
        msg_without_checksum = f"8={msg_fields[8]}{self.SOH}9={body_length}{self.SOH}{body}"
        
        # Calculate checksum
        checksum = sum(ord(c) for c in msg_without_checksum) % 256
        checksum_str = f"{checksum:03d}"
        
        # Complete message
        complete_msg = f"{msg_without_checksum}10={checksum_str}{self.SOH}"
        
        self.seq_num += 1
        return complete_msg
    
    def send_message(self, msg):
        """Send FIX message"""
        print(f"\n>>> SENDING: {msg.replace(self.SOH, '|')}")
        self.socket.sendall(msg.encode('utf-8'))
        self.last_sent_time = time.time()
    
    def send_logon(self):
        """Send logon message"""
        fields = {
            98: '0',  # EncryptMethod = None
            108: self.heartbeat_interval,  # HeartBtInt
            1137: '9'  # DefaultApplVerID = FIX50SP2
        }
        msg = self.build_message('A', fields)
        self.send_message(msg)
    
    def send_heartbeat(self, test_req_id=None):
        """Send heartbeat"""
        fields = {}
        if test_req_id:
            fields[112] = test_req_id  # TestReqID
        msg = self.build_message('0', fields)
        self.send_message(msg)
    
    def send_test_request(self):
        """Send test request"""
        test_req_id = f"TEST_{int(time.time())}"
        fields = {112: test_req_id}
        msg = self.build_message('1', fields)
        self.send_message(msg)
    
    def send_logout(self, text="Goodbye"):
        """Send logout"""
        fields = {58: text}  # Text
        msg = self.build_message('5', fields)
        self.send_message(msg)
    
    def send_new_order(self, symbol='BTC/USD', side='1', qty='1.0', price='50000'):
        """Send new order single"""
        cl_ord_id = f"ORD_{int(time.time()*1000)}"
        fields = {
            11: cl_ord_id,  # ClOrdID
            55: symbol,  # Symbol
            54: side,  # Side (1=Buy, 2=Sell)
            38: qty,  # OrderQty
            40: '2',  # OrdType (2=Limit)
            44: price,  # Price
            59: '0',  # TimeInForce (0=Day)
            60: datetime.utcnow().strftime('%Y%m%d-%H:%M:%S'),  # TransactTime
        }
        msg = self.build_message('D', fields)
        self.send_message(msg)
        return cl_ord_id
    
    def receive_messages(self):
        """Receive and process messages"""
        buffer = ""
        
        while self.running:
            try:
                data = self.socket.recv(4096)
                if not data:
                    print("Connection closed by server")
                    self.running = False
                    break
                
                buffer += data.decode('utf-8', errors='ignore')
                
                # Process complete messages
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
        """Process received message"""
        print(f"\n<<< RECEIVED: {msg_str.replace(self.SOH, '|')}")
        
        # Parse message
        fields = {}
        parts = msg_str.split(self.SOH)
        for part in parts:
            if '=' in part:
                tag, value = part.split('=', 1)
                fields[int(tag)] = value
        
        msg_type = fields.get(35, '')
        
        if msg_type == 'A':  # Logon
            print("✓ Logon accepted - session established!")
            self.logged_on = True
        elif msg_type == '0':  # Heartbeat
            print("✓ Heartbeat received")
        elif msg_type == '1':  # TestRequest
            test_req_id = fields.get(112)
            print(f"✓ TestRequest received: {test_req_id} - sending heartbeat")
            self.send_heartbeat(test_req_id)
        elif msg_type == '5':  # Logout
            print("✓ Logout acknowledged")
            self.running = False
        elif msg_type == '3':  # Reject
            reason = fields.get(58, 'Unknown')
            print(f"✗ Message rejected: {reason}")
    
    def heartbeat_monitor(self):
        """Send periodic heartbeats"""
        while self.running:
            time.sleep(1)
            
            if not self.logged_on:
                continue
            
            current_time = time.time()
            time_since_sent = current_time - self.last_sent_time
            
            if time_since_sent >= self.heartbeat_interval:
                self.send_heartbeat()


def demo():
    """Run a demo session"""
    client = SimpleFIXClient()
    
    try:
        # Connect
        client.connect()
        
        # Start heartbeat monitor
        hb_thread = threading.Thread(target=client.heartbeat_monitor)
        hb_thread.daemon = True
        hb_thread.start()
        
        # Send logon
        print("\n=== Sending Logon ===")
        client.send_logon()
        time.sleep(2)
        
        if client.logged_on:
            # Send some test messages
            print("\n=== Sending Test Request ===")
            client.send_test_request()
            time.sleep(2)
            
            print("\n=== Sending New Order (Buy BTC) ===")
            client.send_new_order(symbol='BTC/USD', side='1', qty='0.5', price='50000')
            time.sleep(2)
            
            print("\n=== Sending New Order (Sell ETH) ===")
            client.send_new_order(symbol='ETH/USD', side='2', qty='10', price='3000')
            time.sleep(2)
            
            # Wait a bit to receive heartbeats
            print("\n=== Waiting for heartbeats (10 seconds) ===")
            time.sleep(10)
        
        # Disconnect
        print("\n=== Sending Logout ===")
        client.disconnect()
        
        print("\n✓ Demo completed successfully!")
    
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        client.running = False


def interactive():
    """Interactive mode"""
    client = SimpleFIXClient()
    
    try:
        client.connect()
        
        # Start heartbeat monitor
        hb_thread = threading.Thread(target=client.heartbeat_monitor)
        hb_thread.daemon = True
        hb_thread.start()
        
        # Send logon
        print("\nSending Logon...")
        client.send_logon()
        time.sleep(2)
        
        if not client.logged_on:
            print("Logon failed!")
            return
        
        print("\n" + "="*60)
        print("Interactive FIX Client")
        print("="*60)
        print("Commands:")
        print("  h - Send heartbeat")
        print("  t - Send test request")
        print("  o - Send new order")
        print("  l - Logout and disconnect")
        print("  q - Quit")
        print("="*60 + "\n")
        
        while client.running:
            try:
                cmd = input(">>> ").strip().lower()
                
                if cmd == 'h':
                    client.send_heartbeat()
                elif cmd == 't':
                    client.send_test_request()
                elif cmd == 'o':
                    symbol = input("Symbol (BTC/USD): ") or "BTC/USD"
                    side = input("Side (1=Buy, 2=Sell) [1]: ") or "1"
                    qty = input("Quantity [1.0]: ") or "1.0"
                    price = input("Price [50000]: ") or "50000"
                    client.send_new_order(symbol, side, qty, price)
                elif cmd == 'l':
                    client.disconnect()
                    break
                elif cmd == 'q':
                    break
                else:
                    print("Unknown command")
            
            except KeyboardInterrupt:
                print("\nExiting...")
                break
            except Exception as e:
                print(f"Error: {e}")
    
    finally:
        client.running = False
        if client.socket:
            client.socket.close()


if __name__ == '__main__':
    import sys
    
    print("""
╔═══════════════════════════════════════════════════════════╗
║              FIX Client Test Tool                         ║
╚═══════════════════════════════════════════════════════════╝
    """)
    
    if len(sys.argv) > 1 and sys.argv[1] == 'interactive':
        interactive()
    else:
        demo()
