"""
Base node class for all distributed system nodes.
"""

import logging
import threading
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

from protocol import Connection, ConnectionManager, Server, Message


class BaseNode(ABC):
    """Abstract base class for all node types in the system."""
    
    def __init__(self, node_id: str, host: str, port: int, config: Dict[str, Any]):
        self.node_id = node_id
        self.host = host
        self.port = port
        self.config = config
        
        # Setup logging
        self.logger = logging.getLogger(f"{self.__class__.__name__}[{node_id}]")
        
        # Connection management
        self.conn_manager = ConnectionManager(node_id)
        self.server = Server(node_id, host, port, self._handle_new_connection)
        
        # Threading
        self.running = False
        self.threads = []
        self.lock = threading.Lock()
        
        self.logger.info(f"Initialized {node_id} on {host}:{port}")
    
    def start(self):
        """Start the node."""
        self.running = True
        
        # Start server thread
        server_thread = threading.Thread(target=self.server.start, daemon=True)
        server_thread.start()
        self.threads.append(server_thread)
        
        # Start node-specific logic
        self._start()
        
        self.logger.info(f"{self.node_id} started")
    
    def stop(self):
        """Stop the node."""
        self.logger.info(f"Stopping {self.node_id}...")
        self.running = False
        
        # Stop node-specific logic
        self._stop()
        
        # Close all connections
        self.conn_manager.close_all()
        
        # Stop server
        self.server.stop()
        
        # Wait for threads
        for thread in self.threads:
            thread.join(timeout=2.0)
        
        self.logger.info(f"{self.node_id} stopped")
    
    @abstractmethod
    def _start(self):
        """Node-specific startup logic."""
        pass
    
    @abstractmethod
    def _stop(self):
        """Node-specific shutdown logic."""
        pass
    
    @abstractmethod
    def _handle_message(self, message: Message, connection: Connection):
        """
        Handle incoming message.
        
        Args:
            message: Received message
            connection: Connection it arrived on
        """
        pass
    
    def _handle_new_connection(self, connection: Connection):
        """
        Handle new incoming connection.
        
        Args:
            connection: New connection
        """
        # Start thread to handle messages on this connection
        thread = threading.Thread(
            target=self._connection_handler,
            args=(connection,),
            daemon=True
        )
        thread.start()
        self.threads.append(thread)
    
    def _connection_handler(self, connection: Connection):
        """
        Handle messages from a connection.
        
        Args:
            connection: Connection to handle
        """
        self.logger.debug(f"Handling connection from {connection.node_id}")
        
        while self.running and not connection.closed:
            message = connection.receive_message()
            if message is None:
                break
            
            try:
                self._handle_message(message, connection)
            except Exception as e:
                self.logger.error(f"Error handling message: {e}", exc_info=True)
        
        connection.close()
        self.logger.debug(f"Connection handler for {connection.node_id} terminated")
    
    def connect_to(self, target_node_id: str, host: str, port: int) -> Optional[Connection]:
        """
        Connect to another node.
        
        Args:
            target_node_id: ID of target node (for logging)
            host: Target host
            port: Target port
            
        Returns:
            Connection or None if failed
        """
        self.logger.info(f"Connecting to {target_node_id} at {host}:{port}")
        return self.conn_manager.connect(host, port, self.__class__.__name__)
    
    def send_message(self, connection: Connection, message: Message) -> bool:
        """
        Send message over connection.
        
        Args:
            connection: Connection to send on
            message: Message to send
            
        Returns:
            True if successful
        """
        return connection.send_message(message)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get node statistics.
        
        Returns:
            Dictionary of statistics
        """
        return {
            'node_id': self.node_id,
            'node_type': self.__class__.__name__,
            'running': self.running,
            'active_connections': len([c for c in self.conn_manager.connections.values() if not c.closed])
        }
