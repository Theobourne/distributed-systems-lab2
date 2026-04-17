"""
Processor node implementation - processes requests with simulated work.
"""

import time
import random
import threading
from typing import Dict, Any, Optional
from collections import defaultdict

import numpy as np

from nodes.base_node import BaseNode
from protocol import (
    Connection, Message, MessageType, Request,
    create_forward_message, create_result_message, create_ack_message,
    create_error_message
)


class ProcessorNode(BaseNode):
    """
    Processor node that simulates request processing.
    
    First stage processors (P1x) send to Distributor.
    Second stage processors (P2x) send results back to clients and may fail.
    """
    
    def __init__(self, node_id: str, host: str, port: int, config: Dict[str, Any],
                 stage: int, target_host: str = None, target_port: int = None):
        super().__init__(node_id, host, port, config)
        
        # Configuration
        self.stage = stage  # 1 or 2
        self.tags = config.get('tags', [])
        self.failure_rate = config.get('failure_rate', 0.0)
        
        # Processing time configuration
        proc_time_config = config.get('processing_time', {})
        self.distribution = proc_time_config.get('distribution', 'fixed')
        self.dist_params = proc_time_config
        
        # Target for forwarding (Distributor for stage 1, None for stage 2)
        self.target_host = target_host
        self.target_port = target_port
        self.target_connection = None
        
        # Client connections (for stage 2 to send results back)
        self.client_connections: Dict[str, Connection] = {}  # client_id -> Connection
        
        # Metrics
        self.metrics = {
            'total_processed': 0,
            'total_failed': 0,
            'by_tag': defaultdict(lambda: {'processed': 0, 'failed': 0}),
            'avg_processing_time': 0.0,
            'processing_times': []
        }
        
        # Worker threads
        self.worker_threads = []
        self.num_workers = config.get('num_workers', 3)
        
        self.logger.info(f"Processor initialized: stage={stage}, tags={self.tags}, "
                        f"distribution={self.distribution}, failure_rate={self.failure_rate}")
    
    def _start(self):
        """Start processor-specific logic."""
        # Connect to target (Distributor for stage 1)
        if self.stage == 1 and self.target_host and self.target_port:
            self.target_connection = self.connect_to('Distributor', self.target_host, self.target_port)
            if not self.target_connection:
                self.logger.error("Failed to connect to Distributor")
        
        # Start worker threads
        for i in range(self.num_workers):
            worker = threading.Thread(target=self._worker_loop, args=(i,), daemon=True)
            worker.start()
            self.worker_threads.append(worker)
            self.threads.append(worker)
        
        self.logger.info(f"Processor started with {self.num_workers} workers")
    
    def _stop(self):
        """Stop processor-specific logic."""
        self.logger.info(f"Final metrics: Processed={self.metrics['total_processed']}, "
                        f"Failed={self.metrics['total_failed']}")
    
    def _handle_message(self, message: Message, connection: Connection):
        """Handle incoming messages - add to processing queue."""
        if message.msg_type == MessageType.PROCESS:
            request = Request.from_dict(message.payload)
            
            # Send ACK if sender supports reliable delivery
            ack = create_ack_message(request.request_id)
            connection.send_message(ack)
            
            # Process in a worker thread (spawn new thread for each request)
            worker = threading.Thread(
                target=self._process_request,
                args=(request, connection),
                daemon=True
            )
            worker.start()
        else:
            self.logger.warning(f"Unexpected message type: {message.msg_type}")
    
    def _worker_loop(self, worker_id: int):
        """Worker thread loop (placeholder for queue-based workers if needed)."""
        self.logger.debug(f"Worker {worker_id} started")
        while self.running:
            time.sleep(0.1)
        self.logger.debug(f"Worker {worker_id} stopped")
    
    def _process_request(self, request: Request, source_connection: Connection):
        """Process a single request."""
        # Mark processing start
        request.mark_stage(f'{self.node_id}_start')
        
        # Check for failure (stage 2 only)
        if self.stage == 2 and self._should_fail():
            self._handle_failure(request)
            return
        
        # Simulate processing time
        processing_time = self._get_processing_time()
        time.sleep(processing_time)
        
        # Mark processing end
        request.mark_stage(f'{self.node_id}_end')
        
        # Update metrics
        with self.lock:
            self.metrics['total_processed'] += 1
            self.metrics['by_tag'][request.tag]['processed'] += 1
            self.metrics['processing_times'].append(processing_time)
            
            # Update average
            total_time = sum(self.metrics['processing_times'])
            self.metrics['avg_processing_time'] = total_time / len(self.metrics['processing_times'])
        
        self.logger.debug(f"Processed {request}, time={processing_time:.3f}s")
        
        # Forward to next stage
        if self.stage == 1:
            self._forward_to_distributor(request)
        else:  # stage == 2
            self._send_result_to_client(request)
    
    def _should_fail(self) -> bool:
        """Determine if this processing should fail."""
        return random.random() < self.failure_rate
    
    def _handle_failure(self, request: Request):
        """Handle processor failure - request is lost."""
        with self.lock:
            self.metrics['total_failed'] += 1
            self.metrics['by_tag'][request.tag]['failed'] += 1
        
        self.logger.warning(f"Processor failed while processing {request}")
        
        # Optionally notify client about failure
        # (In a real system, this might be handled by timeouts)
        # For now, we just don't send the result, simulating loss
    
    def _get_processing_time(self) -> float:
        """Generate processing time based on configured distribution."""
        if self.distribution == 'fixed':
            return self.dist_params.get('value', 0.5)
        
        elif self.distribution == 'uniform':
            min_val = self.dist_params.get('min', 0.1)
            max_val = self.dist_params.get('max', 1.0)
            return random.uniform(min_val, max_val)
        
        elif self.distribution == 'exponential':
            lambda_param = self.dist_params.get('lambda', 1.0)
            return np.random.exponential(1.0 / lambda_param)
        
        elif self.distribution == 'normal':
            mean = self.dist_params.get('mean', 0.5)
            std = self.dist_params.get('std', 0.1)
            return max(0.0, np.random.normal(mean, std))
        
        else:
            self.logger.warning(f"Unknown distribution: {self.distribution}, using fixed 0.5s")
            return 0.5
    
    def _forward_to_distributor(self, request: Request):
        """Forward request to Distributor (stage 1 only)."""
        if not self.target_connection or self.target_connection.closed:
            self.logger.warning("Reconnecting to Distributor")
            self.target_connection = self.connect_to('Distributor', self.target_host, self.target_port)
            if not self.target_connection:
                self.logger.error(f"Failed to forward {request}: no Distributor connection")
                return
        
        message = create_forward_message(request)
        success = self.target_connection.send_message(message)
        
        if success:
            self.logger.debug(f"Forwarded {request} to Distributor")
        else:
            self.logger.error(f"Failed to forward {request}")
    
    def _send_result_to_client(self, request: Request):
        """Send result back to client (stage 2 only)."""
        client_id = request.client_id
        
        # Get or establish connection to client
        conn = self.client_connections.get(client_id)
        if not conn or conn.closed:
            # Parse client_id to get connection info (assuming format "K1" -> port 6001, etc.)
            # This is a simplification; in production, you'd have a registry
            if client_id == 'K1':
                client_host, client_port = 'localhost', 6001
            elif client_id == 'K2':
                client_host, client_port = 'localhost', 6002
            else:
                self.logger.error(f"Unknown client: {client_id}")
                return
            
            conn = self.connect_to(client_id, client_host, client_port)
            if conn:
                self.client_connections[client_id] = conn
            else:
                self.logger.error(f"Failed to connect to client {client_id}")
                return
        
        message = create_result_message(request)
        success = conn.send_message(message)
        
        if success:
            self.logger.debug(f"Sent result for {request} to {client_id}")
        else:
            self.logger.error(f"Failed to send result to {client_id}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get processor statistics."""
        base_stats = super().get_stats()
        with self.lock:
            base_stats.update({
                'stage': self.stage,
                'tags': self.tags,
                'total_processed': self.metrics['total_processed'],
                'total_failed': self.metrics['total_failed'],
                'avg_processing_time': self.metrics['avg_processing_time'],
                'by_tag': dict(self.metrics['by_tag'])
            })
        return base_stats
