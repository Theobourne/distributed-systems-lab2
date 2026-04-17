"""
Queue node implementation - buffers and orders requests.
"""

import time
import threading
from typing import Dict, Any, List
from queue import PriorityQueue, Queue as SimpleQueue, LifoQueue
from collections import defaultdict, deque
from datetime import datetime

from nodes.base_node import BaseNode
from protocol import (
    Connection, Message, MessageType, Request, Priority,
    create_process_message, create_ack_message
)


class QueueNode(BaseNode):
    """
    Queue node that buffers and orders requests.
    
    Supports three queue types:
    - FIFO: First-In-First-Out
    - LIFO: Last-In-First-Out  
    - Priority: Orders by priority (Z3 > Z2 > Z1), then FIFO
    
    Can operate in reliable mode where requests are only removed
    after acknowledgment from processor.
    """
    
    def __init__(self, node_id: str, host: str, port: int, config: Dict[str, Any],
                 processor_targets: List[Dict[str, Any]]):
        super().__init__(node_id, host, port, config)
        
        # Configuration
        queue_type = config.get('type', 'fifo').lower()
        self.reliable = config.get('reliable', False)
        self.max_size = config.get('max_size', 1000)
        
        # Create appropriate queue
        if queue_type == 'priority':
            self.queue = PriorityQueue(maxsize=self.max_size)
            self.queue_type = 'priority'
        elif queue_type == 'lifo':
            self.queue = LifoQueue(maxsize=self.max_size)
            self.queue_type = 'lifo'
        else:
            self.queue = SimpleQueue(maxsize=self.max_size)
            self.queue_type = 'fifo'
        
        # Processor targets (nodes to send requests to)
        self.processor_targets = processor_targets  # [{'id', 'host', 'port', 'tags'}]
        self.processor_connections: Dict[str, Connection] = {}
        
        # Cyclic distribution state (for load balancing)
        self.distribution_index: Dict[str, int] = defaultdict(int)  # tag -> index
        
        # Reliable mode: track pending acknowledgments
        self.pending_acks: Dict[str, Request] = {}  # request_id -> Request
        
        # Metrics for dynamic scaling
        self.metrics = {
            'total_received': 0,
            'total_dispatched': 0,
            'queue_length': 0,
            'by_tag': defaultdict(lambda: {
                'received': 0,
                'dispatched': 0,
                'waiting_times': deque(maxlen=100),  # Last 100 requests
                'avg_waiting_time': 0.0
            })
        }
        
        # Dispatcher thread
        self.dispatcher_thread = None
        
        self.logger.info(f"Queue initialized: type={queue_type}, reliable={self.reliable}, "
                        f"max_size={self.max_size}, targets={len(processor_targets)}")
    
    def _start(self):
        """Start queue-specific logic."""
        # Start dispatcher (it will handle connections)
        self.dispatcher_thread = threading.Thread(target=self._dispatch_loop, daemon=True)
        self.dispatcher_thread.start()
        self.threads.append(self.dispatcher_thread)
        
        self.logger.info("Queue started, dispatcher will connect to processors as needed")
    
    def _stop(self):
        """Stop queue-specific logic."""
        self.logger.info(f"Final metrics: Received={self.metrics['total_received']}, "
                        f"Dispatched={self.metrics['total_dispatched']}, "
                        f"Queue length={self.queue.qsize()}")
    
    def _handle_message(self, message: Message, connection: Connection):
        """Handle incoming messages."""
        if message.msg_type == MessageType.REQUEST:
            self._handle_request(message)
        elif message.msg_type == MessageType.ACK:
            self._handle_ack(message)
        else:
            self.logger.warning(f"Unexpected message type: {message.msg_type}")
    
    def _handle_request(self, message: Message):
        """Handle incoming request - add to queue."""
        request = Request.from_dict(message.payload)
        
        # Mark stage
        request.mark_stage(f'{self.node_id}_entry')
        
        try:
            # Add to queue (blocking with timeout)
            self.queue.put(request, timeout=1.0)
            
            # Update metrics
            with self.lock:
                self.metrics['total_received'] += 1
                self.metrics['queue_length'] = self.queue.qsize()
                self.metrics['by_tag'][request.tag]['received'] += 1
            
            self.logger.debug(f"Queued {request}, queue_size={self.queue.qsize()}")
            
        except:
            self.logger.error(f"Queue full, dropping {request}")
    
    def _handle_ack(self, message: Message):
        """Handle acknowledgment from processor (reliable mode)."""
        if not self.reliable:
            return
        
        request_id = message.payload.get('request_id')
        
        with self.lock:
            if request_id in self.pending_acks:
                del self.pending_acks[request_id]
                self.logger.debug(f"Acknowledged {request_id[:8]}")
            else:
                self.logger.warning(f"Unexpected ACK for {request_id[:8]}")
    
    def _dispatch_loop(self):
        """Continuously dispatch requests to processors."""
        # Give processors time to start their servers
        self.logger.info("Dispatcher waiting for processors to be ready...")
        time.sleep(1.0)
        self.logger.info("Dispatcher starting to process queue")
        
        while self.running:
            try:
                # Get next request (blocking with timeout)
                request = self.queue.get(timeout=0.5)
                
                # Find suitable processors for this request's tag
                suitable_processors = self._get_suitable_processors(request.tag)
                
                if not suitable_processors:
                    self.logger.error(f"No suitable processors for {request.tag}")
                    self.queue.task_done()
                    continue
                
                # Select processor using cyclic distribution
                processor_target = self._select_processor(request.tag, suitable_processors)
                
                # Get/establish connection
                conn = self.processor_connections.get(processor_target['id'])
                if not conn or conn.closed:
                    self.logger.warning(f"Reconnecting to {processor_target['id']}")
                    conn = self.connect_to(
                        processor_target['id'],
                        processor_target['host'],
                        processor_target['port']
                    )
                    if conn:
                        self.processor_connections[processor_target['id']] = conn
                    else:
                        self.logger.error(f"Failed to reconnect to {processor_target['id']}")
                        # Put request back
                        self.queue.put(request)
                        time.sleep(1.0)
                        continue
                
                # Calculate waiting time
                entry_time = request.hop_timestamps.get(f'{self.node_id}_entry')
                if entry_time:
                    entry_dt = datetime.fromisoformat(entry_time)
                    waiting_time = (datetime.utcnow() - entry_dt).total_seconds()
                    
                    with self.lock:
                        tag_metrics = self.metrics['by_tag'][request.tag]
                        tag_metrics['waiting_times'].append(waiting_time)
                        
                        # Update average
                        if tag_metrics['waiting_times']:
                            tag_metrics['avg_waiting_time'] = sum(tag_metrics['waiting_times']) / len(tag_metrics['waiting_times'])
                
                # Mark dispatch stage
                request.mark_stage(f'{self.node_id}_dispatch')
                
                # Send to processor
                message = create_process_message(request)
                success = conn.send_message(message)
                
                if success:
                    # Update metrics
                    with self.lock:
                        self.metrics['total_dispatched'] += 1
                        self.metrics['queue_length'] = self.queue.qsize()
                        self.metrics['by_tag'][request.tag]['dispatched'] += 1
                        
                        # Track for reliable mode
                        if self.reliable:
                            self.pending_acks[request.request_id] = request
                    
                    self.logger.debug(f"Dispatched {request} to {processor_target['id']}")
                else:
                    self.logger.error(f"Failed to send to {processor_target['id']}")
                    # Put request back
                    self.queue.put(request)
                    time.sleep(0.5)
                
                self.queue.task_done()
                
            except Exception as e:
                if self.running:
                    # Timeout/Empty is normal when queue is empty, other exceptions should be logged
                    if "Empty" not in str(type(e)):
                        self.logger.error(f"Dispatch error: {e}", exc_info=True)
    
    def _get_suitable_processors(self, tag: str) -> List[Dict[str, Any]]:
        """Get list of processors that can handle this tag."""
        suitable = []
        for target in self.processor_targets:
            if tag in target.get('tags', []):
                suitable.append(target)
        return suitable
    
    def _select_processor(self, tag: str, suitable_processors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select processor using cyclic/round-robin distribution."""
        with self.lock:
            index = self.distribution_index[tag]
            selected = suitable_processors[index % len(suitable_processors)]
            self.distribution_index[tag] = (index + 1) % len(suitable_processors)
        return selected
    
    def add_processor_target(self, processor_info: Dict[str, Any]):
        """
        Dynamically add a new processor target (for scaling).
        
        Args:
            processor_info: {'id', 'host', 'port', 'tags'}
        """
        with self.lock:
            # Check if already exists
            for target in self.processor_targets:
                if target['id'] == processor_info['id']:
                    self.logger.warning(f"Processor {processor_info['id']} already registered")
                    return
            
            # Add to targets
            self.processor_targets.append(processor_info)
            
            # Establish connection
            conn = self.connect_to(
                processor_info['id'],
                processor_info['host'],
                processor_info['port']
            )
            if conn:
                self.processor_connections[processor_info['id']] = conn
                self.logger.info(f"Added processor target: {processor_info['id']}")
            else:
                self.logger.error(f"Failed to connect to new processor {processor_info['id']}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics."""
        base_stats = super().get_stats()
        with self.lock:
            base_stats.update({
                'queue_type': self.queue_type,
                'queue_length': self.queue.qsize(),
                'reliable': self.reliable,
                'pending_acks': len(self.pending_acks) if self.reliable else 0,
                'total_received': self.metrics['total_received'],
                'total_dispatched': self.metrics['total_dispatched'],
                'by_tag': {
                    tag: {
                        'received': metrics['received'],
                        'dispatched': metrics['dispatched'],
                        'avg_waiting_time': metrics['avg_waiting_time']
                    }
                    for tag, metrics in self.metrics['by_tag'].items()
                }
            })
        return base_stats
    
    def get_waiting_times(self, tag: str) -> List[float]:
        """Get recent waiting times for a specific tag."""
        with self.lock:
            return list(self.metrics['by_tag'][tag]['waiting_times'])
