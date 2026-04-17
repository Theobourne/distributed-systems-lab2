"""
Client node implementation - generates requests and receives results.
"""

import time
import threading
from typing import Dict, Any, Set
from collections import defaultdict

from nodes.base_node import BaseNode
from protocol import (
    Connection, Message, MessageType, Request,
    create_request_message, create_goodbye_message
)


class ClientNode(BaseNode):
    """
    Client node that generates requests and receives results.
    
    Responsibilities:
    - Generate requests with specific tags at configured rate
    - Send requests to Q1
    - Receive processed results from P2x processors
    - Track sent vs received counts
    - Detect lost requests
    """
    
    def __init__(self, node_id: str, host: str, port: int, config: Dict[str, Any],
                 q1_host: str, q1_port: int):
        super().__init__(node_id, host, port, config)
        
        # Configuration
        self.tags = config.get('tags', [])
        self.generation_rate = config.get('generation_rate', 1.0)  # requests/second
        self.generation_duration = config.get('generation_duration', 0)  # 0 = infinite
        
        # Target queue Q1
        self.q1_host = q1_host
        self.q1_port = q1_port
        self.q1_connection = None
        
        # Request tracking
        self.sent_requests: Set[str] = set()  # request_ids
        self.received_requests: Set[str] = set()  # request_ids
        self.lost_requests: Set[str] = set()  # request_ids
        self.request_times: Dict[str, float] = {}  # request_id -> send_time
        
        # Statistics
        self.stats = {
            'total_sent': 0,
            'total_received': 0,
            'total_lost': 0,
            'by_tag': defaultdict(lambda: {'sent': 0, 'received': 0, 'lost': 0}),
            'avg_response_time': 0.0,
            'response_times': []
        }
        
        # Generation control
        self.generator_thread = None
        self.current_tag_index = 0
        
        self.logger.info(f"Client configured with tags {self.tags}, rate={self.generation_rate}/s")
    
    def _start(self):
        """Start client-specific logic."""
        # Start request generator (it will handle Q1 connection)
        self.generator_thread = threading.Thread(target=self._generate_requests, daemon=True)
        self.generator_thread.start()
        self.threads.append(self.generator_thread)
        
        self.logger.info("Client started, will begin generating requests")
    
    def _stop(self):
        """Stop client-specific logic."""
        # Send goodbye to Q1
        if self.q1_connection and not self.q1_connection.closed:
            goodbye = create_goodbye_message(self.node_id)
            self.q1_connection.send_message(goodbye)
        
        self.logger.info(f"Final stats: Sent={self.stats['total_sent']}, "
                        f"Received={self.stats['total_received']}, "
                        f"Lost={self.stats['total_lost']}")
    
    def _generate_requests(self):
        """Generate requests at configured rate."""
        # Wait a bit for Q1 to be ready, then try to connect
        self.logger.info("Waiting for Q1 to be ready...")
        time.sleep(2)  # Give Q1 time to start
        
        # Try to connect to Q1 with retries
        max_retries = 10
        for attempt in range(max_retries):
            self.q1_connection = self.connect_to('Q1', self.q1_host, self.q1_port)
            if self.q1_connection:
                self.logger.info("Connected to Q1, starting request generation")
                break
            self.logger.warning(f"Attempt {attempt+1}/{max_retries} to connect to Q1 failed, retrying...")
            time.sleep(1)
        
        if not self.q1_connection:
            self.logger.error("Failed to connect to Q1 after all retries, cannot generate requests")
            return
        
        start_time = time.time()
        request_count = 0
        
        interval = 1.0 / self.generation_rate if self.generation_rate > 0 else 1.0
        
        while self.running:
            # Check duration limit
            if self.generation_duration > 0:
                elapsed = time.time() - start_time
                if elapsed >= self.generation_duration:
                    self.logger.info(f"Generation duration reached, sent {request_count} requests")
                    break
            
            # Generate request with next tag (round-robin through available tags)
            tag = self.tags[self.current_tag_index]
            self.current_tag_index = (self.current_tag_index + 1) % len(self.tags)
            
            request = Request(self.node_id, tag)
            self._send_request(request)
            
            request_count += 1
            
            # Sleep to maintain rate
            time.sleep(interval)
        
        self.logger.info("Request generation completed")
    
    def _send_request(self, request: Request):
        """Send a request to Q1."""
        if not self.q1_connection or self.q1_connection.closed:
            self.logger.warning("Q1 connection not available, attempting reconnect...")
            self.q1_connection = self.connect_to('Q1', self.q1_host, self.q1_port)
            if not self.q1_connection:
                self.logger.error("Failed to reconnect to Q1")
                return
        
        # Mark stage
        request.mark_stage('sent')
        
        # Track request
        with self.lock:
            self.sent_requests.add(request.request_id)
            self.request_times[request.request_id] = time.time()
            self.stats['total_sent'] += 1
            self.stats['by_tag'][request.tag]['sent'] += 1
        
        # Send to Q1
        message = create_request_message(request)
        success = self.q1_connection.send_message(message)
        
        if success:
            self.logger.debug(f"Sent {request}")
        else:
            self.logger.error(f"Failed to send {request}")
            with self.lock:
                self.sent_requests.discard(request.request_id)
                self.request_times.pop(request.request_id, None)
                self.stats['total_sent'] -= 1
                self.stats['by_tag'][request.tag]['sent'] -= 1
    
    def _handle_message(self, message: Message, connection: Connection):
        """Handle incoming messages."""
        if message.msg_type == MessageType.RESULT:
            self._handle_result(message)
        elif message.msg_type == MessageType.ERROR:
            self._handle_error(message)
        else:
            self.logger.warning(f"Unexpected message type: {message.msg_type}")
    
    def _handle_result(self, message: Message):
        """Handle result message from P2x."""
        request = Request.from_dict(message.payload)
        request_id = request.request_id
        
        with self.lock:
            if request_id in self.sent_requests:
                self.sent_requests.discard(request_id)
                self.received_requests.add(request_id)
                
                # Calculate response time
                if request_id in self.request_times:
                    send_time = self.request_times[request_id]
                    response_time = time.time() - send_time
                    self.stats['response_times'].append(response_time)
                    
                    # Update average
                    total_time = sum(self.stats['response_times'])
                    self.stats['avg_response_time'] = total_time / len(self.stats['response_times'])
                    
                    del self.request_times[request_id]
                
                # Update stats
                self.stats['total_received'] += 1
                self.stats['by_tag'][request.tag]['received'] += 1
                
                self.logger.debug(f"Received result for {request}, "
                                f"response_time={response_time:.3f}s")
            else:
                self.logger.warning(f"Received unexpected result for {request_id[:8]}")
    
    def _handle_error(self, message: Message):
        """Handle error message (e.g., request lost due to P2x failure)."""
        error_type = message.payload.get('error_type')
        details = message.payload.get('details', {})
        request_id = details.get('request_id')
        
        if request_id and error_type == 'request_lost':
            with self.lock:
                if request_id in self.sent_requests:
                    self.sent_requests.discard(request_id)
                    self.lost_requests.add(request_id)
                    
                    tag = details.get('tag', 'unknown')
                    
                    self.stats['total_lost'] += 1
                    self.stats['by_tag'][tag]['lost'] += 1
                    
                    self.logger.warning(f"Request {request_id[:8]} lost (P2x failure)")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get client statistics."""
        base_stats = super().get_stats()
        with self.lock:
            base_stats.update({
                'sent': self.stats['total_sent'],
                'received': self.stats['total_received'],
                'lost': self.stats['total_lost'],
                'pending': len(self.sent_requests),
                'avg_response_time': self.stats['avg_response_time'],
                'by_tag': dict(self.stats['by_tag'])
            })
        return base_stats
