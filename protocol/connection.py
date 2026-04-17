"""
TCP connection handling with framing, error recovery, and timeouts.
"""

import socket
import struct
import logging
import time
from typing import Optional, Callable
from threading import Lock

from protocol.messages import Message, MessageType


class Connection:
    """Manages a single TCP connection with framing and error handling."""
    
    BUFFER_SIZE = 4096
    RECV_TIMEOUT = 30.0  # seconds
    
    def __init__(self, sock: socket.socket, address: tuple, node_id: str = None):
        self.socket = sock
        self.address = address
        self.node_id = node_id  # Remote node ID (set after HELLO)
        self.logger = logging.getLogger(f"Connection[{address[0]}:{address[1]}]")
        self.send_lock = Lock()
        self.recv_buffer = b''
        self.closed = False
        
        # Configure socket
        self.socket.settimeout(self.RECV_TIMEOUT)
    
    def send_message(self, message: Message) -> bool:
        """
        Send a message over the connection.
        
        Args:
            message: Message to send
            
        Returns:
            True if successful, False otherwise
        """
        if self.closed:
            self.logger.warning("Attempted to send on closed connection")
            return False
        
        try:
            data = message.serialize()
            with self.send_lock:
                self.socket.sendall(data)
            return True
        except Exception as e:
            self.logger.error(f"Failed to send message: {e}")
            self.close()
            return False
    
    def receive_message(self) -> Optional[Message]:
        """
        Receive a message from the connection.
        
        Returns:
            Message object or None if connection closed/error
        """
        if self.closed:
            return None
        
        try:
            # Read message length (4 bytes)
            while len(self.recv_buffer) < 4:
                chunk = self.socket.recv(self.BUFFER_SIZE)
                if not chunk:
                    self.logger.info("Connection closed by peer")
                    self.close()
                    return None
                self.recv_buffer += chunk
            
            # Parse length
            msg_length = struct.unpack('!I', self.recv_buffer[:4])[0]
            total_length = 4 + msg_length
            
            # Read remaining message
            while len(self.recv_buffer) < total_length:
                chunk = self.socket.recv(self.BUFFER_SIZE)
                if not chunk:
                    self.logger.info("Connection closed by peer")
                    self.close()
                    return None
                self.recv_buffer += chunk
            
            # Extract complete message
            frame = self.recv_buffer[:total_length]
            self.recv_buffer = self.recv_buffer[total_length:]
            
            # Deserialize
            message = Message.deserialize(frame)
            return message
            
        except socket.timeout:
            self.logger.warning("Socket timeout on receive")
            return None
        except Exception as e:
            self.logger.error(f"Failed to receive message: {e}")
            self.close()
            return None
    
    def close(self):
        """Close the connection."""
        if not self.closed:
            self.closed = True
            try:
                self.socket.close()
            except:
                pass
            self.logger.info("Connection closed")
    
    def __repr__(self):
        node_info = f", node={self.node_id}" if self.node_id else ""
        return f"Connection({self.address}{node_info})"


class ConnectionManager:
    """Manages multiple connections with automatic reconnection."""
    
    def __init__(self, node_id: str, retry_delay: float = 1.0, max_retries: int = 5):
        self.node_id = node_id
        self.retry_delay = retry_delay
        self.max_retries = max_retries
        self.logger = logging.getLogger(f"ConnectionManager[{node_id}]")
        self.connections = {}  # address -> Connection
        self.lock = Lock()
    
    def connect(self, host: str, port: int, node_type: str = None) -> Optional[Connection]:
        """
        Establish a connection to a remote node.
        
        Args:
            host: Target hostname/IP
            port: Target port
            node_type: Type of node connecting to (for logging)
            
        Returns:
            Connection object or None if failed
        """
        address = (host, port)
        
        # Check if already connected
        with self.lock:
            if address in self.connections:
                conn = self.connections[address]
                if not conn.closed:
                    return conn
                else:
                    del self.connections[address]
        
        # Attempt connection with retries
        for attempt in range(self.max_retries):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.connect(address)
                
                conn = Connection(sock, address)
                
                # Send HELLO message
                from protocol.messages import create_hello_message
                hello_msg = create_hello_message(self.node_id, node_type or "unknown")
                if not conn.send_message(hello_msg):
                    conn.close()
                    raise Exception("Failed to send HELLO")
                
                # Wait for HELLO response
                response = conn.receive_message()
                if response and response.msg_type == MessageType.HELLO:
                    conn.node_id = response.payload.get('node_id')
                    self.logger.info(f"Connected to {conn.node_id} at {address}")
                else:
                    conn.close()
                    raise Exception("Invalid HELLO response")
                
                with self.lock:
                    self.connections[address] = conn
                
                return conn
                
            except Exception as e:
                self.logger.warning(f"Connection attempt {attempt+1}/{self.max_retries} failed: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay * (2 ** attempt))  # Exponential backoff
        
        self.logger.error(f"Failed to connect to {address} after {self.max_retries} attempts")
        return None
    
    def get_connection(self, host: str, port: int) -> Optional[Connection]:
        """Get existing connection or None."""
        address = (host, port)
        with self.lock:
            conn = self.connections.get(address)
            if conn and not conn.closed:
                return conn
        return None
    
    def close_connection(self, host: str, port: int):
        """Close a specific connection."""
        address = (host, port)
        with self.lock:
            if address in self.connections:
                self.connections[address].close()
                del self.connections[address]
    
    def close_all(self):
        """Close all connections."""
        with self.lock:
            for conn in self.connections.values():
                conn.close()
            self.connections.clear()
        self.logger.info("All connections closed")


class Server:
    """TCP server that accepts incoming connections."""
    
    def __init__(self, node_id: str, host: str, port: int, 
                 on_connection: Callable[[Connection], None]):
        self.node_id = node_id
        self.host = host
        self.port = port
        self.on_connection = on_connection
        self.logger = logging.getLogger(f"Server[{node_id}:{port}]")
        self.server_socket = None
        self.running = False
    
    def start(self):
        """Start the server."""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(10)
            self.running = True
            
            self.logger.info(f"Server listening on {self.host}:{self.port}")
            
            while self.running:
                try:
                    self.server_socket.settimeout(1.0)  # Allow periodic checks
                    client_socket, client_address = self.server_socket.accept()
                    
                    self.logger.info(f"Accepted connection from {client_address}")
                    conn = Connection(client_socket, client_address)
                    
                    # Handle HELLO message
                    hello_msg = conn.receive_message()
                    if hello_msg and hello_msg.msg_type == MessageType.HELLO:
                        conn.node_id = hello_msg.payload.get('node_id')
                        
                        # Send HELLO response
                        from protocol.messages import create_hello_message
                        response = create_hello_message(self.node_id, "server")
                        conn.send_message(response)
                        
                        # Pass to handler
                        self.on_connection(conn)
                    else:
                        self.logger.warning(f"Invalid HELLO from {client_address}")
                        conn.close()
                        
                except socket.timeout:
                    continue
                except Exception as e:
                    if self.running:
                        self.logger.error(f"Error accepting connection: {e}")
            
        except Exception as e:
            self.logger.error(f"Server error: {e}")
        finally:
            self.stop()
    
    def stop(self):
        """Stop the server."""
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        self.logger.info("Server stopped")
