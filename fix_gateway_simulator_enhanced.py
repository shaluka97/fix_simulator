#!/usr/bin/env python3
"""
Enhanced FIX Gateway Simulator with Custom Field Support
Supports FIXT 1.1 + FIX 5.0 SP2 + Custom Fields
"""

import socket
import threading
import time
from datetime import datetime
from typing import Dict, Optional, Tuple
import logging
from collections import OrderedDict

# Import custom fields configuration
try:
    from custom_fields import (
        get_custom_field, 
        get_required_custom_fields,
        get_optional_custom_fields,
        validate_custom_fields,
        get_custom_field_description,
        CUSTOM_FIELDS
    )
    CUSTOM_FIELDS_ENABLED = True
except ImportError:
    CUSTOM_FIELDS_ENABLED = False
    print("Warning: custom_fields.py not found. Custom fields disabled.")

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
    """FIX Message parser and builder with custom field support"""
    
    SOH = '\x01'
    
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
    
    # Standard FIX field names
    STANDARD_FIELDS = {
        8: 'BeginString', 9: 'BodyLength', 10: 'CheckSum',
        11: 'ClOrdID', 34: 'MsgSeqNum', 35: 'MsgType',
        38: 'OrderQty', 40: 'OrdType', 44: 'Price',
        49: 'SenderCompID', 52: 'SendingTime', 54: 'Side',
        55: 'Symbol', 56: 'TargetCompID', 58: 'Text',
        59: 'TimeInForce', 60: 'TransactTime',
        98: 'EncryptMethod', 108: 'HeartBtInt', 112: 'TestReqID',
        1137: 'DefaultApplVerID',
    }
    
    def __init__(self, msg_string: Optional[str] = None):
        self.fields: OrderedDict = OrderedDict()
        self.raw_message = msg_string
        
        if msg_string:
            self.parse(msg_string)
    
    def parse(self, msg_string: str) -> None:
        """Parse a FIX message string"""
        msg_string = msg_string.replace('|', self.SOH)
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
    
    def get_field_name(self, tag: int) -> str:
        """Get field name (standard or custom)"""
        # Check standard fields first
        if tag in self.STANDARD_FIELDS:
            return self.STANDARD_FIELDS[tag]
        
        # Check custom fields
        if CUSTOM_FIELDS_ENABLED:
            field = get_custom_field(tag)
            if field:
                return field.name
        
        return f"Tag_{tag}"
    
    def build(self) -> str:
        """Build FIX message string"""
        body_fields = OrderedDict()
        
        for tag, value in self.fields.items():
            if tag not in [8, 9, 10]:
                body_fields[tag] = value
        
        body = ''.join([f"{tag}={value}{self.SOH}" for tag, value in body_fields.items()])
        body_length = len(body)
        begin_string = self.get(8, 'FIXT.1.1')
        
        msg_without_checksum = f"8={begin_string}{self.SOH}9={body_length}{self.SOH}{body}"
        checksum = sum(ord(c) for c in msg_without_checksum) % 256
        checksum_str = f"{checksum:03d}"
        
        complete_msg = f"{msg_without_checksum}10={checksum_str}{self.SOH}"
        return complete_msg
    
    def validate(self) -> Tuple[bool, str]:
        """Validate FIX message structure"""
        # Check required header fields
        required_fields = {
            8: 'BeginString',
            9: 'BodyLength',
            35: 'MsgType',
            49: 'SenderCompID',
            56: 'TargetCompID',
            34: 'MsgSeqNum',
            52: 'SendingTime',
        }
        
        for tag, name in required_fields.items():
            if not self.get(tag):
                return False, f"Missing {name} (tag {tag})"
        
        # Validate checksum
        if self.raw_message and self.get(10):
            msg_without_checksum = self.raw_message.split(f'10=')[0]
            calculated = sum(ord(c) for c in msg_without_checksum) % 256
            received = int(self.get(10))
            
            if calculated != received:
                return False, f"Invalid checksum: expected {calculated:03d}, got {received:03d}"
        
        # Validate custom fields if enabled
        if CUSTOM_FIELDS_ENABLED:
            msg_type = self.get_msg_type()
            custom_field_values = {
                tag: value for tag, value in self.fields.items() 
                if get_custom_field(tag) is not None
            }
            
            if custom_field_values:
                is_valid, errors = validate_custom_fields(msg_type, custom_field_values)
                if not is_valid:
                    return False, "; ".join(errors)
        
        return True, "Valid"
    
    def to_dict(self) -> Dict:
        """Convert message to dictionary for logging"""
        result = {}
        result['MsgType'] = self.get_msg_type_name()
        
        for tag, value in self.fields.items():
            field_name = self.get_field_name(tag)
            result[field_name] = value
            
            # Add custom field indicator
            if CUSTOM_FIELDS_ENABLED and get_custom_field(tag):
                result[field_name] += " [CUSTOM]"
        
        return result
    
    def get_custom_fields(self) -> Dict[int, str]:
        """Extract custom fields from message"""
        if not CUSTOM_FIELDS_ENABLED:
            return {}
        
        return {
            tag: value for tag, value in self.fields.items()
            if get_custom_field(tag) is not None
        }
    
    def __str__(self) -> str:
        """String representation with readable format"""
        parts = []
        for tag, value in self.fields.items():
            field_name = self.get_field_name(tag)
            parts.append(f"{tag}={value}")
        return ' | '.join(parts)


