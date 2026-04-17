#!/usr/bin/env python3
"""
Debug test to see what's happening with client-Q1 connection.
"""

import sys
import yaml
import logging

# Set up detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(name)-20s] %(levelname)-8s %(message)s',
    datefmt='%H:%M:%S'
)

from main import SystemOrchestrator

def create_test_config():
    """Create a minimal test configuration."""
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Very simple config: just 1 request per second for 5 seconds
    config['system']['simulation_duration'] = 15
    config['clients']['K1']['generation_duration'] = 5
    config['clients']['K1']['generation_rate'] = 1.0  # 1 req/sec
    config['clients']['K2']['generation_duration'] = 5
    config['clients']['K2']['generation_rate'] = 1.0
    
    with open('test_config_debug.yaml', 'w') as f:
        yaml.dump(config, f)
    
    print("Created debug test config (1 req/sec for 5s from each client)")
    return 'test_config_debug.yaml'

if __name__ == '__main__':
    config_file = create_test_config()
    
    print(f"\nStarting simulation with {config_file}...")
    print("=" * 60)
    sim = SystemOrchestrator(config_file)
    sim.start()
