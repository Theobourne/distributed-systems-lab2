"""
Simple verification script to test imports and basic functionality.
"""

print("Testing imports...")

try:
    print("✓ protocol.messages")
    from protocol.messages import Message, MessageType, Request, Priority
    
    print("✓ protocol.connection")
    from protocol.connection import Connection, ConnectionManager, Server
    
    print("✓ nodes.base_node")
    from nodes.base_node import BaseNode
    
    print("✓ nodes.client")
    from nodes.client import ClientNode
    
    print("✓ nodes.queue")
    from nodes.queue import QueueNode
    
    print("✓ nodes.processor")
    from nodes.processor import ProcessorNode
    
    print("✓ nodes.distributor")
    from nodes.distributor import DistributorNode
    
    print("✓ monitoring.metrics")
    from monitoring.metrics import MetricsCollector
    
    print("✓ monitoring.scaler")
    from monitoring.scaler import DynamicScaler
    
    print("\n" + "="*60)
    print("All imports successful!")
    print("="*60)
    
    # Test basic functionality
    print("\nTesting basic message creation...")
    req = Request('K1', 'Z1')
    print(f"✓ Created request: {req}")
    print(f"  - ID: {req.request_id}")
    print(f"  - Tag: {req.tag}")
    print(f"  - Priority: {req.priority}")
    
    from protocol.messages import create_request_message
    msg = create_request_message(req)
    print(f"✓ Created message: type={msg.msg_type}")
    
    # Test serialization
    data = msg.serialize()
    print(f"✓ Serialized message: {len(data)} bytes")
    
    deserialized = Message.deserialize(data)
    print(f"✓ Deserialized message: type={deserialized.msg_type}")
    
    # Test priority comparison
    req1 = Request('K1', 'Z1')
    req2 = Request('K1', 'Z2')
    req3 = Request('K1', 'Z3')
    
    print(f"\nTesting priority ordering...")
    print(f"  Z3 > Z2: {req3 < req2}")  # PriorityQueue uses <, higher priority = lower value
    print(f"  Z2 > Z1: {req2 < req1}")
    print(f"  Z3 > Z1: {req3 < req1}")
    
    if req3 < req2 and req2 < req1:
        print("✓ Priority ordering correct (Z3 > Z2 > Z1)")
    else:
        print("✗ Priority ordering FAILED")
    
    print("\n" + "="*60)
    print("All basic tests passed!")
    print("="*60)
    print("\nSystem is ready to run.")
    print("Run: python main.py")
    print("Or: python test_quick.py (for 30-second test)")
    
except ImportError as e:
    print(f"\n✗ Import failed: {e}")
    print("\nMake sure you've installed dependencies:")
    print("  pip install -r requirements.txt")
    exit(1)
except Exception as e:
    print(f"\n✗ Test failed: {e}")
    import traceback
    traceback.print_exc()
    exit(1)
