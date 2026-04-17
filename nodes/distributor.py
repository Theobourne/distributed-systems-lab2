"""
Distributor node implementation - routes requests from stage 1 to stage 2.
"""

import threading
from typing import Dict, Any, List
from collections import defaultdict

from nodes.base_node import BaseNode
from protocol import (
    Connection, Message, MessageType, Request,
    create_request_message
)


class DistributorNode(BaseNode):
    """
    Distributor that routes requests from first stage to second stage queues.
    
    High-performance routing with configurable strategies:
    - round_robin: Distribute evenly across all queues
    - least_loaded: Send to queue with shortest length (if tracking available)
    - random: Random distribution
    """
    
    def __init__(self, node_id: str, host: str, port: int, config: Dict[str, Any],
                 queue_targets: List[Dict[str, Any]]):
        super().__init__(node_id, host, port, config)
        
        # Configuration
        self.strategy = config.get('strategy', 'round_robin')
        
        # Target queues (Q21, Q22, Q23)
        self.queue_targets = queue_targets  # [{'id', 'host', 'port'}]
        self.queue_connections: Dict[str, Connection] = {}
        
        # Round-robin state
        self.current_index = 0
        
        # Metrics
        self.metrics = {
            'total_received': 0,
            'total_forwarded': 0,
            'by_queue': defaultdict(lambda: {'forwarded': 0}),
            'by_tag': defaultdict(lambda: {'received': 0, 'forwarded': 0})
        }
        
        self.logger.info(f"Distributor initialized: strategy={self.strategy}, "
                        f"targets={len(queue_targets)}")
    
    def _start(self):
        """Start distributor-specific logic."""
        # Connect to all target queues
        for target in self.queue_targets:
            conn = self.connect_to(target['id'], target['host'], target['port'])
            if conn:
                self.queue_connections[target['id']] = conn
            else:
                self.logger.error(f"Failed to connect to queue {target['id']}")
        
        self.logger.info("Distributor started")
    
    def _stop(self):
        """Stop distributor-specific logic."""
        self.logger.info(f"Final metrics: Received={self.metrics['total_received']}, "
                        f"Forwarded={self.metrics['total_forwarded']}")
    
    def _handle_message(self, message: Message, connection: Connection):
        """Handle incoming messages from P1x processors."""
        if message.msg_type == MessageType.FORWARD:
            request = Request.from_dict(message.payload)
            self._distribute_request(request)
        else:
            self.logger.warning(f"Unexpected message type: {message.msg_type}")
    
    def _distribute_request(self, request: Request):
        """Distribute request to a second-stage queue."""
        # Mark stage
        request.mark_stage(f'{self.node_id}_received')
        
        # Update metrics
        with self.lock:
            self.metrics['total_received'] += 1
            self.metrics['by_tag'][request.tag]['received'] += 1
        
        # Select target queue based on strategy
        target_queue = self._select_queue()
        
        if not target_queue:
            self.logger.error(f"No target queue available for {request}")
            return
        
        # Get connection
        conn = self.queue_connections.get(target_queue['id'])
        if not conn or conn.closed:
            self.logger.warning(f"Reconnecting to {target_queue['id']}")
            conn = self.connect_to(
                target_queue['id'],
                target_queue['host'],
                target_queue['port']
            )
            if conn:
                self.queue_connections[target_queue['id']] = conn
            else:
                self.logger.error(f"Failed to reconnect to {target_queue['id']}")
                return
        
        # Forward request
        message = create_request_message(request)
        success = conn.send_message(message)
        
        if success:
            with self.lock:
                self.metrics['total_forwarded'] += 1
                self.metrics['by_queue'][target_queue['id']]['forwarded'] += 1
                self.metrics['by_tag'][request.tag]['forwarded'] += 1
            
            self.logger.debug(f"Distributed {request} to {target_queue['id']}")
        else:
            self.logger.error(f"Failed to distribute {request} to {target_queue['id']}")
    
    def _select_queue(self) -> Dict[str, Any]:
        """Select target queue based on configured strategy."""
        if not self.queue_targets:
            return None
        
        if self.strategy == 'round_robin':
            with self.lock:
                target = self.queue_targets[self.current_index % len(self.queue_targets)]
                self.current_index += 1
            return target
        
        elif self.strategy == 'random':
            import random
            return random.choice(self.queue_targets)
        
        elif self.strategy == 'least_loaded':
            # For least_loaded, we'd need to track queue lengths
            # For now, fall back to round-robin
            self.logger.warning("least_loaded not implemented, using round_robin")
            with self.lock:
                target = self.queue_targets[self.current_index % len(self.queue_targets)]
                self.current_index += 1
            return target
        
        else:
            # Default to round-robin
            with self.lock:
                target = self.queue_targets[self.current_index % len(self.queue_targets)]
                self.current_index += 1
            return target
    
    def get_stats(self) -> Dict[str, Any]:
        """Get distributor statistics."""
        base_stats = super().get_stats()
        with self.lock:
            base_stats.update({
                'strategy': self.strategy,
                'total_received': self.metrics['total_received'],
                'total_forwarded': self.metrics['total_forwarded'],
                'by_queue': dict(self.metrics['by_queue']),
                'by_tag': dict(self.metrics['by_tag'])
            })
        return base_stats
