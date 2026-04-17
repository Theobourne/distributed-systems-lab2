"""
Experiment Runner for Lab 3
Runs experiments varying different system parameters and collects performance metrics.
"""

import yaml
import json
import time
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any
import copy

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from main import SystemOrchestrator


class ExperimentRunner:
    """Runs controlled experiments on the distributed system."""
    
    def __init__(self, base_config_path: str, output_dir: str = "experiment_results"):
        """Initialize experiment runner."""
        self.base_config_path = base_config_path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Load base configuration
        with open(base_config_path, 'r') as f:
            self.base_config = yaml.safe_load(f)
    
    def run_experiment(self, experiment_name: str, config: Dict, duration: int = 60) -> Dict[str, Any]:
        """Run a single experiment and collect metrics."""
        print(f"\n{'='*60}")
        print(f"Running experiment: {experiment_name}")
        print(f"Duration: {duration}s")
        print(f"{'='*60}\n")
        
        # Set the simulation duration in config
        config['system']['simulation_duration'] = duration
        
        # Create temporary config file
        temp_config_path = self.output_dir / f"temp_config_{experiment_name}.yaml"
        with open(temp_config_path, 'w') as f:
            yaml.dump(config, f)
        
        # Run the system
        orchestrator = SystemOrchestrator(str(temp_config_path))
        orchestrator.build_system()
        
        start_time = time.time()
        orchestrator.start()
        
        # Wait for experiment duration (add small buffer for startup/shutdown)
        time.sleep(duration + 5)
        
        # Collect final metrics before stopping
        metrics = self._collect_metrics(orchestrator)
        
        # Stop system
        orchestrator.stop()
        
        elapsed = time.time() - start_time
        metrics['elapsed_time'] = elapsed
        metrics['experiment_name'] = experiment_name
        metrics['config'] = config
        
        # Clean up temp file
        try:
            temp_config_path.unlink()
        except:
            pass
        
        return metrics
    
    def _collect_metrics(self, orchestrator: SystemOrchestrator) -> Dict[str, Any]:
        """Collect detailed metrics from all system nodes."""
        metrics = {
            'timestamp': datetime.now().isoformat(),
            'clients': {},
            'queues': {},
            'processors': {},
            'distributor': {}
        }
        
        # Client metrics
        total_sent = 0
        total_received = 0
        for client_id, client in orchestrator.clients.items():
            stats = client.get_stats()
            metrics['clients'][client_id] = stats
            total_sent += stats.get('sent', 0)
            total_received += stats.get('received', 0)
        
        metrics['total_sent'] = total_sent
        metrics['total_received'] = total_received
        metrics['success_rate'] = (total_received / total_sent * 100) if total_sent > 0 else 0
        
        # Queue metrics
        for queue_id, queue in orchestrator.queues.items():
            metrics['queues'][queue_id] = queue.get_stats()
        
        # Processor metrics
        total_processed = 0
        total_failed = 0
        for proc_id, proc in orchestrator.processors.items():
            stats = proc.get_stats()
            metrics['processors'][proc_id] = stats
            total_processed += stats.get('total_processed', 0)
            total_failed += stats.get('total_failed', 0)
        
        metrics['total_processed'] = total_processed
        metrics['total_failed'] = total_failed
        metrics['failure_rate'] = (total_failed / total_processed * 100) if total_processed > 0 else 0
        
        # Distributor metrics
        if orchestrator.distributor:
            metrics['distributor']['D'] = orchestrator.distributor.get_stats()
        
        return metrics
    
    def run_baseline(self, duration: int = 60) -> Dict[str, Any]:
        """Run baseline experiment with default configuration."""
        return self.run_experiment("baseline", self.base_config, duration)
    
    def vary_request_rate(self, rates: List[float], duration: int = 60) -> List[Dict[str, Any]]:
        """Vary request generation rate."""
        results = []
        
        for rate in rates:
            config = copy.deepcopy(self.base_config)
            # Update all client rates
            for client_id in config['clients']:
                config['clients'][client_id]['rate'] = rate
            
            result = self.run_experiment(f"rate_{rate}", config, duration)
            result['parameter'] = 'request_rate'
            result['value'] = rate
            results.append(result)
        
        return results
    
    def vary_service_time(self, means: List[float], duration: int = 60) -> List[Dict[str, Any]]:
        """Vary service time (processing time mean)."""
        results = []
        
        for mean in means:
            config = copy.deepcopy(self.base_config)
            # Update processor service times
            for proc_id in config['processors']:
                if 'distribution' in config['processors'][proc_id]:
                    dist = config['processors'][proc_id]['distribution']
                    if dist['type'] == 'exponential':
                        dist['mean'] = mean
                    elif dist['type'] == 'normal':
                        dist['mean'] = mean
                    elif dist['type'] == 'uniform':
                        dist['min'] = mean * 0.5
                        dist['max'] = mean * 1.5
                    elif dist['type'] == 'fixed':
                        dist['value'] = mean
            
            result = self.run_experiment(f"service_time_{mean}", config, duration)
            result['parameter'] = 'service_time'
            result['value'] = mean
            results.append(result)
        
        return results
    
    def vary_num_processors(self, counts: List[int], stage: int = 1, duration: int = 60) -> List[Dict[str, Any]]:
        """Vary number of processors at a given stage."""
        results = []
        
        for count in counts:
            config = copy.deepcopy(self.base_config)
            
            # Get base processor config for this stage
            base_procs = {pid: pcfg for pid, pcfg in config['processors'].items() 
                         if pcfg.get('stage') == stage}
            
            if not base_procs:
                print(f"No processors found for stage {stage}")
                continue
            
            # Take first processor as template
            template_id = list(base_procs.keys())[0]
            template = base_procs[template_id]
            
            # Remove old processors for this stage
            config['processors'] = {pid: pcfg for pid, pcfg in config['processors'].items() 
                                   if pcfg.get('stage') != stage}
            
            # Add new processors
            base_port = 5011 if stage == 1 else 5031
            for i in range(count):
                proc_id = f"P{stage}{i+1}"
                proc_config = copy.deepcopy(template)
                proc_config['port'] = base_port + i
                config['processors'][proc_id] = proc_config
            
            # Update queue targets
            if stage == 1:
                new_targets = [{'id': f"P1{i+1}", 'host': 'localhost', 'port': base_port + i} 
                              for i in range(count)]
                config['queues']['Q1']['targets'] = new_targets
            
            result = self.run_experiment(f"processors_stage{stage}_{count}", config, duration)
            result['parameter'] = f'num_processors_stage{stage}'
            result['value'] = count
            results.append(result)
        
        return results
    
    def vary_queue_size(self, sizes: List[int], queue_id: str = 'Q1', duration: int = 60) -> List[Dict[str, Any]]:
        """Vary queue buffer size."""
        results = []
        
        for size in sizes:
            config = copy.deepcopy(self.base_config)
            config['queues'][queue_id]['max_size'] = size
            
            result = self.run_experiment(f"queue_size_{size}", config, duration)
            result['parameter'] = 'queue_size'
            result['value'] = size
            results.append(result)
        
        return results
    
    def vary_failure_rate(self, rates: List[float], duration: int = 60) -> List[Dict[str, Any]]:
        """Vary processor failure rate."""
        results = []
        
        for rate in rates:
            config = copy.deepcopy(self.base_config)
            # Update stage 2 processor failure rates
            for proc_id in config['processors']:
                if config['processors'][proc_id].get('stage') == 2:
                    config['processors'][proc_id]['failure_rate'] = rate
            
            result = self.run_experiment(f"failure_rate_{rate}", config, duration)
            result['parameter'] = 'failure_rate'
            result['value'] = rate
            results.append(result)
        
        return results
    
    def save_results(self, results: List[Dict[str, Any]], filename: str):
        """Save experiment results to JSON file."""
        output_path = self.output_dir / filename
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to: {output_path}")


if __name__ == "__main__":
    # Example usage
    runner = ExperimentRunner("config.yaml", "experiment_results")
    
    # Run baseline
    print("Running baseline experiment...")
    baseline = runner.run_baseline(duration=30)
    runner.save_results([baseline], "baseline.json")
