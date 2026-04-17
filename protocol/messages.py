"""
Message definitions and serialization for the distributed system.
"""

import json
import struct
from enum import Enum
from datetime import datetime
from typing import Dict, Any, Optional
import uuid


class MessageType(Enum):
    """Message types for inter-node communication."""
    REQUEST = 0x01      # Client → Q1
    PROCESS = 0x02      # Queue → Processor
    FORWARD = 0x03      # P1x → D, D → Q2x
    RESULT = 0x04       # P2x → Client
    ACK = 0x05          # Acknowledge receipt
    HEARTBEAT = 0x06    # Node health check
    METRICS = 0x07      # Performance statistics
    SCALE_EVENT = 0x08  # Dynamic scaling notification
    HELLO = 0x09        # Connection initialization
    GOODBYE = 0x0A      # Graceful shutdown
    ERROR = 0x0B        # Error notification


class Priority(Enum):
    """Request priority levels."""
    Z1 = 1
    Z2 = 2
    Z3 = 3
    
    def __lt__(self, other):
        return self.value < other.value
    
    def __le__(self, other):
        return self.value <= other.value
    
    def __gt__(self, other):
        return self.value > other.value
    
    def __ge__(self, other):
        return self.value >= other.value


class Message:
    """Base message class for all inter-node communication."""
    
    def __init__(self, msg_type: MessageType, payload: Dict[str, Any]):
        self.msg_type = msg_type
        self.payload = payload
        self.timestamp = datetime.utcnow().isoformat()
    
    def serialize(self) -> bytes:
        """
        Serialize message to bytes for network transmission.
        
        Frame structure:
        +----------------+------------------+------------------+
        | Message Length | Message Type     | JSON Payload     |
        | (4 bytes)      | (1 byte)         | (variable)       |
        +----------------+------------------+------------------+
        """
        # Serialize payload to JSON
        json_payload = json.dumps(self.payload)
        payload_bytes = json_payload.encode('utf-8')
        
        # Calculate total length (type byte + payload)
        total_length = 1 + len(payload_bytes)
        
        # Pack: length (4 bytes, big-endian) + type (1 byte) + payload
        frame = struct.pack('!I', total_length)  # ! = network byte order (big-endian)
        frame += struct.pack('B', self.msg_type.value)
        frame += payload_bytes
        
        return frame
    
    @staticmethod
    def deserialize(data: bytes) -> 'Message':
        """
        Deserialize bytes to Message object.
        
        Args:
            data: Complete frame with length header
            
        Returns:
            Message object
        """
        # Unpack length (4 bytes)
        length = struct.unpack('!I', data[:4])[0]
        
        # Unpack message type (1 byte)
        msg_type_value = struct.unpack('B', data[4:5])[0]
        msg_type = MessageType(msg_type_value)
        
        # Unpack JSON payload
        payload_bytes = data[5:4+length]
        payload = json.loads(payload_bytes.decode('utf-8'))
        
        return Message(msg_type, payload)


