"""
Full experiment script for Lab 3 - Option 2: Dependency Analysis
Runs multiple values for each of 5 parameters to create dependency curves.
"""

import sys
import copy
import json
from pathlib import Path
import matplotlib.pyplot as plt
import yaml

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from experiments.experiment_runner import ExperimentRunner


def main():
    """Run comprehensive dependency analysis experiments."""
    
    print("="*70)
    print("LAB 3 - FULL DEPENDENCY ANALYSIS EXPERIMENTS")
    print("="*70)
    print("\nThis will run 5 parameter variation studies:")
    print("1. Request Rate: 1, 2, 3, 4, 5, 6, 8, 10 req/s (8 experiments)")
    print("2. Service Time: 0.1, 0.5, 1.0, 2.0, 3.0s (5 experiments)")
    print("3. Number of Processors (Stage 1): 1, 2, 3, 4, 5 (5 experiments)")
    print("4. Queue Size: 100, 500, 1000, 2000, 5000 (5 experiments)")
    print("5. Failure Rate: 0%, 5%, 10%, 20%, 30% (5 experiments)")
    print("\nTotal: 28 experiments × 60 seconds each")
    print("Estimated time: ~30 minutes")
    print("="*70)
    
    response = input("\nProceed with experiments? (yes/no): ")
    if response.lower() != 'yes':
        print("Experiments cancelled.")
        return
    
    # Initialize
    config_path = Path(__file__).parent.parent / 'config.yaml'
    results_dir = Path(__file__).parent / 'results_full'
    results_dir.mkdir(exist_ok=True)
    
    runner = ExperimentRunner(str(config_path), str(results_dir))
    
    with open(config_path, 'r') as f:
        base_config = yaml.safe_load(f)
    
    all_results = {}
    experiment_duration = 60
    
    # ===================================================================
    # EXPERIMENT SET 1: Request Rate Variation
    # ===================================================================
    print("\n" + "="*70)
    print("EXPERIMENT SET 1: REQUEST RATE VARIATION")
    print("="*70)
    
    request_rates = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]
    for i, rate in enumerate(request_rates, 1):
        print(f"\n[1.{i}/8] Running with request rate: {rate} req/s")
        config = copy.deepcopy(base_config)
        
        # Update both clients
        for client_id in ['K1', 'K2']:
            config['clients'][client_id]['rate'] = rate
        
        result = runner.run_experiment(f"exp1_{i}_rate_{rate}", config, experiment_duration)
        all_results[f"exp1_{i}_rate_{rate}"] = result
        
        # Save individual result
        with open(results_dir / f"exp1_{i}_rate_{rate}.json", 'w') as f:
            json.dump(result, f, indent=2)
        
        print(f"    Success Rate: {result.get('success_rate', 0):.1f}%")
        print(f"    Throughput: {result.get('total_received', 0) / result.get('elapsed_time', 1):.2f} req/s")
    
    # ===================================================================
    # EXPERIMENT SET 2: Service Time Variation
    # ===================================================================
    print("\n" + "="*70)
    print("EXPERIMENT SET 2: SERVICE TIME VARIATION")
    print("="*70)
    
    service_times = [0.1, 0.5, 1.0, 2.0, 3.0]
    for i, mean_time in enumerate(service_times, 1):
        print(f"\n[2.{i}/5] Running with service time: {mean_time}s")
        config = copy.deepcopy(base_config)
        
        # Update all processors
        for proc_id in config['processors']:
            if 'distribution' in config['processors'][proc_id]:
                dist = config['processors'][proc_id]['distribution']
                if dist['type'] == 'exponential':
                    dist['mean'] = mean_time
                elif dist['type'] == 'normal':
                    dist['mean'] = mean_time
                    dist['std'] = mean_time * 0.2
                elif dist['type'] == 'uniform':
                    dist['min'] = mean_time * 0.5
                    dist['max'] = mean_time * 1.5
                elif dist['type'] == 'fixed':
                    dist['value'] = mean_time
        
        result = runner.run_experiment(f"exp2_{i}_service_{mean_time}", config, experiment_duration)
        all_results[f"exp2_{i}_service_{mean_time}"] = result
        
        with open(results_dir / f"exp2_{i}_service_{mean_time}.json", 'w') as f:
            json.dump(result, f, indent=2)
        
        # Calculate waiting time from queue stats
        avg_wait = 0
        queue_count = 0
        for queue_stats in result.get('queues', {}).values():
            for tag_stats in queue_stats.get('waiting_times_by_tag', {}).values():
                if 'avg' in tag_stats:
                    avg_wait += tag_stats['avg']
                    queue_count += 1
        avg_waiting_time = (avg_wait / queue_count) if queue_count > 0 else 0
        
        print(f"    Success Rate: {result.get('success_rate', 0):.1f}%")
        print(f"    Avg Waiting Time: {avg_waiting_time:.2f}s")
    
    # ===================================================================
    # EXPERIMENT SET 3: Number of Processors (Stage 1) Variation
    # ===================================================================
    print("\n" + "="*70)
    print("EXPERIMENT SET 3: NUMBER OF PROCESSORS VARIATION")
    print("="*70)
    
    num_processors = [1, 2, 3, 4, 5]
    for i, num in enumerate(num_processors, 1):
        print(f"\n[3.{i}/5] Running with {num} processor(s) at Stage 1")
        config = copy.deepcopy(base_config)
        
        # Get template from P11
        template = config['processors']['P11']
        
        # Remove old stage 1 processors
        stage1_procs = [pid for pid, pcfg in config['processors'].items() 
                       if pcfg.get('stage') == 1]
        for proc_id in stage1_procs:
            del config['processors'][proc_id]
        
        # Add the desired number of processors
        base_port = 5011
        new_targets = []
        for j in range(num):
            proc_id = f'P1{j+1}'
            proc_config = copy.deepcopy(template)
            proc_config['port'] = base_port + j
            config['processors'][proc_id] = proc_config
            new_targets.append({
                'id': proc_id,
                'host': 'localhost',
                'port': base_port + j
            })
        
        # Update Q1 targets
        config['queues']['Q1']['targets'] = new_targets
        
        result = runner.run_experiment(f"exp3_{i}_procs_{num}", config, experiment_duration)
        all_results[f"exp3_{i}_procs_{num}"] = result
        
        with open(results_dir / f"exp3_{i}_procs_{num}.json", 'w') as f:
            json.dump(result, f, indent=2)
        
        print(f"    Success Rate: {result.get('success_rate', 0):.1f}%")
        print(f"    Throughput: {result.get('total_received', 0) / result.get('elapsed_time', 1):.2f} req/s")
    
    # ===================================================================
    # EXPERIMENT SET 4: Queue Size Variation
    # ===================================================================
    print("\n" + "="*70)
    print("EXPERIMENT SET 4: QUEUE SIZE VARIATION")
    print("="*70)
    
    queue_sizes = [100, 500, 1000, 2000, 5000]
    for i, size in enumerate(queue_sizes, 1):
        print(f"\n[4.{i}/5] Running with queue size: {size}")
        config = copy.deepcopy(base_config)
        config['queues']['Q1']['max_size'] = size
        
        result = runner.run_experiment(f"exp4_{i}_queue_{size}", config, experiment_duration)
        all_results[f"exp4_{i}_queue_{size}"] = result
        
        with open(results_dir / f"exp4_{i}_queue_{size}.json", 'w') as f:
            json.dump(result, f, indent=2)
        
        # Calculate average queue length
        avg_queue_len = 0
        queue_count = 0
        for queue_stats in result.get('queues', {}).values():
            if 'avg_queue_length' in queue_stats:
                avg_queue_len += queue_stats['avg_queue_length']
                queue_count += 1
        avg_queue_length = (avg_queue_len / queue_count) if queue_count > 0 else 0
        
        print(f"    Success Rate: {result.get('success_rate', 0):.1f}%")
        print(f"    Avg Queue Length: {avg_queue_length:.1f}")
    
    # ===================================================================
    # EXPERIMENT SET 5: Failure Rate Variation
    # ===================================================================
    print("\n" + "="*70)
    print("EXPERIMENT SET 5: FAILURE RATE VARIATION")
    print("="*70)
    
    failure_rates = [0.0, 0.05, 0.10, 0.20, 0.30]
    for i, rate in enumerate(failure_rates, 1):
        print(f"\n[5.{i}/5] Running with failure rate: {rate*100:.0f}%")
        config = copy.deepcopy(base_config)
        
        # Update stage 2 processors only
        for proc_id in config['processors']:
            if config['processors'][proc_id].get('stage') == 2:
                config['processors'][proc_id]['failure_rate'] = rate
        
        result = runner.run_experiment(f"exp5_{i}_failure_{int(rate*100)}", config, experiment_duration)
        all_results[f"exp5_{i}_failure_{int(rate*100)}"] = result
        
        with open(results_dir / f"exp5_{i}_failure_{int(rate*100)}.json", 'w') as f:
            json.dump(result, f, indent=2)
        
        print(f"    Success Rate: {result.get('success_rate', 0):.1f}%")
        print(f"    Failure Rate: {result.get('failure_rate', 0):.1f}%")
    
    # ===================================================================
    # Generate Dependency Charts
    # ===================================================================
    print("\n" + "="*70)
    print("GENERATING DEPENDENCY CHARTS")
    print("="*70)
    
    charts_dir = results_dir / 'charts'
    charts_dir.mkdir(exist_ok=True)
    
    # Chart 1: Request Rate Dependencies
    print("\n[Chart 1] Request Rate vs Performance Metrics")
    plot_request_rate_dependency(all_results, charts_dir)
    
    # Chart 2: Service Time Dependencies  
    print("[Chart 2] Service Time vs Performance Metrics")
    plot_service_time_dependency(all_results, charts_dir)
    
    # Chart 3: Scalability (Number of Processors)
    print("[Chart 3] Number of Processors vs Performance Metrics")
    plot_processor_dependency(all_results, charts_dir)
    
    # Chart 4: Queue Size Dependencies
    print("[Chart 4] Queue Size vs Performance Metrics")
    plot_queue_size_dependency(all_results, charts_dir)
    
    # Chart 5: Failure Rate Dependencies
    print("[Chart 5] Failure Rate vs Performance Metrics")
    plot_failure_rate_dependency(all_results, charts_dir)
    
    # Create summary table
    print("\n[Summary] Creating summary table")
    create_summary_csv(all_results, results_dir)
    
    print("\n" + "="*70)
    print("ALL EXPERIMENTS COMPLETE!")
    print(f"Results saved to: {results_dir}")
    print(f"Charts saved to: {charts_dir}")
    print("="*70)


