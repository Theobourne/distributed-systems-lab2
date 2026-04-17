#!/usr/bin/env python3
"""
Test script for 100 requests.
Generates 5 req/sec from each client for 10 seconds = 100 total requests.
"""

import sys
import yaml
from main import SystemOrchestrator

def create_test_config():
    """Create a test configuration for 100 requests."""
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Adjust for 100 requests total
    config['system']['simulation_duration'] = 30  # 30 seconds total
    config['clients']['K1']['generation_duration'] = 10  # Generate for 10s
    config['clients']['K1']['generation_rate'] = 5.0  # 5 req/sec = 50 requests
    config['clients']['K2']['generation_duration'] = 10
    config['clients']['K2']['generation_rate'] = 5.0  # 5 req/sec = 50 requests
    
    # Save test config
    with open('test_config_100.yaml', 'w') as f:
        yaml.dump(config, f)
    
    print("Created test config for 100 requests (50 from each client)")
    return 'test_config_100.yaml'

if __name__ == '__main__':
    config_file = create_test_config()
    
    print(f"\nStarting simulation with {config_file}...")
    sim = SystemOrchestrator(config_file)
    sim.start()
