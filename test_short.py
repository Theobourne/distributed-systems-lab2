"""
Quick test to verify requests are being generated and processed.
Runs for 20 seconds.
"""

import sys
import os

# Modify config for very short test
import yaml

with open('config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# Short test configuration
config['system']['simulation_duration'] = 20
config['system']['monitoring_interval'] = 3
config['clients']['K1']['generation_duration'] = 15
config['clients']['K2']['generation_duration'] = 15
config['clients']['K1']['generation_rate'] = 2  # Lower rate for testing
config['clients']['K2']['generation_rate'] = 2

# Save as test config
with open('test_short.yaml', 'w') as f:
    yaml.dump(config, f)

print("="*60)
print("QUICK TEST - 20 seconds")
print("="*60)
print("Generating requests at 2/second per client")
print("Watch for: Sent > 0, Received > 0")
print("="*60)

# Import and run
from main import SystemOrchestrator

try:
    orchestrator = SystemOrchestrator('test_short.yaml')
    orchestrator.build_system()
    orchestrator.start()
except KeyboardInterrupt:
    print("\nTest interrupted")
except Exception as e:
    print(f"\nTest failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