def plot_request_rate_dependency(all_results, charts_dir):
    """Plot request rate vs performance metrics."""
    rates = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]
    
    success_rates = []
    throughputs = []
    waiting_times = []
    queue_lengths = []
    
    for i, rate in enumerate(rates, 1):
        key = f"exp1_{i}_rate_{rate}"
        if key in all_results:
            result = all_results[key]
            success_rates.append(result.get('success_rate', 0))
            throughput = result.get('total_received', 0) / result.get('elapsed_time', 1)
            throughputs.append(throughput)
            
            # Calculate average waiting time from queues
            avg_wait = 0
            wait_count = 0
            for queue_stats in result.get('queues', {}).values():
                for tag_stats in queue_stats.get('waiting_times_by_tag', {}).values():
                    if 'avg' in tag_stats:
                        avg_wait += tag_stats['avg']
                        wait_count += 1
            waiting_times.append((avg_wait / wait_count) if wait_count > 0 else 0)
            
            # Calculate average queue length
            avg_qlen = 0
            qlen_count = 0
            for queue_stats in result.get('queues', {}).values():
                if 'avg_queue_length' in queue_stats:
                    avg_qlen += queue_stats['avg_queue_length']
                    qlen_count += 1
            queue_lengths.append((avg_qlen / qlen_count) if qlen_count > 0 else 0)
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('Request Rate Dependencies', fontsize=16, fontweight='bold')
    
    # Success Rate
    axes[0, 0].plot(rates, success_rates, 'o-', linewidth=2, markersize=8, color='#2ecc71')
    axes[0, 0].set_xlabel('Request Rate (req/s)', fontsize=11)
    axes[0, 0].set_ylabel('Success Rate (%)', fontsize=11)
    axes[0, 0].set_title('Success Rate vs Request Rate')
    axes[0, 0].grid(True, alpha=0.3)
    axes[0, 0].set_ylim([0, 105])
    
    # Throughput
    axes[0, 1].plot(rates, throughputs, 'o-', linewidth=2, markersize=8, color='#3498db')
    axes[0, 1].set_xlabel('Request Rate (req/s)', fontsize=11)
    axes[0, 1].set_ylabel('Throughput (req/s)', fontsize=11)
    axes[0, 1].set_title('Throughput vs Request Rate')
    axes[0, 1].grid(True, alpha=0.3)
    
    # Waiting Time
    axes[1, 0].plot(rates, waiting_times, 'o-', linewidth=2, markersize=8, color='#e74c3c')
    axes[1, 0].set_xlabel('Request Rate (req/s)', fontsize=11)
    axes[1, 0].set_ylabel('Avg Waiting Time (s)', fontsize=11)
    axes[1, 0].set_title('Waiting Time vs Request Rate')
    axes[1, 0].grid(True, alpha=0.3)
    
    # Queue Length
    axes[1, 1].plot(rates, queue_lengths, 'o-', linewidth=2, markersize=8, color='#9b59b6')
    axes[1, 1].set_xlabel('Request Rate (req/s)', fontsize=11)
    axes[1, 1].set_ylabel('Avg Queue Length', fontsize=11)
    axes[1, 1].set_title('Queue Length vs Request Rate')
    axes[1, 1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    output_path = charts_dir / 'dependency_1_request_rate.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Saved to: {output_path}")


def plot_service_time_dependency(all_results, charts_dir):
    """Plot service time vs performance metrics."""
    service_times = [0.1, 0.5, 1.0, 2.0, 3.0]
    
    success_rates = []
    throughputs = []
    waiting_times = []
    
    for i, stime in enumerate(service_times, 1):
        key = f"exp2_{i}_service_{stime}"
        if key in all_results:
            result = all_results[key]
            success_rates.append(result.get('success_rate', 0))
            throughput = result.get('total_received', 0) / result.get('elapsed_time', 1)
            throughputs.append(throughput)
            
            # Calculate average waiting time
            avg_wait = 0
            wait_count = 0
            for queue_stats in result.get('queues', {}).values():
                for tag_stats in queue_stats.get('waiting_times_by_tag', {}).values():
                    if 'avg' in tag_stats:
                        avg_wait += tag_stats['avg']
                        wait_count += 1
            waiting_times.append((avg_wait / wait_count) if wait_count > 0 else 0)
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle('Service Time Dependencies', fontsize=16, fontweight='bold')
    
    # Success Rate
    axes[0].plot(service_times, success_rates, 'o-', linewidth=2, markersize=8, color='#2ecc71')
    axes[0].set_xlabel('Service Time (s)', fontsize=11)
    axes[0].set_ylabel('Success Rate (%)', fontsize=11)
    axes[0].set_title('Success Rate vs Service Time')
    axes[0].grid(True, alpha=0.3)
    axes[0].set_ylim([0, 105])
    
    # Throughput
    axes[1].plot(service_times, throughputs, 'o-', linewidth=2, markersize=8, color='#3498db')
    axes[1].set_xlabel('Service Time (s)', fontsize=11)
    axes[1].set_ylabel('Throughput (req/s)', fontsize=11)
    axes[1].set_title('Throughput vs Service Time')
    axes[1].grid(True, alpha=0.3)
    
    # Waiting Time
    axes[2].plot(service_times, waiting_times, 'o-', linewidth=2, markersize=8, color='#e74c3c')
    axes[2].set_xlabel('Service Time (s)', fontsize=11)
    axes[2].set_ylabel('Avg Waiting Time (s)', fontsize=11)
    axes[2].set_title('Waiting Time vs Service Time')
    axes[2].grid(True, alpha=0.3)
    
    plt.tight_layout()
    output_path = charts_dir / 'dependency_2_service_time.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Saved to: {output_path}")


def plot_processor_dependency(all_results, charts_dir):
    """Plot number of processors vs performance metrics."""
    num_processors = [1, 2, 3, 4, 5]
    
    success_rates = []
    throughputs = []
    waiting_times = []
    
    for i, num in enumerate(num_processors, 1):
        key = f"exp3_{i}_procs_{num}"
        if key in all_results:
            result = all_results[key]
            success_rates.append(result.get('success_rate', 0))
            throughput = result.get('total_received', 0) / result.get('elapsed_time', 1)
            throughputs.append(throughput)
            
            # Calculate average waiting time
            avg_wait = 0
            wait_count = 0
            for queue_stats in result.get('queues', {}).values():
                for tag_stats in queue_stats.get('waiting_times_by_tag', {}).values():
                    if 'avg' in tag_stats:
                        avg_wait += tag_stats['avg']
                        wait_count += 1
            waiting_times.append((avg_wait / wait_count) if wait_count > 0 else 0)
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle('Processor Scalability Dependencies', fontsize=16, fontweight='bold')
    
    # Success Rate
    axes[0].plot(num_processors, success_rates, 'o-', linewidth=2, markersize=8, color='#2ecc71')
    axes[0].set_xlabel('Number of Processors (Stage 1)', fontsize=11)
    axes[0].set_ylabel('Success Rate (%)', fontsize=11)
    axes[0].set_title('Success Rate vs Processors')
    axes[0].grid(True, alpha=0.3)
    axes[0].set_ylim([0, 105])
    axes[0].set_xticks(num_processors)
    
    # Throughput
    axes[1].plot(num_processors, throughputs, 'o-', linewidth=2, markersize=8, color='#3498db')
    axes[1].set_xlabel('Number of Processors (Stage 1)', fontsize=11)
    axes[1].set_ylabel('Throughput (req/s)', fontsize=11)
    axes[1].set_title('Throughput vs Processors')
    axes[1].grid(True, alpha=0.3)
    axes[1].set_xticks(num_processors)
    
    # Waiting Time
    axes[2].plot(num_processors, waiting_times, 'o-', linewidth=2, markersize=8, color='#e74c3c')
    axes[2].set_xlabel('Number of Processors (Stage 1)', fontsize=11)
    axes[2].set_ylabel('Avg Waiting Time (s)', fontsize=11)
    axes[2].set_title('Waiting Time vs Processors')
    axes[2].grid(True, alpha=0.3)
    axes[2].set_xticks(num_processors)
    
    plt.tight_layout()
    output_path = charts_dir / 'dependency_3_processors.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Saved to: {output_path}")


def plot_queue_size_dependency(all_results, charts_dir):
    """Plot queue size vs performance metrics."""
    queue_sizes = [100, 500, 1000, 2000, 5000]
    
    success_rates = []
    queue_lengths = []
    
    for i, size in enumerate(queue_sizes, 1):
        key = f"exp4_{i}_queue_{size}"
        if key in all_results:
            result = all_results[key]
            success_rates.append(result.get('success_rate', 0))
            
            # Calculate average queue length
            avg_qlen = 0
            qlen_count = 0
            for queue_stats in result.get('queues', {}).values():
                if 'avg_queue_length' in queue_stats:
                    avg_qlen += queue_stats['avg_queue_length']
                    qlen_count += 1
            queue_lengths.append((avg_qlen / qlen_count) if qlen_count > 0 else 0)
    
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle('Queue Size Dependencies', fontsize=16, fontweight='bold')
    
    # Success Rate
    axes[0].plot(queue_sizes, success_rates, 'o-', linewidth=2, markersize=8, color='#2ecc71')
    axes[0].set_xlabel('Queue Max Size', fontsize=11)
    axes[0].set_ylabel('Success Rate (%)', fontsize=11)
    axes[0].set_title('Success Rate vs Queue Size')
    axes[0].grid(True, alpha=0.3)
    axes[0].set_ylim([0, 105])
    axes[0].set_xscale('log')
    
    # Queue Length
    axes[1].plot(queue_sizes, queue_lengths, 'o-', linewidth=2, markersize=8, color='#9b59b6')
    axes[1].set_xlabel('Queue Max Size', fontsize=11)
    axes[1].set_ylabel('Avg Queue Length', fontsize=11)
    axes[1].set_title('Queue Length vs Queue Size')
    axes[1].grid(True, alpha=0.3)
    axes[1].set_xscale('log')
    
    plt.tight_layout()
    output_path = charts_dir / 'dependency_4_queue_size.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Saved to: {output_path}")


def plot_failure_rate_dependency(all_results, charts_dir):
    """Plot failure rate vs performance metrics."""
    failure_rates = [0.0, 0.05, 0.10, 0.20, 0.30]
    
    success_rates = []
    throughputs = []
    failure_rate_actual = []
    
    for i, frate in enumerate(failure_rates, 1):
        key = f"exp5_{i}_failure_{int(frate*100)}"
        if key in all_results:
            result = all_results[key]
            success_rates.append(result.get('success_rate', 0))
            throughput = result.get('total_received', 0) / result.get('elapsed_time', 1)
            throughputs.append(throughput)
            failure_rate_actual.append(result.get('failure_rate', 0))
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle('Failure Rate Dependencies', fontsize=16, fontweight='bold')
    
    failure_rate_pct = [f*100 for f in failure_rates]
    
    # Success Rate
    axes[0].plot(failure_rate_pct, success_rates, 'o-', linewidth=2, markersize=8, color='#2ecc71')
    axes[0].set_xlabel('Processor Failure Rate (%)', fontsize=11)
    axes[0].set_ylabel('Success Rate (%)', fontsize=11)
    axes[0].set_title('Success Rate vs Failure Rate')
    axes[0].grid(True, alpha=0.3)
    axes[0].set_ylim([0, 105])
    
    # Throughput
    axes[1].plot(failure_rate_pct, throughputs, 'o-', linewidth=2, markersize=8, color='#3498db')
    axes[1].set_xlabel('Processor Failure Rate (%)', fontsize=11)
    axes[1].set_ylabel('Throughput (req/s)', fontsize=11)
    axes[1].set_title('Throughput vs Failure Rate')
    axes[1].grid(True, alpha=0.3)
    
    # Actual Failure Rate
    axes[2].plot(failure_rate_pct, failure_rate_actual, 'o-', linewidth=2, markersize=8, color='#e74c3c')
    axes[2].set_xlabel('Processor Failure Rate (%)', fontsize=11)
    axes[2].set_ylabel('Measured Failure Rate (%)', fontsize=11)
    axes[2].set_title('Measured vs Expected Failure Rate')
    axes[2].grid(True, alpha=0.3)
    
    plt.tight_layout()
    output_path = charts_dir / 'dependency_5_failure_rate.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Saved to: {output_path}")


def create_summary_csv(all_results, results_dir):
    """Create a CSV summary of all experiments."""
    import csv
    
    csv_path = results_dir / 'summary_table.csv'
    with open(csv_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Experiment', 'Parameter', 'Value', 'Success Rate (%)', 
                        'Throughput (req/s)', 'Avg Wait Time (s)', 
                        'Avg Queue Length', 'Failure Rate (%)'])
        
        for exp_name, result in sorted(all_results.items()):
            # Parse experiment info
            if 'rate_' in exp_name:
                param = 'Request Rate'
                value = exp_name.split('_')[-1]
            elif 'service_' in exp_name:
                param = 'Service Time'
                value = exp_name.split('_')[-1]
            elif 'procs_' in exp_name:
                param = 'Num Processors'
                value = exp_name.split('_')[-1]
            elif 'queue_' in exp_name:
                param = 'Queue Size'
                value = exp_name.split('_')[-1]
            elif 'failure_' in exp_name:
                param = 'Failure Rate'
                value = exp_name.split('_')[-1] + '%'
            else:
                param = 'Unknown'
                value = '-'
            
            # Calculate metrics
            throughput = result.get('total_received', 0) / result.get('elapsed_time', 1)
            
            avg_wait = 0
            wait_count = 0
            for queue_stats in result.get('queues', {}).values():
                for tag_stats in queue_stats.get('waiting_times_by_tag', {}).values():
                    if 'avg' in tag_stats:
                        avg_wait += tag_stats['avg']
                        wait_count += 1
            avg_waiting_time = (avg_wait / wait_count) if wait_count > 0 else 0
            
            avg_qlen = 0
            qlen_count = 0
            for queue_stats in result.get('queues', {}).values():
                if 'avg_queue_length' in queue_stats:
                    avg_qlen += queue_stats['avg_queue_length']
                    qlen_count += 1
            avg_queue_length = (avg_qlen / qlen_count) if qlen_count > 0 else 0
            
            writer.writerow([
                exp_name,
                param,
                value,
                f"{result.get('success_rate', 0):.1f}",
                f"{throughput:.2f}",
                f"{avg_waiting_time:.2f}",
                f"{avg_queue_length:.1f}",
                f"{result.get('failure_rate', 0):.1f}"
            ])
    
    print(f"    Saved to: {csv_path}")


if __name__ == "__main__":
    main()
