"""
Dynamic scaling logic based on waiting time thresholds.
"""

import time
import logging
import threading
from typing import Dict, Any, Callable
from collections import defaultdict

from monitoring.metrics import MetricsCollector


class DynamicScaler:
    """
    Monitors waiting times and dynamically scales processors.
    
    When average waiting time for a request type exceeds threshold,
    spawns additional processing units to handle the load.
    """
    
    def __init__(self, config: Dict[str, Any], metrics_collector: MetricsCollector,
                 scale_callback: Callable[[str, str], None]):
        """
        Args:
            config: Dynamic scaling configuration
            metrics_collector: MetricsCollector instance
            scale_callback: Function to call when scaling needed (tag, processor_type)
        """
        self.logger = logging.getLogger("DynamicScaler")
        self.metrics = metrics_collector
        self.scale_callback = scale_callback
        
        # Configuration
        self.enabled = config.get('enabled', True)
        self.thresholds = config.get('thresholds', {
            'Z1': 2.0,
            'Z2': 1.5,
            'Z3': 1.0
        })
        self.monitoring_window = config.get('monitoring_window', 50)
        self.cooldown = config.get('cooldown', 10)  # seconds
        self.max_processors_per_type = config.get('max_processors_per_type', 5)
        
        # State tracking
        self.last_scale_time: Dict[str, float] = defaultdict(float)  # tag -> timestamp
        self.processor_count: Dict[str, int] = defaultdict(int)  # processor_type -> count
        
        # Monitor thread
        self.running = False
        self.monitor_thread = None
        
        self.logger.info(f"DynamicScaler initialized: enabled={self.enabled}, "
                        f"thresholds={self.thresholds}")
    
    def start(self, monitoring_interval: float = 5.0):
        """
        Start the dynamic scaler.
        
        Args:
            monitoring_interval: How often to check metrics (seconds)
        """
        if not self.enabled:
            self.logger.info("Dynamic scaling disabled")
            return
        
        self.running = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            args=(monitoring_interval,),
            daemon=True
        )
        self.monitor_thread.start()
        self.logger.info("Dynamic scaler started")
    
    def stop(self):
        """Stop the dynamic scaler."""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
        self.logger.info("Dynamic scaler stopped")
    
    def _monitor_loop(self, interval: float):
        """Main monitoring loop."""
        while self.running:
            try:
                self._check_scaling_conditions()
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}", exc_info=True)
            
            time.sleep(interval)
    
    def _check_scaling_conditions(self):
        """Check if scaling is needed based on current metrics."""
        # Check Q1 (first stage queue) waiting times
        waiting_times_by_tag = self.metrics.get_queue_waiting_times('Q1')
        
        for tag, waiting_times in waiting_times_by_tag.items():
            if not waiting_times:
                continue
            
            # Calculate average waiting time
            avg_wait = sum(waiting_times) / len(waiting_times)
            threshold = self.thresholds.get(tag, float('inf'))
            
            if avg_wait > threshold:
                self._trigger_scaling(tag, avg_wait, threshold)
    
    def _trigger_scaling(self, tag: str, current_wait: float, threshold: float):
        """
        Trigger scaling for a specific tag.
        
        Args:
            tag: Request tag (Z1, Z2, Z3)
            current_wait: Current average waiting time
            threshold: Configured threshold
        """
        # Check cooldown
        now = time.time()
        last_scale = self.last_scale_time[tag]
        if now - last_scale < self.cooldown:
            return
        
        # Determine which processor type to spawn
        if tag == 'Z1':
            # Z1 can be handled by P11 or P13
            processor_type = 'P11' if self.processor_count['P11'] <= self.processor_count['P13'] else 'P13'
        elif tag == 'Z2':
            # Z2 can be handled by P12 or P13
            processor_type = 'P12' if self.processor_count['P12'] <= self.processor_count['P13'] else 'P13'
        else:  # Z3
            # Z3 can only be handled by P13
            processor_type = 'P13'
        
        # Check if we've reached the limit
        if self.processor_count[processor_type] >= self.max_processors_per_type:
            self.logger.warning(f"Max processors reached for {processor_type}, cannot scale for {tag}")
            return
        
        # Trigger scaling
        self.logger.info(f"SCALING TRIGGERED: {tag} waiting time {current_wait:.3f}s > {threshold:.3f}s")
        self.logger.info(f"Spawning additional {processor_type} processor")
        
        try:
            self.scale_callback(tag, processor_type)
            self.processor_count[processor_type] += 1
            self.last_scale_time[tag] = now
            
            self.logger.info(f"Successfully scaled: {processor_type} count now {self.processor_count[processor_type]}")
        except Exception as e:
            self.logger.error(f"Failed to scale: {e}", exc_info=True)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get scaler statistics."""
        return {
            'enabled': self.enabled,
            'processor_counts': dict(self.processor_count),
            'last_scale_times': {
                tag: time.time() - ts if ts > 0 else None
                for tag, ts in self.last_scale_time.items()
            }
        }
