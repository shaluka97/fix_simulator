#!/usr/bin/env python3
"""
FIX Gateway Simulator - FIXT 1.1 + FIX 5.0 SP2
A mock FIX gateway for testing FIX client implementations
"""

import socket
import threading
import time
from datetime import datetime
from typing import Dict, Optional, Tuple
import logging
from collections import OrderedDict

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('fix_gateway.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class FIXMessage:
    """FIX Message parser and builder"""
    
    SOH = '\x01'  # Start of Header delimiter
    
    # FIX message types
    MSG_TYPES = {
        '0': 'Heartbeat',
        '1': 'TestRequest',
        '2': 'ResendRequest',
        '3': 'Reject',
        '4': 'SequenceReset',
        '5': 'Logout',
        'A': 'Logon',
        'D': 'NewOrderSingle',
        'F': 'OrderCancelRequest',
        'G': 'OrderCancelReplaceRequest',
        '8': 'ExecutionReport',
        '9': 'OrderCancelReject',
    }
    
    def __init__(self, msg_string: Optional[str] = None):
        self.fields: OrderedDict = OrderedDict()
        self.raw_message = msg_string
        
        if msg_string:
            self.parse(msg_string)
    
    def parse(self, msg_string: str) -> None:
        """Parse a FIX message string"""
        # Replace visual SOH with actual SOH character
        msg_string = msg_string.replace('|', self.SOH)
        
        # Split by SOH and parse fields
        parts = msg_string.split(self.SOH)
        for part in parts:
            if '=' in part:
                tag, value = part.split('=', 1)
                self.fields[int(tag)] = value
    
    def get(self, tag: int, default=None) -> Optional[str]:
        """Get field value by tag"""
        return self.fields.get(tag, default)
    
    def set(self, tag: int, value: str) -> None:
        """Set field value"""
        self.fields[tag] = str(value)
    
    def get_msg_type(self) -> str:
        """Get message type"""
        return self.get(35, '')
    
    def get_msg_type_name(self) -> str:
        """Get human-readable message type name"""
        msg_type = self.get_msg_type()
        return self.MSG_TYPES.get(msg_type, f'Unknown({msg_type})')
    
    def build(self) -> str:
        """Build FIX message string with proper header and trailer"""
        # Build body first (everything except BeginString, BodyLength, and CheckSum)
        body_fields = OrderedDict()
        
        for tag, value in self.fields.items():
            if tag not in [8, 9, 10]:  # Exclude BeginString, BodyLength, CheckSum
                body_fields[tag] = value
        
        # Build body string
        body = ''.join([f"{tag}={value}{self.SOH}" for tag, value in body_fields.items()])
        
        # Calculate body length
        body_length = len(body)
        
        # Get BeginString (default to FIXT.1.1)
        begin_string = self.get(8, 'FIXT.1.1')
        
        # Build message without checksum
        msg_without_checksum = f"8={begin_string}{self.SOH}9={body_length}{self.SOH}{body}"
        
        # Calculate checksum
        checksum = sum(ord(c) for c in msg_without_checksum) % 256
        checksum_str = f"{checksum:03d}"
        
        # Build complete message
        complete_msg = f"{msg_without_checksum}10={checksum_str}{self.SOH}"
        
        return complete_msg
    
    def validate(self) -> Tuple[bool, str]:
        """Validate FIX message structure"""
        # Check required header fields
        if not self.get(8):
            return False, "Missing BeginString (tag 8)"
        
        if not self.get(9):
            return False, "Missing BodyLength (tag 9)"
        
        if not self.get(35):
            return False, "Missing MsgType (tag 35)"
        
        if not self.get(49):
            return False, "Missing SenderCompID (tag 49)"
        
        if not self.get(56):
            return False, "Missing TargetCompID (tag 56)"
        
        if not self.get(34):
            return False, "Missing MsgSeqNum (tag 34)"
        
        if not self.get(52):
            return False, "Missing SendingTime (tag 52)"
        
        # Validate checksum if present
        if self.raw_message and self.get(10):
            # Calculate checksum of message up to checksum field
            msg_without_checksum = self.raw_message.split(f'10=')[0]
            calculated = sum(ord(c) for c in msg_without_checksum) % 256
            received = int(self.get(10))
            
            if calculated != received:
                return False, f"Invalid checksum: expected {calculated:03d}, got {received:03d}"
        
        return True, "Valid"
    
    def to_dict(self) -> Dict:
        """Convert message to dictionary for logging"""
        result = {}
        for tag, value in self.fields.items():
            result[f"Tag_{tag}"] = value
        result['MsgType'] = self.get_msg_type_name()
        return result
    
    def __str__(self) -> str:
        """String representation with readable format"""
        parts = []
        for tag, value in self.fields.items():
            parts.append(f"{tag}={value}")
        return ' | '.join(parts)


class FIXSession:
    """Manages a FIX session with a client"""
    
    def __init__(self, connection: socket.socket, address: Tuple[str, int], 
                 config: Dict):
        self.connection = connection
        self.address = address
        self.config = config
        
        self.sender_comp_id = config['sender_comp_id']
        self.target_comp_id = None  # Will be set from logon
        
        self.incoming_seq_num = 1
        self.outgoing_seq_num = 1
        
        self.logged_on = False
        self.running = True
        
        self.heartbeat_interval = 30  # Default, will be set from logon
        self.last_received_time = time.time()
        self.last_sent_time = time.time()
        
        self.buffer = ""
        
        logger.info(f"New session created for {address}")
    
    def handle_session(self):
        """Main session handler"""
        try:
            # Start heartbeat thread
            heartbeat_thread = threading.Thread(target=self.heartbeat_monitor)
            heartbeat_thread.daemon = True
            heartbeat_thread.start()
            
            # Main message processing loop
            while self.running:
                data = self.connection.recv(4096)
                if not data:
                    logger.info(f"Connection closed by {self.address}")
                    break
                
                self.buffer += data.decode('utf-8', errors='ignore')
                
                # Process complete messages from buffer
                while True:
                    # Find complete message (ends with checksum field)
                    if '10=' not in self.buffer:
                        break
                    
                    # Extract message up to and including checksum
                    checksum_pos = self.buffer.find('10=')
                    next_soh = self.buffer.find(FIXMessage.SOH, checksum_pos)
                    
                    if next_soh == -1:
                        break
                    
                    msg_str = self.buffer[:next_soh + 1]
                    self.buffer = self.buffer[next_soh + 1:]
                    
                    # Process the message
                    self.process_message(msg_str)
                    self.last_received_time = time.time()
        
        except Exception as e:
            logger.error(f"Error in session {self.address}: {e}", exc_info=True)
        
        finally:
            self.cleanup()
    
    def process_message(self, msg_str: str):
        """Process a received FIX message"""
        try:
            msg = FIXMessage(msg_str)
            
            logger.info(f"\n{'='*80}")
            logger.info(f"RECEIVED from {self.address}")
            logger.info(f"Message Type: {msg.get_msg_type_name()}")
            logger.info(f"Raw: {msg}")
            logger.info(f"Details: {msg.to_dict()}")
            
            # Validate message
            is_valid, validation_msg = msg.validate()
            if not is_valid:
                logger.warning(f"Validation failed: {validation_msg}")
                self.send_reject(msg, validation_msg)
                return
            
            logger.info(f"Validation: {validation_msg}")
            
            # Check sequence number
            expected_seq = self.incoming_seq_num
            received_seq = int(msg.get(34, 0))
            
            if received_seq != expected_seq:
                logger.warning(f"Sequence number gap: expected {expected_seq}, got {received_seq}")
            
            self.incoming_seq_num = received_seq + 1
            
            # Route message based on type
            msg_type = msg.get_msg_type()
            
            if msg_type == 'A':  # Logon
                self.handle_logon(msg)
            elif msg_type == '0':  # Heartbeat
                self.handle_heartbeat(msg)
            elif msg_type == '1':  # TestRequest
                self.handle_test_request(msg)
            elif msg_type == '5':  # Logout
                self.handle_logout(msg)
            elif msg_type == 'D':  # New Order Single
                self.handle_new_order(msg)
            else:
                logger.info(f"Received {msg.get_msg_type_name()} - acknowledged")
            
            logger.info(f"{'='*80}\n")
        
        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
    
    def handle_logon(self, msg: FIXMessage):
        """Handle logon message"""
        self.target_comp_id = msg.get(49)  # Client's SenderCompID becomes our TargetCompID
        self.heartbeat_interval = int(msg.get(108, 30))
        
        logger.info(f"Logon request from {self.target_comp_id}, HeartBtInt={self.heartbeat_interval}")
        
        # Send logon response
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')  # BeginString
        response.set(35, 'A')  # MsgType = Logon
        response.set(49, self.sender_comp_id)  # SenderCompID
        response.set(56, self.target_comp_id)  # TargetCompID
        response.set(34, self.outgoing_seq_num)  # MsgSeqNum
        response.set(52, self.get_timestamp())  # SendingTime
        response.set(98, '0')  # EncryptMethod = None
        response.set(108, self.heartbeat_interval)  # HeartBtInt
        response.set(1137, '9')  # DefaultApplVerID = FIX50SP2
        
        self.send_message(response)
        self.logged_on = True
        logger.info("Logon successful - session established")
    
    def handle_heartbeat(self, msg: FIXMessage):
        """Handle heartbeat message"""
        test_req_id = msg.get(112)
        if test_req_id:
            logger.info(f"Heartbeat response to TestRequest: {test_req_id}")
        else:
            logger.info("Heartbeat received")
    
    def handle_test_request(self, msg: FIXMessage):
        """Handle test request - must respond with heartbeat"""
        test_req_id = msg.get(112)
        logger.info(f"TestRequest received: {test_req_id}")
        
        # Send heartbeat response
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '0')  # MsgType = Heartbeat
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(112, test_req_id)  # Echo TestReqID
        
        self.send_message(response)
    
    def handle_logout(self, msg: FIXMessage):
        """Handle logout message"""
        text = msg.get(58, 'No reason given')
        logger.info(f"Logout request: {text}")
        
        # Send logout response
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '5')  # MsgType = Logout
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(58, 'Logout acknowledged')
        
        self.send_message(response)
        self.running = False
    
    def handle_new_order(self, msg: FIXMessage):
        """Handle new order single message"""
        cl_ord_id = msg.get(11, 'UNKNOWN')
        symbol = msg.get(55, 'UNKNOWN')
        side = msg.get(54, '')
        order_qty = msg.get(38, '')
        
        side_str = '1=Buy' if side == '1' else '2=Sell' if side == '2' else side
        
        logger.info(f"New Order: ClOrdID={cl_ord_id}, Symbol={symbol}, Side={side_str}, Qty={order_qty}")
        logger.info("Order received and logged (no execution in simulator mode)")
    
    def send_reject(self, original_msg: FIXMessage, reason: str):
        """Send session reject message"""
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '3')  # MsgType = Reject
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id or 'UNKNOWN')
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(45, original_msg.get(34, '0'))  # RefSeqNum
        response.set(58, reason)  # Text
        
        self.send_message(response)
    
    def send_heartbeat(self):
        """Send heartbeat message"""
        if not self.logged_on or not self.target_comp_id:
            return
        
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '0')  # MsgType = Heartbeat
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        
        self.send_message(response)
        logger.info("Sent heartbeat")
    
    def heartbeat_monitor(self):
        """Monitor heartbeat interval and send heartbeats"""
        while self.running:
            time.sleep(1)
            
            if not self.logged_on:
                continue
            
            current_time = time.time()
            
            # Check if we need to send a heartbeat
            time_since_sent = current_time - self.last_sent_time
            if time_since_sent >= self.heartbeat_interval:
                self.send_heartbeat()
            
            # Check if client is still alive
            time_since_received = current_time - self.last_received_time
            if time_since_received > (self.heartbeat_interval * 2.5):
                logger.warning(f"No message received for {time_since_received:.1f}s - connection may be dead")
    
    def send_message(self, msg: FIXMessage):
        """Send a FIX message"""
        msg_str = msg.build()
        
        logger.info(f"\n{'='*80}")
        logger.info(f"SENDING to {self.address}")
        logger.info(f"Message Type: {msg.get_msg_type_name()}")
        logger.info(f"Raw: {msg}")
        logger.info(f"{'='*80}\n")
        
        self.connection.sendall(msg_str.encode('utf-8'))
        self.outgoing_seq_num += 1
        self.last_sent_time = time.time()
    
    @staticmethod
    def get_timestamp() -> str:
        """Get FIX timestamp in UTC"""
        return datetime.utcnow().strftime('%Y%m%d-%H:%M:%S.%f')[:-3]
    
    def cleanup(self):
        """Clean up session resources"""
        logger.info(f"Closing session with {self.address}")
        self.running = False
        try:
            self.connection.close()
        except:
            pass