class FIXSession:
    """Manages a FIX session with custom field support"""
    
    def __init__(self, connection: socket.socket, address: Tuple[str, int], 
                 config: Dict):
        self.connection = connection
        self.address = address
        self.config = config
        
        self.sender_comp_id = config['sender_comp_id']
        self.target_comp_id = None
        
        self.incoming_seq_num = 1
        self.outgoing_seq_num = 1
        
        self.logged_on = False
        self.running = True
        
        self.heartbeat_interval = 30
        self.last_received_time = time.time()
        self.last_sent_time = time.time()
        
        self.buffer = ""
        
        # Store session custom data
        self.session_data = {}
        
        logger.info(f"New session created for {address}")
        if CUSTOM_FIELDS_ENABLED:
            logger.info(f"Custom fields enabled: {len(CUSTOM_FIELDS)} fields available")
    
    def handle_session(self):
        """Main session handler"""
        try:
            heartbeat_thread = threading.Thread(target=self.heartbeat_monitor)
            heartbeat_thread.daemon = True
            heartbeat_thread.start()
            
            while self.running:
                data = self.connection.recv(4096)
                if not data:
                    logger.info(f"Connection closed by {self.address}")
                    break
                
                self.buffer += data.decode('utf-8', errors='ignore')
                
                while True:
                    if '10=' not in self.buffer:
                        break
                    
                    checksum_pos = self.buffer.find('10=')
                    next_soh = self.buffer.find(FIXMessage.SOH, checksum_pos)
                    
                    if next_soh == -1:
                        break
                    
                    msg_str = self.buffer[:next_soh + 1]
                    self.buffer = self.buffer[next_soh + 1:]
                    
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
            
            # Show custom fields if present
            custom_fields = msg.get_custom_fields()
            if custom_fields:
                logger.info("Custom Fields:")
                for tag, value in custom_fields.items():
                    desc = get_custom_field_description(tag)
                    logger.info(f"  {desc} = {value}")
            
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
            
            # Route message
            msg_type = msg.get_msg_type()
            
            if msg_type == 'A':
                self.handle_logon(msg)
            elif msg_type == '0':
                self.handle_heartbeat(msg)
            elif msg_type == '1':
                self.handle_test_request(msg)
            elif msg_type == '5':
                self.handle_logout(msg)
            elif msg_type == 'D':
                self.handle_new_order(msg)
            elif msg_type == 'F':
                self.handle_order_cancel(msg)
            elif msg_type == 'G':
                self.handle_order_cancel_replace(msg)
            else:
                logger.info(f"Received {msg.get_msg_type_name()} - acknowledged")
            
            logger.info(f"{'='*80}\n")
        
        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
    
    def handle_logon(self, msg: FIXMessage):
        """Handle logon with custom fields"""
        self.target_comp_id = msg.get(49)
        self.heartbeat_interval = int(msg.get(108, 30))
        
        # Store custom session data
        custom_fields = msg.get_custom_fields()
        if custom_fields:
            self.session_data.update(custom_fields)
            logger.info(f"Stored custom session data: {list(custom_fields.keys())}")
        
        logger.info(f"Logon request from {self.target_comp_id}, HeartBtInt={self.heartbeat_interval}")
        
        # Send logon response
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, 'A')
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(98, '0')
        response.set(108, self.heartbeat_interval)
        response.set(1137, '9')
        
        # Echo back certain custom fields if configured
        if self.config.get('echo_custom_fields'):
            for tag in self.config['echo_custom_fields']:
                value = msg.get(tag)
                if value:
                    response.set(tag, value)
        
        self.send_message(response)
        self.logged_on = True
        logger.info("Logon successful - session established")
    
    def handle_heartbeat(self, msg: FIXMessage):
        """Handle heartbeat"""
        test_req_id = msg.get(112)
        if test_req_id:
            logger.info(f"Heartbeat response to TestRequest: {test_req_id}")
        else:
            logger.info("Heartbeat received")
    
    def handle_test_request(self, msg: FIXMessage):
        """Handle test request"""
        test_req_id = msg.get(112)
        logger.info(f"TestRequest received: {test_req_id}")
        
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '0')
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(112, test_req_id)
        
        self.send_message(response)
    
    def handle_logout(self, msg: FIXMessage):
        """Handle logout"""
        text = msg.get(58, 'No reason given')
        logger.info(f"Logout request: {text}")
        
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '5')
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(58, 'Logout acknowledged')
        
        self.send_message(response)
        self.running = False
    
    def handle_new_order(self, msg: FIXMessage):
        """Handle new order with custom fields"""
        cl_ord_id = msg.get(11, 'UNKNOWN')
        symbol = msg.get(55, 'UNKNOWN')
        side = msg.get(54, '')
        order_qty = msg.get(38, '')
        price = msg.get(44, 'MARKET')
        
        side_str = '1=Buy' if side == '1' else '2=Sell' if side == '2' else side
        
        logger.info(f"New Order: ClOrdID={cl_ord_id}, Symbol={symbol}, Side={side_str}, Qty={order_qty}, Price={price}")
        
        # Log custom order parameters
        custom_fields = msg.get_custom_fields()
        if custom_fields:
            logger.info("Custom Order Parameters:")
            for tag, value in custom_fields.items():
                field = get_custom_field(tag)
                if field:
                    logger.info(f"  {field.name} ({tag}): {value}")
        
        logger.info("Order received and logged (no execution in simulator mode)")
        
        # You can add custom business logic here based on custom fields
        # For example, check risk limits, account type, etc.
        if CUSTOM_FIELDS_ENABLED:
            account_type = msg.get(5001)  # AccountType
            if account_type:
                logger.info(f"Account Type: {account_type}")
            
            risk_level = msg.get(5002)  # RiskLevel
            if risk_level:
                logger.info(f"Risk Level: {risk_level}")
    
    def handle_order_cancel(self, msg: FIXMessage):
        """Handle order cancel request"""
        cl_ord_id = msg.get(11, 'UNKNOWN')
        orig_cl_ord_id = msg.get(41, 'UNKNOWN')
        
        logger.info(f"Order Cancel: ClOrdID={cl_ord_id}, OrigClOrdID={orig_cl_ord_id}")
        logger.info("Cancel request logged (no execution in simulator mode)")
    
    def handle_order_cancel_replace(self, msg: FIXMessage):
        """Handle order cancel/replace request"""
        cl_ord_id = msg.get(11, 'UNKNOWN')
        orig_cl_ord_id = msg.get(41, 'UNKNOWN')
        new_qty = msg.get(38, '')
        new_price = msg.get(44, '')
        
        logger.info(f"Order Cancel/Replace: ClOrdID={cl_ord_id}, OrigClOrdID={orig_cl_ord_id}")
        if new_qty:
            logger.info(f"  New Quantity: {new_qty}")
        if new_price:
            logger.info(f"  New Price: {new_price}")
        
        logger.info("Cancel/Replace request logged (no execution in simulator mode)")
    
    def send_reject(self, original_msg: FIXMessage, reason: str):
        """Send session reject"""
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '3')
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id or 'UNKNOWN')
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        response.set(45, original_msg.get(34, '0'))
        response.set(58, reason)
        
        self.send_message(response)
    
    def send_heartbeat(self):
        """Send heartbeat"""
        if not self.logged_on or not self.target_comp_id:
            return
        
        response = FIXMessage()
        response.set(8, 'FIXT.1.1')
        response.set(35, '0')
        response.set(49, self.sender_comp_id)
        response.set(56, self.target_comp_id)
        response.set(34, self.outgoing_seq_num)
        response.set(52, self.get_timestamp())
        
        self.send_message(response)
        logger.info("Sent heartbeat")
    
    def heartbeat_monitor(self):
        """Monitor heartbeat interval"""
        while self.running:
            time.sleep(1)
            
            if not self.logged_on:
                continue
            
            current_time = time.time()
            time_since_sent = current_time - self.last_sent_time
            
            if time_since_sent >= self.heartbeat_interval:
                self.send_heartbeat()
            
            time_since_received = current_time - self.last_received_time
            if time_since_received > (self.heartbeat_interval * 2.5):
                logger.warning(f"No message received for {time_since_received:.1f}s")
    
    def send_message(self, msg: FIXMessage):
        """Send a FIX message"""
        msg_str = msg.build()
        
        logger.info(f"\n{'='*80}")
        logger.info(f"SENDING to {self.address}")
        logger.info(f"Message Type: {msg.get_msg_type_name()}")
        logger.info(f"Raw: {msg}")
        
        # Log custom fields in response
        custom_fields = msg.get_custom_fields()
        if custom_fields:
            logger.info("Custom Fields in Response:")
            for tag, value in custom_fields.items():
                desc = get_custom_field_description(tag)
                logger.info(f"  {desc} = {value}")
        
        logger.info(f"{'='*80}\n")
        
        self.connection.sendall(msg_str.encode('utf-8'))
        self.outgoing_seq_num += 1
        self.last_sent_time = time.time()
    
    @staticmethod
    def get_timestamp() -> str:
        """Get FIX timestamp"""
        return datetime.utcnow().strftime('%Y%m%d-%H:%M:%S.%f')[:-3]
    
    def cleanup(self):
        """Clean up session"""
        logger.info(f"Closing session with {self.address}")
        self.running = False
        try:
            self.connection.close()
        except:
            pass


