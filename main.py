"""
Main orchestrator for the distributed system simulation.
"""

import yaml
import logging
import time
import signal
import sys
from typing import Dict, Any, List

from nodes import ClientNode, QueueNode, ProcessorNode, DistributorNode
from monitoring import MetricsCollector, DynamicScaler


class SystemOrchestrator:
    """Orchestrates the entire distributed system simulation."""
    
    def __init__(self, config_path: str = 'config.yaml'):
        # Load configuration
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Setup logging
        log_level = getattr(logging, self.config['system'].get('log_level', 'INFO'))
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s [%(name)-20s] %(levelname)-8s %(message)s',
            datefmt='%H:%M:%S'
        )
        
        self.logger = logging.getLogger("Orchestrator")
        self.logger.info("System Orchestrator initialized")
        
        # Node instances
        self.clients: Dict[str, ClientNode] = {}
        self.queues: Dict[str, QueueNode] = {}
        self.processors: Dict[str, ProcessorNode] = {}
        self.distributor: DistributorNode = None
        
        # Monitoring
        self.metrics = MetricsCollector()
        self.scaler = None
        
        # System control
        self.running = False
        self.simulation_duration = self.config['system'].get('simulation_duration', 0)
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        self.logger.info("Received shutdown signal")
        self.stop()
        sys.exit(0)
    
    def build_system(self):
        """Build all nodes according to configuration."""
        self.logger.info("Building system...")
        
        # Create Distributor
        self._create_distributor()
        
        # Create Queues
        self._create_queues()
        
        # Create Processors
        self._create_processors()
        
        # Create Clients
        self._create_clients()
        
        # Setup dynamic scaler
        if self.config.get('dynamic_scaling', {}).get('enabled', False):
            self.scaler = DynamicScaler(
                self.config['dynamic_scaling'],
                self.metrics,
                self._scale_processor
            )
        
        self.logger.info("System built successfully")
    
    def _create_clients(self):
        """Create client nodes."""
        clients_config = self.config.get('clients', {})
        q1_port = self.config['queues']['Q1']['port']
        
        for client_id, client_cfg in clients_config.items():
            client = ClientNode(
                node_id=client_id,
                host='localhost',
                port=client_cfg['port'],
                config=client_cfg,
                q1_host='localhost',
                q1_port=q1_port
            )
            self.clients[client_id] = client
            self.logger.info(f"Created {client_id}")
    
    def _create_queues(self):
        """Create queue nodes."""
        queues_config = self.config.get('queues', {})
        processors_config = self.config.get('processors', {})
        
        # Q1 - routes to first stage processors
        if 'Q1' in queues_config:
            q1_targets = []
            for proc_id, proc_cfg in processors_config.items():
                if proc_cfg.get('stage') == 1:
                    q1_targets.append({
                        'id': proc_id,
                        'host': 'localhost',
                        'port': proc_cfg['port'],
                        'tags': proc_cfg.get('tags', [])
                    })
            
            q1 = QueueNode(
                node_id='Q1',
                host='localhost',
                port=queues_config['Q1']['port'],
                config=queues_config['Q1'],
                processor_targets=q1_targets
            )
            self.queues['Q1'] = q1
            self.logger.info(f"Created Q1 with {len(q1_targets)} processor targets")
        
        # Q2x - routes to second stage processors
        for queue_id in ['Q21', 'Q22', 'Q23']:
            if queue_id in queues_config:
                # Find corresponding P2x processor
                proc_id = queue_id.replace('Q', 'P')
                if proc_id in processors_config:
                    proc_cfg = processors_config[proc_id]
                    q2_targets = [{
                        'id': proc_id,
                        'host': 'localhost',
                        'port': proc_cfg['port'],
                        'tags': proc_cfg.get('tags', [])
                    }]
                    
                    queue = QueueNode(
                        node_id=queue_id,
                        host='localhost',
                        port=queues_config[queue_id]['port'],
                        config=queues_config[queue_id],
                        processor_targets=q2_targets
                    )
                    self.queues[queue_id] = queue
                    self.logger.info(f"Created {queue_id}")
    
    def _create_processors(self):
        """Create processor nodes."""
        processors_config = self.config.get('processors', {})
        distributor_port = self.config['distributor']['port']
        
        for proc_id, proc_cfg in processors_config.items():
            stage = proc_cfg.get('stage', 1)
            
            # First stage processors send to distributor
            if stage == 1:
                target_host = 'localhost'
                target_port = distributor_port
            else:
                target_host = None
                target_port = None
            
            processor = ProcessorNode(
                node_id=proc_id,
                host='localhost',
                port=proc_cfg['port'],
                config=proc_cfg,
                stage=stage,
                target_host=target_host,
                target_port=target_port
            )
            self.processors[proc_id] = processor
            self.logger.info(f"Created {proc_id} (stage {stage})")
    
    def _create_distributor(self):
        """Create distributor node."""
        dist_config = self.config.get('distributor', {})
        queues_config = self.config.get('queues', {})
        
        # Target second stage queues
        q2_targets = []
        for queue_id in ['Q21', 'Q22', 'Q23']:
            if queue_id in queues_config:
                q2_targets.append({
                    'id': queue_id,
                    'host': 'localhost',
                    'port': queues_config[queue_id]['port']
                })
        
        self.distributor = DistributorNode(
            node_id='D',
            host='localhost',
            port=dist_config['port'],
            config=dist_config,
            queue_targets=q2_targets
        )
        self.logger.info(f"Created Distributor with {len(q2_targets)} queue targets")
    
    def start(self):
        """Start all nodes in proper order."""
        self.logger.info("Starting system...")
        self.running = True
        
        # Start in dependency order (servers before clients):
        # All server listeners must be up before any connections are attempted
        
        # 1. Start clients (as servers to receive results)
        for client in self.clients.values():
            client.start()
            time.sleep(0.1)
        
        # 2. Second stage processors
        for proc_id, proc in self.processors.items():
            if proc.stage == 2:
                proc.start()
                time.sleep(0.1)
        
        # 3. Second stage queues
        for queue_id in ['Q21', 'Q22', 'Q23']:
            if queue_id in self.queues:
                self.queues[queue_id].start()
                time.sleep(0.1)
        
        # 4. Distributor
        if self.distributor:
            self.distributor.start()
            time.sleep(0.1)
        
        # 5. First stage processors (P11, P12, P13) - BEFORE Q1
        for proc_id, proc in self.processors.items():
            if proc.stage == 1:
                proc.start()
                time.sleep(0.1)
        
        self.logger.info("All processors started, now starting Q1...")
        
        # 6. Start Q1 last (after all processors are listening)
        if 'Q1' in self.queues:
            self.queues['Q1'].start()
            time.sleep(0.5)
        
        # Wait for all connections to establish
        self.logger.info("Waiting for connections to establish...")
        time.sleep(2)
        
        # 7. Start dynamic scaler
        if self.scaler:
            monitoring_interval = self.config['system'].get('monitoring_interval', 5)
            self.scaler.start(monitoring_interval)
        
        self.logger.info("System started successfully")
        
        # Run simulation
        self._run_simulation()
    
    def _run_simulation(self):
        """Run the simulation and collect metrics."""
        start_time = time.time()
        
        try:
            while self.running:
                # Collect metrics from all nodes
                for client_id, client in self.clients.items():
                    self.metrics.update_client_metrics(client_id, client.get_stats())
                
                for queue_id, queue in self.queues.items():
                    self.metrics.update_queue_metrics(queue_id, queue.get_stats())
                
                for proc_id, proc in self.processors.items():
                    self.metrics.update_processor_metrics(proc_id, proc.get_stats())
                
                if self.distributor:
                    self.metrics.update_distributor_metrics('D', self.distributor.get_stats())
                
                # Print summary periodically
                elapsed = time.time() - start_time
                if int(elapsed) % 10 == 0:  # Every 10 seconds
                    self.metrics.print_summary()
                
                # Check simulation duration
                if self.simulation_duration > 0 and elapsed >= self.simulation_duration:
                    self.logger.info(f"Simulation duration reached: {self.simulation_duration}s")
                    break
                
                time.sleep(1)
        
        except KeyboardInterrupt:
            self.logger.info("Interrupted by user")
        finally:
            self.stop()
    
    def stop(self):
        """Stop all nodes."""
        if not self.running:
            return
        
        self.logger.info("Stopping system...")
        self.running = False
        
        # Stop scaler
        if self.scaler:
            self.scaler.stop()
        
        # Stop clients first (stop generating)
        for client in self.clients.values():
            client.stop()
        
        # Stop Q1
        if 'Q1' in self.queues:
            self.queues['Q1'].stop()
        
        # Stop first stage processors
        for proc in self.processors.values():
            if proc.stage == 1:
                proc.stop()
        
        # Stop distributor
        if self.distributor:
            self.distributor.stop()
        
        # Stop second stage queues
        for queue_id in ['Q21', 'Q22', 'Q23']:
            if queue_id in self.queues:
                self.queues[queue_id].stop()
        
        # Stop second stage processors
        for proc in self.processors.values():
            if proc.stage == 2:
                proc.stop()
        
        # Final metrics
        self.logger.info("="*60)
        self.logger.info("FINAL SYSTEM METRICS")
        self.logger.info("="*60)
        self.metrics.print_summary()
        
        if self.scaler:
            scaler_stats = self.scaler.get_stats()
            self.logger.info(f"Scaling events: {scaler_stats['processor_counts']}")
        
        self.logger.info("System stopped")
    
    def _scale_processor(self, tag: str, processor_type: str):
        """
        Callback for dynamic scaling - spawn new processor.
        
        Args:
            tag: Tag that triggered scaling
            processor_type: Type of processor to spawn (P11, P12, P13)
        """
        # Get base config for this processor type
        base_config = self.config['processors'][processor_type]
        
        # Generate new processor ID
        existing_count = sum(1 for pid in self.processors.keys() if pid.startswith(processor_type))
        new_proc_id = f"{processor_type}_{existing_count + 1}"
        new_port = base_config['port'] + 100 + existing_count
        
        # Determine target based on stage
        stage = base_config.get('stage', 1)
        if stage == 1:
            target_host = 'localhost'
            target_port = self.config['distributor']['port']
        else:
            target_host = None
            target_port = None
        
        # Create new processor
        new_processor = ProcessorNode(
            node_id=new_proc_id,
            host='localhost',
            port=new_port,
            config=base_config,
            stage=stage,
            target_host=target_host,
            target_port=target_port
        )
        
        # Start the processor
        new_processor.start()
        self.processors[new_proc_id] = new_processor
        
        # Register with Q1
        if 'Q1' in self.queues:
            self.queues['Q1'].add_processor_target({
                'id': new_proc_id,
                'host': 'localhost',
                'port': new_port,
                'tags': base_config.get('tags', [])
            })
        
        self.logger.info(f"SCALED: Created {new_proc_id} on port {new_port} for {tag}")


def main():
    """Main entry point."""
    orchestrator = SystemOrchestrator('config.yaml')
    orchestrator.build_system()
    orchestrator.start()


if __name__ == '__main__':
    main()
