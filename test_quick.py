"""
Quick test script for the distributed system.
Runs a 30-second simulation with reduced load.
"""

import yaml
import sys

# Modify config for quick test
config = {
    'system': {
        'monitoring_interval': 3,
        'log_level': 'INFO',
        'simulation_duration': 30  # 30 seconds
    },
    'clients': {
        'K1': {
            'port': 6001,
            'tags': ['Z1', 'Z2'],
            'generation_rate': 3,  # Reduced from 5
            'generation_duration': 25
        },
        'K2': {
            'port': 6002,
            'tags': ['Z2', 'Z3'],
            'generation_rate': 3,  # Reduced from 5
            'generation_duration': 25
        }
    },
    'queues': {
        'Q1': {
            'port': 5001,
            'type': 'priority',
            'reliable': True,
            'max_size': 1000
        },
        'Q21': {
            'port': 5021,
            'type': 'priority',
            'reliable': False,
            'max_size': 500
        },
        'Q22': {
            'port': 5022,
            'type': 'priority',
            'reliable': False,
            'max_size': 500
        },
        'Q23': {
            'port': 5023,
            'type': 'priority',
            'reliable': False,
            'max_size': 500
        }
    },
    'processors': {
        'P11': {
            'port': 5011,
            'stage': 1,
            'tags': ['Z1'],
            'processing_time': {
                'distribution': 'exponential',
                'lambda': 2.0
            },
            'initial_count': 1
        },
        'P12': {
            'port': 5012,
            'stage': 1,
            'tags': ['Z2'],
            'processing_time': {
                'distribution': 'normal',
                'mean': 0.5,
                'std': 0.1
            },
            'initial_count': 1
        },
        'P13': {
            'port': 5013,
            'stage': 1,
            'tags': ['Z1', 'Z2', 'Z3'],
            'processing_time': {
                'distribution': 'uniform',
                'min': 0.2,
                'max': 0.8
            },
            'initial_count': 1
        },
        'P21': {
            'port': 5031,
            'stage': 2,
            'tags': ['Z1', 'Z2', 'Z3'],
            'failure_rate': 0.05,
            'processing_time': {
                'distribution': 'fixed',
                'value': 0.3
            },
            'initial_count': 1
        },
        'P22': {
            'port': 5032,
            'stage': 2,
            'tags': ['Z1', 'Z2', 'Z3'],
            'failure_rate': 0.05,
            'processing_time': {
                'distribution': 'fixed',
                'value': 0.3
            },
            'initial_count': 1
        },
        'P23': {
            'port': 5033,
            'stage': 2,
            'tags': ['Z1', 'Z2', 'Z3'],
            'failure_rate': 0.05,
            'processing_time': {
                'distribution': 'fixed',
                'value': 0.3
            },
            'initial_count': 1
        }
    },
    'distributor': {
        'port': 5100,
        'strategy': 'round_robin'
    },
    'dynamic_scaling': {
        'enabled': True,
        'thresholds': {
            'Z1': 2.0,
            'Z2': 1.5,
            'Z3': 1.0
        },
        'monitoring_window': 50,
        'cooldown': 10,
        'max_processors_per_type': 3  # Reduced for test
    },
    'connections': {
        'K1': ['Q1'],
        'K2': ['Q1'],
        'Q1': ['P11', 'P12', 'P13'],
        'P11': ['D'],
        'P12': ['D'],
        'P13': ['D'],
        'D': ['Q21', 'Q22', 'Q23'],
        'Q21': ['P21'],
        'Q22': ['P22'],
        'Q23': ['P23'],
        'P21': ['K1', 'K2'],
        'P22': ['K1', 'K2'],
        'P23': ['K1', 'K2']
    }
}

# Save test config
with open('test_config.yaml', 'w') as f:
    yaml.dump(config, f, default_flow_style=False)

print("Created test_config.yaml")
print("\nRunning 30-second test simulation...")
print("="*60)

# Import and run
from main import SystemOrchestrator

try:
    orchestrator = SystemOrchestrator('test_config.yaml')
    orchestrator.build_system()
    orchestrator.start()
except KeyboardInterrupt:
    print("\nTest interrupted by user")
except Exception as e:
    print(f"\nTest failed with error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
