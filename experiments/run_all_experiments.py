"""
Main experiment script for Lab 3.
Runs 5 parameter variations and generates comparison charts.
"""

import sys
import copy
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from experiments.experiment_runner import ExperimentRunner
from experiments.visualize_results import ResultsVisualizer


def main():
    """Run all experiments for Lab 3."""
    
    print("="*70)
    print("LAB 3 - PERFORMANCE ANALYSIS EXPERIMENTS")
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
    
    # Auto-proceed with experiments
    print("\nProceeding with experiments...")
    # response = input("\nProceed with experiments? (y/n): ")
    # if response.lower() != 'y':
    #     print("Experiments cancelled.")
    #     return
    
    # Initialize experiment runner
    runner = ExperimentRunner("config.yaml", "experiment_results")
    
    # 1. Baseline
    print("\n" + "="*70)
    print("RUNNING BASELINE (Experiment 0/5)")
    print("="*70)
    baseline = runner.run_baseline(duration=60)
    runner.save_results([baseline], "baseline.json")
    
    # 2. Increased Request Rate
    print("\n" + "="*70)
    print("EXPERIMENT 1/5: INCREASED REQUEST RATE (10 req/s)")
    print("="*70)
    config = copy.deepcopy(runner.base_config)
    for client_id in config['clients']:
        config['clients'][client_id]['rate'] = 10.0
    exp1 = runner.run_experiment("request_rate_10", config, 60)
    exp1['parameter'] = 'request_rate'
    exp1['value'] = 10.0
    runner.save_results([exp1], "exp1_request_rate.json")
    
    # 3. Increased Service Time
    print("\n" + "="*70)
    print("EXPERIMENT 2/5: INCREASED SERVICE TIME (2.0s mean)")
    print("="*70)
    config = copy.deepcopy(runner.base_config)
    for proc_id in config['processors']:
        if 'distribution' in config['processors'][proc_id]:
            dist = config['processors'][proc_id]['distribution']
            if dist['type'] == 'exponential':
                dist['mean'] = 2.0
            elif dist['type'] == 'normal':
                dist['mean'] = 2.0
            elif dist['type'] == 'uniform':
                dist['min'] = 1.0
                dist['max'] = 3.0
            elif dist['type'] == 'fixed':
                dist['value'] = 2.0
    exp2 = runner.run_experiment("service_time_2.0", config, 60)
    exp2['parameter'] = 'service_time'
    exp2['value'] = 2.0
    runner.save_results([exp2], "exp2_service_time.json")
    
    # 4. More Processors at Stage 1
    print("\n" + "="*70)
    print("EXPERIMENT 3/5: MORE PROCESSORS (5 at Stage 1)")
    print("="*70)
    config = copy.deepcopy(runner.base_config)
    # Get template processor
    template = config['processors']['P11']
    # Remove old stage 1 processors
    config['processors'] = {pid: pcfg for pid, pcfg in config['processors'].items() 
                           if pcfg.get('stage') != 1}
    # Add 5 processors
    base_port = 5011
    for i in range(5):
        proc_id = f"P1{i+1}"
        proc_config = copy.deepcopy(template)
        proc_config['port'] = base_port + i
        config['processors'][proc_id] = proc_config
    # Update Q1 targets
    config['queues']['Q1']['targets'] = [
        {'id': f"P1{i+1}", 'host': 'localhost', 'port': base_port + i} 
        for i in range(5)
    ]
    exp3 = runner.run_experiment("processors_5", config, 60)
    exp3['parameter'] = 'num_processors_stage1'
    exp3['value'] = 5
    runner.save_results([exp3], "exp3_processors.json")
    
    # 5. Larger Queue Size
    print("\n" + "="*70)
    print("EXPERIMENT 4/5: LARGER QUEUE SIZE (2000)")
    print("="*70)
    config = copy.deepcopy(runner.base_config)
    config['queues']['Q1']['max_size'] = 2000
    exp4 = runner.run_experiment("queue_size_2000", config, 60)
    exp4['parameter'] = 'queue_size'
    exp4['value'] = 2000
    runner.save_results([exp4], "exp4_queue_size.json")
    
    # 6. Higher Failure Rate
    print("\n" + "="*70)
    print("EXPERIMENT 5/5: HIGHER FAILURE RATE (20%)")
    print("="*70)
    config = copy.deepcopy(runner.base_config)
    for proc_id in config['processors']:
        if config['processors'][proc_id].get('stage') == 2:
            config['processors'][proc_id]['failure_rate'] = 0.20
    exp5 = runner.run_experiment("failure_rate_20", config, 60)
    exp5['parameter'] = 'failure_rate'
    exp5['value'] = 0.20
    runner.save_results([exp5], "exp5_failure_rate.json")
    
    # Generate all visualizations
    print("\n" + "="*70)
    print("GENERATING VISUALIZATIONS")
    print("="*70)
    
    visualizer = ResultsVisualizer("experiment_results")
    
    # Load all results
    all_results = [baseline, exp1, exp2, exp3, exp4, exp5]
    
    # Create comparison charts
    import matplotlib.pyplot as plt
    
    # Chart 1: Success Rate Comparison
    fig, ax = plt.subplots(figsize=(10, 6))
    params = ['Baseline', 'High Rate', 'High Service', 'More CPUs', 'Big Queue', 'High Fail']
    success_rates = [r['success_rate'] for r in all_results]
    ax.bar(params, success_rates, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
    ax.set_ylabel('Success Rate (%)', fontsize=12)
    ax.set_title('Success Rate Across Different Configurations', fontsize=14, fontweight='bold')
    ax.set_ylim([0, 105])
    ax.grid(True, alpha=0.3, axis='y')
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(visualizer.output_dir / "comparison_success_rate.png", dpi=300, bbox_inches='tight')
    plt.close()
    print("Saved: comparison_success_rate.png")
    
    # Chart 2: Throughput Comparison
    fig, ax = plt.subplots(figsize=(10, 6))
    throughput = [r['total_received'] / r['elapsed_time'] for r in all_results]
    ax.bar(params, throughput, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
    ax.set_ylabel('Throughput (req/s)', fontsize=12)
    ax.set_title('Throughput Across Different Configurations', fontsize=14, fontweight='bold')
    ax.grid(True, alpha=0.3, axis='y')
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(visualizer.output_dir / "comparison_throughput.png", dpi=300, bbox_inches='tight')
    plt.close()
    print("Saved: comparison_throughput.png")
    
    # Chart 3: Multi-metric comparison
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('Performance Metrics Comparison', fontsize=16, fontweight='bold')
    
    # Success Rate
    axes[0, 0].bar(params, success_rates, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
    axes[0, 0].set_ylabel('Success Rate (%)', fontsize=11)
    axes[0, 0].set_title('Success Rate', fontsize=12)
    axes[0, 0].set_ylim([0, 105])
    axes[0, 0].grid(True, alpha=0.3, axis='y')
    axes[0, 0].tick_params(axis='x', rotation=45)
    
    # Throughput
    axes[0, 1].bar(params, throughput, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
    axes[0, 1].set_ylabel('Throughput (req/s)', fontsize=11)
    axes[0, 1].set_title('System Throughput', fontsize=12)
    axes[0, 1].grid(True, alpha=0.3, axis='y')
    axes[0, 1].tick_params(axis='x', rotation=45)
    
    # Total Processed
    processed = [r['total_processed'] for r in all_results]
    axes[1, 0].bar(params, processed, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
    axes[1, 0].set_ylabel('Requests Processed', fontsize=11)
    axes[1, 0].set_title('Total Processed', fontsize=12)
    axes[1, 0].grid(True, alpha=0.3, axis='y')
    axes[1, 0].tick_params(axis='x', rotation=45)
    
    # Failure Rate
    failure_rates = [r['failure_rate'] for r in all_results]
    axes[1, 1].bar(params, failure_rates, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
    axes[1, 1].set_ylabel('Failure Rate (%)', fontsize=11)
    axes[1, 1].set_title('Processing Failure Rate', fontsize=12)
    axes[1, 1].grid(True, alpha=0.3, axis='y')
    axes[1, 1].tick_params(axis='x', rotation=45)
    
    plt.tight_layout()
    plt.savefig(visualizer.output_dir / "comparison_all_metrics.png", dpi=300, bbox_inches='tight')
    plt.close()
    print("Saved: comparison_all_metrics.png")
    
    # Create summary table
    visualizer.create_summary_table([
        "baseline.json",
        "exp1_request_rate.json",
        "exp2_service_time.json",
        "exp3_processors.json",
        "exp4_queue_size.json",
        "exp5_failure_rate.json"
    ])
    
    print("\n" + "="*70)
    print("ALL EXPERIMENTS COMPLETED!")
    print("="*70)
    print(f"\nResults saved in: experiment_results/")
    print(f"Charts saved in: experiment_results/charts/")
    print("\nYou can now use these results for your paper.")


if __name__ == "__main__":
    main()
