"""
Visualization module for experiment results.
Generates charts showing parameter dependencies.
"""

import json
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from typing import List, Dict, Any


class ResultsVisualizer:
    """Creates charts from experiment data."""
    
    def __init__(self, results_dir: str = "experiment_results"):
        self.results_dir = Path(results_dir)
        self.output_dir = self.results_dir / "charts"
        self.output_dir.mkdir(exist_ok=True)
    
    def load_results(self, filename: str) -> List[Dict[str, Any]]:
        """Load experiment results from JSON."""
        with open(self.results_dir / filename, 'r') as f:
            return json.load(f)
    
    def plot_parameter_vs_metric(self, results: List[Dict], 
                                 parameter_name: str,
                                 metric_path: List[str],
                                 ylabel: str,
                                 title: str,
                                 filename: str):
        """Plot a parameter variation against a metric."""
        # Extract data
        x_values = [r['value'] for r in results]
        
        # Navigate nested metric structure
        y_values = []
        for r in results:
            value = r
            for key in metric_path:
                value = value[key]
            y_values.append(value)
        
        # Create plot
        plt.figure(figsize=(10, 6))
        plt.plot(x_values, y_values, 'bo-', linewidth=2, markersize=8)
        plt.xlabel(parameter_name, fontsize=12)
        plt.ylabel(ylabel, fontsize=12)
        plt.title(title, fontsize=14, fontweight='bold')
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        
        # Save
        output_path = self.output_dir / filename
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved chart: {output_path}")
    
    def plot_request_rate_analysis(self, results: List[Dict]):
        """Plot comprehensive request rate analysis."""
        x = [r['value'] for r in results]
        
        # Create subplots
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Request Rate Impact Analysis', fontsize=16, fontweight='bold')
        
        # Success Rate
        success_rates = [r['success_rate'] for r in results]
        axes[0, 0].plot(x, success_rates, 'go-', linewidth=2, markersize=8)
        axes[0, 0].set_xlabel('Request Rate (req/s)', fontsize=11)
        axes[0, 0].set_ylabel('Success Rate (%)', fontsize=11)
        axes[0, 0].set_title('System Success Rate', fontsize=12)
        axes[0, 0].grid(True, alpha=0.3)
        axes[0, 0].set_ylim([0, 105])
        
        # Throughput
        throughput = [r['total_received'] / r['elapsed_time'] for r in results]
        axes[0, 1].plot(x, throughput, 'bo-', linewidth=2, markersize=8)
        axes[0, 1].set_xlabel('Request Rate (req/s)', fontsize=11)
        axes[0, 1].set_ylabel('Throughput (req/s)', fontsize=11)
        axes[0, 1].set_title('System Throughput', fontsize=12)
        axes[0, 1].grid(True, alpha=0.3)
        
        # Average Waiting Time in Q1
        waiting_times = []
        for r in results:
            q1_stats = r['queues'].get('Q1', {})
            by_tag = q1_stats.get('by_tag', {})
            all_times = []
            for tag_data in by_tag.values():
                all_times.extend(tag_data.get('waiting_times', []))
            avg_wait = np.mean(all_times) if all_times else 0
            waiting_times.append(avg_wait)
        
        axes[1, 0].plot(x, waiting_times, 'ro-', linewidth=2, markersize=8)
        axes[1, 0].set_xlabel('Request Rate (req/s)', fontsize=11)
        axes[1, 0].set_ylabel('Avg Waiting Time (s)', fontsize=11)
        axes[1, 0].set_title('Queue Waiting Time (Q1)', fontsize=12)
        axes[1, 0].grid(True, alpha=0.3)
        
        # Queue Length
        queue_lengths = [r['queues']['Q1']['queue_length'] for r in results]
        axes[1, 1].plot(x, queue_lengths, 'mo-', linewidth=2, markersize=8)
        axes[1, 1].set_xlabel('Request Rate (req/s)', fontsize=11)
        axes[1, 1].set_ylabel('Queue Length', fontsize=11)
        axes[1, 1].set_title('Queue Size at End (Q1)', fontsize=12)
        axes[1, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        output_path = self.output_dir / "request_rate_analysis.png"
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved chart: {output_path}")
    
    def plot_service_time_analysis(self, results: List[Dict]):
        """Plot service time impact analysis."""
        x = [r['value'] for r in results]
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Service Time Impact Analysis', fontsize=16, fontweight='bold')
        
        # Success Rate
        success_rates = [r['success_rate'] for r in results]
        axes[0, 0].plot(x, success_rates, 'go-', linewidth=2, markersize=8)
        axes[0, 0].set_xlabel('Mean Service Time (s)', fontsize=11)
        axes[0, 0].set_ylabel('Success Rate (%)', fontsize=11)
        axes[0, 0].set_title('System Success Rate', fontsize=12)
        axes[0, 0].grid(True, alpha=0.3)
        axes[0, 0].set_ylim([0, 105])
        
        # Throughput
        throughput = [r['total_received'] / r['elapsed_time'] for r in results]
        axes[0, 1].plot(x, throughput, 'bo-', linewidth=2, markersize=8)
        axes[0, 1].set_xlabel('Mean Service Time (s)', fontsize=11)
        axes[0, 1].set_ylabel('Throughput (req/s)', fontsize=11)
        axes[0, 1].set_title('System Throughput', fontsize=12)
        axes[0, 1].grid(True, alpha=0.3)
        
        # Total Processed
        processed = [r['total_processed'] for r in results]
        axes[1, 0].plot(x, processed, 'ro-', linewidth=2, markersize=8)
        axes[1, 0].set_xlabel('Mean Service Time (s)', fontsize=11)
        axes[1, 0].set_ylabel('Total Requests Processed', fontsize=11)
        axes[1, 0].set_title('Processing Volume', fontsize=12)
        axes[1, 0].grid(True, alpha=0.3)
        
        # Average Response Time
        response_times = []
        for r in results:
            total_time = 0
            count = 0
            for client_data in r['clients'].values():
                times = client_data.get('response_times', [])
                total_time += sum(times)
                count += len(times)
            avg_response = total_time / count if count > 0 else 0
            response_times.append(avg_response)
        
        axes[1, 1].plot(x, response_times, 'mo-', linewidth=2, markersize=8)
        axes[1, 1].set_xlabel('Mean Service Time (s)', fontsize=11)
        axes[1, 1].set_ylabel('Avg Response Time (s)', fontsize=11)
        axes[1, 1].set_title('End-to-End Response Time', fontsize=12)
        axes[1, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        output_path = self.output_dir / "service_time_analysis.png"
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved chart: {output_path}")
    
    def plot_scalability_analysis(self, results: List[Dict], parameter: str):
        """Plot processor scalability analysis."""
        x = [r['value'] for r in results]
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        title = f'Processor Scalability Analysis ({parameter})'
        fig.suptitle(title, fontsize=16, fontweight='bold')
        
        # Throughput
        throughput = [r['total_received'] / r['elapsed_time'] for r in results]
        axes[0, 0].plot(x, throughput, 'bo-', linewidth=2, markersize=8)
        axes[0, 0].set_xlabel('Number of Processors', fontsize=11)
        axes[0, 0].set_ylabel('Throughput (req/s)', fontsize=11)
        axes[0, 0].set_title('System Throughput', fontsize=12)
        axes[0, 0].grid(True, alpha=0.3)
        
        # Success Rate
        success_rates = [r['success_rate'] for r in results]
        axes[0, 1].plot(x, success_rates, 'go-', linewidth=2, markersize=8)
        axes[0, 1].set_xlabel('Number of Processors', fontsize=11)
        axes[0, 1].set_ylabel('Success Rate (%)', fontsize=11)
        axes[0, 1].set_title('System Success Rate', fontsize=12)
        axes[0, 1].grid(True, alpha=0.3)
        axes[0, 1].set_ylim([0, 105])
        
        # Utilization per processor
        utilization = [r['total_processed'] / r['value'] for r in results]
        axes[1, 0].plot(x, utilization, 'ro-', linewidth=2, markersize=8)
        axes[1, 0].set_xlabel('Number of Processors', fontsize=11)
        axes[1, 0].set_ylabel('Requests per Processor', fontsize=11)
        axes[1, 0].set_title('Processor Utilization', fontsize=12)
        axes[1, 0].grid(True, alpha=0.3)
        
        # Speedup
        baseline_throughput = throughput[0] if throughput else 1
        speedup = [t / baseline_throughput for t in throughput]
        ideal = [i / x[0] for i in x]
        axes[1, 1].plot(x, speedup, 'mo-', linewidth=2, markersize=8, label='Actual')
        axes[1, 1].plot(x, ideal, 'k--', linewidth=1.5, alpha=0.6, label='Ideal')
        axes[1, 1].set_xlabel('Number of Processors', fontsize=11)
        axes[1, 1].set_ylabel('Speedup', fontsize=11)
        axes[1, 1].set_title('Scalability Speedup', fontsize=12)
        axes[1, 1].grid(True, alpha=0.3)
        axes[1, 1].legend()
        
        plt.tight_layout()
        output_path = self.output_dir / f"{parameter}_analysis.png"
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved chart: {output_path}")
    
    def create_summary_table(self, results_files: List[str]):
        """Create a summary table of all experiments."""
        summary_data = []
        
        for filename in results_files:
            results = self.load_results(filename)
            for r in results:
                param = r.get('parameter', 'baseline')
                value = r.get('value', 'N/A')
                summary_data.append({
                    'Parameter': param,
                    'Value': value,
                    'Success Rate (%)': f"{r['success_rate']:.1f}",
                    'Throughput (req/s)': f"{r['total_received'] / r['elapsed_time']:.2f}",
                    'Total Sent': r['total_sent'],
                    'Total Received': r['total_received'],
                    'Failure Rate (%)': f"{r['failure_rate']:.1f}"
                })
        
        # Save as CSV
        import csv
        output_path = self.output_dir / "experiment_summary.csv"
        if summary_data:
            with open(output_path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=summary_data[0].keys())
                writer.writeheader()
                writer.writerows(summary_data)
            print(f"Saved summary table: {output_path}")


if __name__ == "__main__":
    visualizer = ResultsVisualizer("experiment_results")
    
    # Example: visualize request rate results
    try:
        results = visualizer.load_results("request_rate_results.json")
        visualizer.plot_request_rate_analysis(results)
    except FileNotFoundError:
        print("No results found. Run experiments first.")
