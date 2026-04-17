"""
Quick test script to verify experiment framework works.
Runs just the baseline experiment (60s) to test the system.
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from experiments.experiment_runner import ExperimentRunner
from experiments.visualize_results import ResultsVisualizer


def main():
    """Run a quick baseline experiment to test the system."""
    
    print("="*70)
    print("QUICK BASELINE TEST (60 seconds)")
    print("="*70)
    print("\nThis will run the system with current configuration")
    print("and collect detailed performance metrics.")
    print("="*70)
    
    # Initialize experiment runner
    runner = ExperimentRunner("config.yaml", "experiment_results")
    
    # Run baseline
    print("\nRunning baseline experiment...")
    baseline = runner.run_baseline(duration=60)
    runner.save_results([baseline], "baseline.json")
    
    # Print summary
    print("\n" + "="*70)
    print("BASELINE RESULTS")
    print("="*70)
    print(f"Total Sent: {baseline['total_sent']}")
    print(f"Total Received: {baseline['total_received']}")
    print(f"Success Rate: {baseline['success_rate']:.2f}%")
    print(f"Total Processed: {baseline['total_processed']}")
    print(f"Total Failed: {baseline['total_failed']}")
    print(f"Failure Rate: {baseline['failure_rate']:.2f}%")
    print(f"Elapsed Time: {baseline['elapsed_time']:.2f}s")
    print(f"Throughput: {baseline['total_received']/baseline['elapsed_time']:.2f} req/s")
    print("="*70)
    
    print("\nResults saved to: experiment_results/baseline.json")
    print("\nYou can now run the full experiments with:")
    print("  .venv\\Scripts\\python.exe experiments\\run_all_experiments.py")


if __name__ == "__main__":
    main()