class FIXGatewaySimulator:
    """Enhanced FIX Gateway Simulator with Custom Fields"""
    
    def __init__(self, host: str = '0.0.0.0', port: int = 9878, 
                 sender_comp_id: str = 'FIX_GATEWAY_SIM',
                 echo_custom_fields: list = None):
        self.host = host
        self.port = port
        self.config = {
            'sender_comp_id': sender_comp_id,
            'echo_custom_fields': echo_custom_fields or []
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
            
            logger.info(f"FIX Gateway Simulator (Enhanced) started on {self.host}:{self.port}")
            logger.info(f"SenderCompID: {self.config['sender_comp_id']}")
            logger.info(f"Supported: FIXT 1.1 + FIX 5.0 SP2 + Custom Fields")
            
            if CUSTOM_FIELDS_ENABLED:
                logger.info(f"Custom fields: {len(CUSTOM_FIELDS)} available")
            else:
                logger.warning("Custom fields: DISABLED (custom_fields.py not found)")
            
            logger.info(f"Waiting for connections...")
            logger.info(f"Logs: fix_gateway.log")
            
            while self.running:
                try:
                    connection, address = self.server_socket.accept()
                    logger.info(f"New connection from {address}")
                    
                    session = FIXSession(connection, address, self.config)
                    self.sessions.append(session)
                    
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
        
        for session in self.sessions:
            session.cleanup()
        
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
        description='Enhanced FIX Gateway Simulator - FIXT 1.1 + FIX 5.0 SP2 + Custom Fields'
    )
    parser.add_argument('--host', default='0.0.0.0', 
                       help='Host to bind to (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=9878, 
                       help='Port to listen on (default: 9878)')
    parser.add_argument('--sender-comp-id', default='FIX_GATEWAY_SIM',
                       help='SenderCompID (default: FIX_GATEWAY_SIM)')
    parser.add_argument('--show-custom-fields', action='store_true',
                       help='Show custom fields reference and exit')
    
    args = parser.parse_args()
    
    if args.show_custom_fields:
        if CUSTOM_FIELDS_ENABLED:
            from custom_fields import print_custom_fields_reference
            print_custom_fields_reference()
        else:
            print("Custom fields not available (custom_fields.py not found)")
        return
    
    print("""
╔═══════════════════════════════════════════════════════════╗
║     Enhanced FIX Gateway - FIXT 1.1 + FIX50SP2 + Custom  ║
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