class FIXGatewaySimulator:
    """FIX Gateway Simulator Server"""
    
    def __init__(self, host: str = '0.0.0.0', port: int = 9878, 
                 sender_comp_id: str = 'FIX_GATEWAY_SIM'):
        self.host = host
        self.port = port
        self.config = {
            'sender_comp_id': sender_comp_id
        }
        
        self.server_socket = None
        self.running = False
        self.sessions = []
    
    def start(self):
        """Start the FIX gateway simulator"""
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True
            
            logger.info(f"FIX Gateway Simulator started on {self.host}:{self.port}")
            logger.info(f"SenderCompID: {self.config['sender_comp_id']}")
            logger.info(f"Supported: FIXT 1.1 + FIX 5.0 SP2")
            logger.info(f"Waiting for connections...")
            logger.info(f"Logs are being written to: fix_gateway.log")
            
            while self.running:
                try:
                    connection, address = self.server_socket.accept()
                    logger.info(f"New connection from {address}")
                    
                    # Create session
                    session = FIXSession(connection, address, self.config)
                    self.sessions.append(session)
                    
                    # Start session handler in separate thread
                    session_thread = threading.Thread(target=session.handle_session)
                    session_thread.daemon = True
                    session_thread.start()
                
                except KeyboardInterrupt:
                    logger.info("Shutting down...")
                    break
                except Exception as e:
                    if self.running:
                        logger.error(f"Error accepting connection: {e}")
        
        finally:
            self.stop()
    
    def stop(self):
        """Stop the server"""
        self.running = False
        
        # Close all sessions
        for session in self.sessions:
            session.cleanup()
        
        # Close server socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        logger.info("FIX Gateway Simulator stopped")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='FIX Gateway Simulator - FIXT 1.1 + FIX 5.0 SP2'
    )
    parser.add_argument('--host', default='0.0.0.0', 
                       help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=9878, 
                       help='Port to listen on (default: 9878)')
    parser.add_argument('--sender-comp-id', default='FIX_GATEWAY_SIM',
                       help='SenderCompID for this gateway (default: FIX_GATEWAY_SIM)')
    
    args = parser.parse_args()
    
    print("""
╔═══════════════════════════════════════════════════════════╗
║        FIX Gateway Simulator - FIXT 1.1 + FIX50SP2       ║
╚═══════════════════════════════════════════════════════════╝
    """)
    
    simulator = FIXGatewaySimulator(
        host=args.host,
        port=args.port,
        sender_comp_id=args.sender_comp_id
    )
    
    try:
        simulator.start()
    except KeyboardInterrupt:
        print("\nShutting down gracefully...")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)


if __name__ == '__main__':
    main()
