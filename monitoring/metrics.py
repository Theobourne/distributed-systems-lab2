"""
Monitoring and metrics collection for dynamic scaling.
"""

import time
import logging
from typing import Dict, Any, List
from collections import defaultdict
from datetime import datetime


class MetricsCollector:
    """Collects and aggregates metrics from all nodes."""
    
    def __init__(self):
        self.logger = logging.getLogger("MetricsCollector")
        self.metrics = {
            'clients': {},
            'queues': {},
            'processors': {},
            'distributor': {}
        }
        self.start_time = time.time()
    
    def update_client_metrics(self, client_id: str, stats: Dict[str, Any]):
        """Update metrics for a client node."""
        self.metrics['clients'][client_id] = {
            'timestamp': datetime.utcnow().isoformat(),
            'stats': stats
        }
    
    def update_queue_metrics(self, queue_id: str, stats: Dict[str, Any]):
        """Update metrics for a queue node."""
        self.metrics['queues'][queue_id] = {
            'timestamp': datetime.utcnow().isoformat(),
            'stats': stats
        }
    
    def update_processor_metrics(self, processor_id: str, stats: Dict[str, Any]):
        """Update metrics for a processor node."""
        self.metrics['processors'][processor_id] = {
            'timestamp': datetime.utcnow().isoformat(),
            'stats': stats
        }
    
    def update_distributor_metrics(self, distributor_id: str, stats: Dict[str, Any]):
        """Update metrics for the distributor."""
        self.metrics['distributor'][distributor_id] = {
            'timestamp': datetime.utcnow().isoformat(),
            'stats': stats
        }
    
    def get_queue_waiting_times(self, queue_id: str) -> Dict[str, List[float]]:
        """
        Get waiting times per tag for a specific queue.
        
        Returns:
            Dictionary mapping tags to lists of waiting times
        """
        if queue_id not in self.metrics['queues']:
            return {}
        
        queue_stats = self.metrics['queues'][queue_id]['stats']
        by_tag = queue_stats.get('by_tag', {})
        
        result = {}
        for tag, tag_stats in by_tag.items():
            avg_wait = tag_stats.get('avg_waiting_time', 0.0)
            result[tag] = [avg_wait]  # Return as list for consistency
        
        return result
    
    def get_system_summary(self) -> Dict[str, Any]:
        """Get summary of system-wide metrics."""
        uptime = time.time() - self.start_time
        
        # Aggregate client stats
        total_sent = 0
        total_received = 0
        total_lost = 0
        for client_data in self.metrics['clients'].values():
            stats = client_data['stats']
            total_sent += stats.get('sent', 0)
            total_received += stats.get('received', 0)
            total_lost += stats.get('lost', 0)
        
        # Aggregate processor stats
        total_processed = 0
        total_failed = 0
        for proc_data in self.metrics['processors'].values():
            stats = proc_data['stats']
            total_processed += stats.get('total_processed', 0)
            total_failed += stats.get('total_failed', 0)
        
        # Aggregate queue stats
        queue_lengths = {}
        for queue_id, queue_data in self.metrics['queues'].items():
            stats = queue_data['stats']
            queue_lengths[queue_id] = stats.get('queue_length', 0)
        
        return {
            'uptime': uptime,
            'clients': {
                'total_sent': total_sent,
                'total_received': total_received,
                'total_lost': total_lost,
                'success_rate': (total_received / total_sent * 100) if total_sent > 0 else 0
            },
            'processors': {
                'total_processed': total_processed,
                'total_failed': total_failed,
                'failure_rate': (total_failed / (total_processed + total_failed) * 100)
                               if (total_processed + total_failed) > 0 else 0
            },
            'queues': queue_lengths
        }
    
    def print_summary(self):
        """Print a formatted summary of metrics."""
        summary = self.get_system_summary()
        
        print("\n" + "="*60)
        print(f"SYSTEM METRICS (Uptime: {summary['uptime']:.1f}s)")
        print("="*60)
        
        print("\nClients:")
        print(f"  Sent: {summary['clients']['total_sent']}")
        print(f"  Received: {summary['clients']['total_received']}")
        print(f"  Lost: {summary['clients']['total_lost']}")
        print(f"  Success Rate: {summary['clients']['success_rate']:.1f}%")
        
        print("\nProcessors:")
        print(f"  Processed: {summary['processors']['total_processed']}")
        print(f"  Failed: {summary['processors']['total_failed']}")
        print(f"  Failure Rate: {summary['processors']['failure_rate']:.1f}%")
        
        print("\nQueues:")
        for queue_id, length in summary['queues'].items():
            print(f"  {queue_id}: {length} requests")
        
        # Print waiting times per tag
        print("\nWaiting Times by Tag:")
        for queue_id, queue_data in self.metrics['queues'].items():
            stats = queue_data['stats']
            by_tag = stats.get('by_tag', {})
            if by_tag:
                print(f"  {queue_id}:")
                for tag, tag_stats in by_tag.items():
                    avg_wait = tag_stats.get('avg_waiting_time', 0.0)
                    print(f"    {tag}: {avg_wait:.3f}s")
        
        print("="*60 + "\n")
