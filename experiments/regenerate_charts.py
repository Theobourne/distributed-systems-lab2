"""
Regenerate charts from existing experiment data (fix for missing summary metrics).
"""

import json
import matplotlib.pyplot as plt
from pathlib import Path

# Load all experiment results
results_dir = Path("experiment_results")
files = [
    "baseline.json",
    "exp1_request_rate.json",
    "exp2_service_time.json",
    "exp3_processors.json",
    "exp4_queue_size.json",
    "exp5_failure_rate.json"
]

all_results = []
for filename in files:
    with open(results_dir / filename, 'r') as f:
        data = json.load(f)[0]  # Get first element since it's wrapped in array
        
        # Calculate summary metrics from client stats
        total_sent = sum(client['sent'] for client in data['clients'].values())
        total_received = sum(client['received'] for client in data['clients'].values())
        total_processed = sum(proc['total_processed'] for proc in data['processors'].values())
        total_failed = sum(proc['total_failed'] for proc in data['processors'].values())
        
        summary = {
            'name': filename.replace('.json', ''),
            'total_sent': total_sent,
            'total_received': total_received,
            'success_rate': (total_received / total_sent * 100) if total_sent > 0 else 0,
            'total_processed': total_processed,
            'total_failed': total_failed,
            'failure_rate': (total_failed / total_processed * 100) if total_processed > 0 else 0,
            'elapsed_time': data['elapsed_time']
        }
        all_results.append(summary)

# Print summary
print("\nExperiment Results Summary:")
print("="*80)
for r in all_results:
    throughput = r['total_received'] / r['elapsed_time']
    print(f"{r['name']:25} | Sent: {r['total_sent']:4} | Recv: {r['total_received']:4} | " +
          f"Success: {r['success_rate']:5.1f}% | Throughput: {throughput:5.2f} req/s")
print("="*80)

# Create output directory
charts_dir = results_dir / "charts"
charts_dir.mkdir(exist_ok=True)

# Chart parameters
params = ['Baseline', 'High Rate', 'High Service', 'More CPUs', 'Big Queue', 'High Fail']
success_rates = [r['success_rate'] for r in all_results]
throughput = [r['total_received'] / r['elapsed_time'] for r in all_results]
processed = [r['total_processed'] for r in all_results]
failure_rates = [r['failure_rate'] for r in all_results]

# Chart 1: Success Rate Comparison
fig, ax = plt.subplots(figsize=(10, 6))
bars = ax.bar(params, success_rates, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
ax.set_ylabel('Success Rate (%)', fontsize=12)
ax.set_title('Success Rate Across Different Configurations', fontsize=14, fontweight='bold')
ax.set_ylim([0, 105])
ax.grid(True, alpha=0.3, axis='y')
# Add value labels on bars
for bar, val in zip(bars, success_rates):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{val:.1f}%', ha='center', va='bottom', fontsize=10)
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig(charts_dir / "comparison_success_rate.png", dpi=300, bbox_inches='tight')
plt.close()
print("\nSaved: comparison_success_rate.png")

# Chart 2: Throughput Comparison
fig, ax = plt.subplots(figsize=(10, 6))
bars = ax.bar(params, throughput, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
ax.set_ylabel('Throughput (req/s)', fontsize=12)
ax.set_title('Throughput Across Different Configurations', fontsize=14, fontweight='bold')
ax.grid(True, alpha=0.3, axis='y')
# Add value labels
for bar, val in zip(bars, throughput):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{val:.2f}', ha='center', va='bottom', fontsize=10)
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig(charts_dir / "comparison_throughput.png", dpi=300, bbox_inches='tight')
plt.close()
print("Saved: comparison_throughput.png")

# Chart 3: Multi-metric comparison
fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle('Performance Metrics Comparison', fontsize=16, fontweight='bold')

# Success Rate
bars = axes[0, 0].bar(params, success_rates, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
axes[0, 0].set_ylabel('Success Rate (%)', fontsize=11)
axes[0, 0].set_title('Success Rate', fontsize=12)
axes[0, 0].set_ylim([0, 105])
axes[0, 0].grid(True, alpha=0.3, axis='y')
for bar, val in zip(bars, success_rates):
    height = bar.get_height()
    axes[0, 0].text(bar.get_x() + bar.get_width()/2., height,
                    f'{val:.1f}%', ha='center', va='bottom', fontsize=8)
axes[0, 0].tick_params(axis='x', rotation=45)

# Throughput
bars = axes[0, 1].bar(params, throughput, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
axes[0, 1].set_ylabel('Throughput (req/s)', fontsize=11)
axes[0, 1].set_title('System Throughput', fontsize=12)
axes[0, 1].grid(True, alpha=0.3, axis='y')
for bar, val in zip(bars, throughput):
    height = bar.get_height()
    axes[0, 1].text(bar.get_x() + bar.get_width()/2., height,
                    f'{val:.1f}', ha='center', va='bottom', fontsize=8)
axes[0, 1].tick_params(axis='x', rotation=45)

# Total Processed
bars = axes[1, 0].bar(params, processed, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
axes[1, 0].set_ylabel('Requests Processed', fontsize=11)
axes[1, 0].set_title('Total Processed', fontsize=12)
axes[1, 0].grid(True, alpha=0.3, axis='y')
for bar, val in zip(bars, processed):
    height = bar.get_height()
    axes[1, 0].text(bar.get_x() + bar.get_width()/2., height,
                    f'{int(val)}', ha='center', va='bottom', fontsize=8)
axes[1, 0].tick_params(axis='x', rotation=45)

# Failure Rate
bars = axes[1, 1].bar(params, failure_rates, color=['green', 'blue', 'red', 'purple', 'orange', 'brown'])
axes[1, 1].set_ylabel('Failure Rate (%)', fontsize=11)
axes[1, 1].set_title('Processing Failure Rate', fontsize=12)
axes[1, 1].grid(True, alpha=0.3, axis='y')
for bar, val in zip(bars, failure_rates):
    height = bar.get_height()
    axes[1, 1].text(bar.get_x() + bar.get_width()/2., height,
                    f'{val:.1f}%', ha='center', va='bottom', fontsize=8)
axes[1, 1].tick_params(axis='x', rotation=45)

plt.tight_layout()
plt.savefig(charts_dir / "comparison_all_metrics.png", dpi=300, bbox_inches='tight')
plt.close()
print("Saved: comparison_all_metrics.png")

# Create CSV summary
import csv
csv_path = charts_dir / "experiment_summary.csv"
with open(csv_path, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Experiment', 'Sent', 'Received', 'Success Rate (%)', 'Throughput (req/s)', 
                     'Total Processed', 'Failure Rate (%)', 'Duration (s)'])
    for r in all_results:
        writer.writerow([
            r['name'],
            r['total_sent'],
            r['total_received'],
            f"{r['success_rate']:.2f}",
            f"{r['total_received'] / r['elapsed_time']:.2f}",
            r['total_processed'],
            f"{r['failure_rate']:.2f}",
            f"{r['elapsed_time']:.1f}"
        ])
print(f"Saved: experiment_summary.csv")

print("\nAll charts regenerated successfully!")