class Request:
    """Request object that flows through the system."""
    
    def __init__(self, client_id: str, tag: str, payload: Optional[Dict] = None):
        self.request_id = str(uuid.uuid4())
        self.client_id = client_id
        self.tag = tag
        self.priority = Priority[tag]
        self.payload = payload or {}
        self.hop_timestamps = {
            'created': datetime.utcnow().isoformat()
        }
        self.current_stage = 'created'
    
    def mark_stage(self, stage: str):
        """Mark entry into a processing stage."""
        self.hop_timestamps[stage] = datetime.utcnow().isoformat()
        self.current_stage = stage
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert request to dictionary for serialization."""
        return {
            'request_id': self.request_id,
            'client_id': self.client_id,
            'tag': self.tag,
            'priority': self.priority.value,
            'payload': self.payload,
            'hop_timestamps': self.hop_timestamps,
            'current_stage': self.current_stage
        }
    
    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'Request':
        """Create Request from dictionary."""
        req = Request.__new__(Request)
        req.request_id = data['request_id']
        req.client_id = data['client_id']
        req.tag = data['tag']
        req.priority = Priority[data['tag']]
        req.payload = data.get('payload', {})
        req.hop_timestamps = data['hop_timestamps']
        req.current_stage = data['current_stage']
        return req
    
    def get_waiting_time(self, from_stage: str, to_stage: str) -> float:
        """
        Calculate waiting time between two stages.
        
        Returns:
            Time in seconds, or None if stages not recorded
        """
        if from_stage not in self.hop_timestamps or to_stage not in self.hop_timestamps:
            return None
        
        from_time = datetime.fromisoformat(self.hop_timestamps[from_stage])
        to_time = datetime.fromisoformat(self.hop_timestamps[to_stage])
        return (to_time - from_time).total_seconds()
    
    def get_total_time(self) -> float:
        """Get total time from creation to current stage."""
        created = datetime.fromisoformat(self.hop_timestamps['created'])
        now = datetime.utcnow()
        return (now - created).total_seconds()
    
    def __lt__(self, other):
        """Compare requests for priority queue (higher priority = processed first)."""
        if self.priority != other.priority:
            return self.priority > other.priority  # Higher priority first
        # Same priority: FIFO (earlier timestamp first)
        return self.hop_timestamps['created'] < other.hop_timestamps['created']
    
    def __repr__(self):
        return f"Request({self.request_id[:8]}..., {self.tag}, {self.current_stage})"


def create_request_message(request: Request) -> Message:
    """Create a REQUEST message from a Request object."""
    return Message(MessageType.REQUEST, request.to_dict())


def create_process_message(request: Request) -> Message:
    """Create a PROCESS message for processor."""
    return Message(MessageType.PROCESS, request.to_dict())


def create_forward_message(request: Request) -> Message:
    """Create a FORWARD message for distributor routing."""
    return Message(MessageType.FORWARD, request.to_dict())


def create_result_message(request: Request) -> Message:
    """Create a RESULT message to return to client."""
    return Message(MessageType.RESULT, request.to_dict())


def create_ack_message(request_id: str) -> Message:
    """Create an ACK message."""
    return Message(MessageType.ACK, {'request_id': request_id})


def create_heartbeat_message(node_id: str, status: str = 'alive') -> Message:
    """Create a HEARTBEAT message."""
    return Message(MessageType.HEARTBEAT, {
        'node_id': node_id,
        'status': status,
        'timestamp': datetime.utcnow().isoformat()
    })


def create_metrics_message(node_id: str, metrics: Dict[str, Any]) -> Message:
    """Create a METRICS message."""
    return Message(MessageType.METRICS, {
        'node_id': node_id,
        'metrics': metrics,
        'timestamp': datetime.utcnow().isoformat()
    })


def create_scale_event_message(event_type: str, details: Dict[str, Any]) -> Message:
    """Create a SCALE_EVENT message."""
    return Message(MessageType.SCALE_EVENT, {
        'event_type': event_type,
        'details': details,
        'timestamp': datetime.utcnow().isoformat()
    })


def create_hello_message(node_id: str, node_type: str) -> Message:
    """Create a HELLO message for connection initialization."""
    return Message(MessageType.HELLO, {
        'node_id': node_id,
        'node_type': node_type,
        'timestamp': datetime.utcnow().isoformat()
    })


def create_goodbye_message(node_id: str) -> Message:
    """Create a GOODBYE message for graceful shutdown."""
    return Message(MessageType.GOODBYE, {
        'node_id': node_id,
        'timestamp': datetime.utcnow().isoformat()
    })


def create_error_message(error_type: str, error_msg: str, details: Optional[Dict] = None) -> Message:
    """Create an ERROR message."""
    return Message(MessageType.ERROR, {
        'error_type': error_type,
        'error_message': error_msg,
        'details': details or {},
        'timestamp': datetime.utcnow().isoformat()
    })
