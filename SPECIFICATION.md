# Distributed System Formal Specification

## 1. System Overview

A distributed priority-based request processing system with dynamic scaling capabilities. The system processes requests with different priority levels (Z1, Z2, Z3) through a two-stage processing pipeline with automatic load management.

## 2. Node Types

### 2.1 Client Node (K)
**Purpose**: Generate requests and receive processed results

**Responsibilities**:
- Generate requests with specific tags (Z1, Z2, Z3)
- Send requests to the entry queue (Q1)
- Receive processed results from second-stage processors
- Track sent vs. received request counts
- Detect lost requests (failures)

**Communication**:
- Outbound: Connects to Q1 to send requests
- Inbound: Listens for results from P2x processors

### 2.2 Queue Node (Q)
**Purpose**: Buffer and order requests before processing

**Types**:
1. **FIFO Queue**: First-In-First-Out ordering
2. **LIFO Queue**: Last-In-First-Out ordering
3. **Priority Queue**: Orders by priority (Z3 > Z2 > Z1), then by arrival time

**Responsibilities**:
- Accept incoming requests
- Store requests in appropriate order
- Dispatch requests to connected processors
- Implement reliable delivery (optional): Only remove request after acknowledgment
- Track queue length and waiting times per request type

**Communication**:
- Inbound: Accept connections from clients or processors
- Outbound: Connect to processors to send requests

### 2.3 Processor Node (P)
**Purpose**: Process requests with simulated work time

**Types**:
- **First Stage Processors (P1x)**: P11, P12, P13
  - P11: Handles Z1
  - P12: Handles Z2
  - P13: Handles Z1, Z2, Z3 (all tags)
- **Second Stage Processors (P2x)**: P21, P22, P23
  - Process all request types
  - Subject to failures

**Processing Time Distributions**:
1. Fixed time
2. Uniform distribution: U(min, max)
3. Exponential distribution: Exp(λ)
4. Normal distribution: N(μ, σ)

**Responsibilities**:
- Pull requests from connected queue
- Simulate processing with specified time distribution
- Send processed request to next stage
- May fail randomly (P2x nodes)

**Communication**:
- Inbound: Accept requests from queues
- Outbound: 
  - P1x → Send to Distributor (D)
  - P2x → Send to original Client

### 2.4 Distributor Node (D)
**Purpose**: Route requests from first stage to second stage queues

**Responsibilities**:
- Receive requests from P1x processors
- Distribute requests to Q2x queues (Q21, Q22, Q23)
- Implement load balancing strategy (round-robin, least-loaded, etc.)
- High-performance operation (minimal latency)

**Communication**:
- Inbound: Accept connections from P1x processors
- Outbound: Connect to Q2x queues

## 3. Request Structure

### Request Message Format
```
{
  "request_id": "UUID",           // Unique identifier
  "tag": "Z1|Z2|Z3",              // Priority tag
  "client_id": "K1|K2",           // Originating client
  "timestamp": "ISO8601",         // Creation time
  "stage": "Q1|P1|D|Q2|P2",       // Current processing stage
  "hop_timestamps": {             // Tracking timestamps
    "created": timestamp,
    "q1_entry": timestamp,
    "p1_start": timestamp,
    "p1_end": timestamp,
    "d_received": timestamp,
    "q2_entry": timestamp,
    "p2_start": timestamp,
    "p2_end": timestamp
  },
  "payload": {}                   // Optional data
}
```

### Message Types
1. **REQUEST**: Client → Q1
2. **PROCESS**: Queue → Processor
3. **FORWARD**: P1x → D, D → Q2x
4. **RESULT**: P2x → Client
5. **ACK**: Acknowledge receipt (for reliable delivery)
6. **HEARTBEAT**: Node health check
7. **METRICS**: Performance statistics
8. **SCALE_EVENT**: Dynamic scaling notification

## 4. Priority System

**Priority Ordering**: Z3 > Z2 > Z1

**Rules**:
1. Queues must respect priority when dispatching
2. If multiple requests have same priority, use FIFO
3. P13 can handle all request types but should balance with specialized processors
4. First-stage routing is cyclic for load balancing among capable processors

**First Stage Routing Rules**:
- Z1 requests → P11 or P13 (alternate cyclically)
- Z2 requests → P12 or P13 (alternate cyclically)
- Z3 requests → P13 only

## 5. Communication Protocol

### 5.1 TCP/IP Socket Protocol

**Message Frame Structure**:
```
+----------------+------------------+------------------+
| Message Length | Message Type     | JSON Payload     |
| (4 bytes)      | (1 byte)         | (variable)       |
+----------------+------------------+------------------+
```

**Message Length**: 32-bit unsigned integer, network byte order (big-endian)
**Message Type**: 1-byte identifier (0x01-0xFF)
**Payload**: UTF-8 encoded JSON

### 5.2 Connection Management

**Client-Server Model**: Each node acts as both client and server
- **Server Mode**: Listen on assigned port for incoming connections
- **Client Mode**: Connect to other nodes' server ports

**Connection Lifecycle**:
1. Establish TCP connection
2. Send HELLO message with node identity
3. Exchange messages
4. Send GOODBYE on graceful shutdown
5. Close connection

**Error Handling**:
- Retry connection on failure (exponential backoff)
- Timeout on unresponsive nodes
- Detect and report failed nodes

## 6. Failure Model

### 6.1 P2x Processor Failures
- P2x nodes may fail at any time
- Requests being processed are lost
- Clients detect failures by timeout or missing requests
- Failed requests count toward failure metrics

### 6.2 Failure Detection
- Heartbeat mechanism (optional)
- Timeout on request completion
- Client tracks sent vs. received counts

### 6.3 Reliability Mode
**Queue Reliable Delivery**:
- Request remains in queue until ACK received from processor
- If processor fails, request can be reassigned
- Trade-off: Higher reliability, lower throughput

## 7. Dynamic Scaling System

### 7.1 Monitoring
**Metrics Per Request Type** (Z1, Z2, Z3):
- Average waiting time in Q1
- Average waiting time in Q2x
- Total processing time
- Queue lengths
- Throughput (requests/second)

### 7.2 Scaling Triggers
**Condition**: If average waiting time for request type `Zi` exceeds threshold `T`:
```
avg_waiting_time(Zi) > T
```

**Action**: Spawn additional processing unit
- For Z1: Add new P11 or P13
- For Z2: Add new P12 or P13
- For Z3: Add new P13

### 7.3 Scaling Algorithm
```
Every monitoring_interval:
  For each request_type in [Z1, Z2, Z3]:
    waiting_times = get_waiting_times(request_type, last_N_requests)
    avg_wait = calculate_average(waiting_times)
    
    if avg_wait > threshold[request_type]:
      new_processor = spawn_processor(request_type)
      register_with_queue(new_processor)
      log_scaling_event(request_type, avg_wait, new_processor)
```

### 7.4 Scale-Down (Optional)
- If waiting times remain low, remove processors
- Graceful shutdown: finish current requests before stopping

## 8. Configuration Parameters

```yaml
system:
  monitoring_interval: 5  # seconds
  
clients:
  K1:
    tags: [Z1, Z2]
    generation_rate: 10  # requests/second
  K2:
    tags: [Z2, Z3]
    generation_rate: 10  # requests/second

queues:
  Q1:
    type: "priority"  # fifo, lifo, priority
    reliable: true
    max_size: 1000
  Q21:
    type: "priority"
  Q22:
    type: "priority"
  Q23:
    type: "priority"

processors:
  P11:
    tags: [Z1]
    processing_time:
      distribution: "exponential"
      lambda: 0.1
  P12:
    tags: [Z2]
    processing_time:
      distribution: "normal"
      mean: 0.5
      std: 0.1
  P13:
    tags: [Z1, Z2, Z3]
    processing_time:
      distribution: "uniform"
      min: 0.2
      max: 0.8
  P21:
    failure_rate: 0.05  # 5% chance of failure
    processing_time:
      distribution: "fixed"
      value: 0.3
  P22:
    failure_rate: 0.05
    processing_time:
      distribution: "fixed"
      value: 0.3
  P23:
    failure_rate: 0.05
    processing_time:
      distribution: "fixed"
      value: 0.3

dynamic_scaling:
  enabled: true
  thresholds:
    Z1: 2.0  # seconds
    Z2: 1.5
    Z3: 1.0
  monitoring_window: 100  # number of requests to average
```

## 9. Network Topology

```
K1 ─────┐
        ├──→ Q1 ─┬→ P11 ──┐
K2 ─────┘         ├→ P12 ──┼──→ D ─┬→ Q21 ──→ P21 ──┐
                  └→ P13 ──┘       ├→ Q22 ──→ P22 ──┼──→ K1
                                   └→ Q23 ──→ P23 ──┘    K2
```

**Port Assignment**:
- Q1: 5001
- P11: 5011
- P12: 5012
- P13: 5013
- D: 5100
- Q21: 5021
- Q22: 5022
- Q23: 5023
- P21: 5031
- P22: 5032
- P23: 5033
- K1: 6001
- K2: 6002

## 10. Implementation Requirements

### 10.1 Language and Libraries
- Python 3.8+ recommended
- Standard library `socket` for TCP/IP
- `threading` or `asyncio` for concurrent connections
- `json` for message serialization
- `queue` module for internal buffering
- `numpy` for statistical distributions

### 10.2 Code Structure
```
project/
├── config.yaml           # System configuration
├── nodes/
│   ├── base_node.py      # Abstract base class
│   ├── client.py         # Client implementation
│   ├── queue.py          # Queue implementations
│   ├── processor.py      # Processor implementations
│   └── distributor.py    # Distributor implementation
├── protocol/
│   ├── messages.py       # Message definitions
│   └── connection.py     # TCP connection handling
├── monitoring/
│   ├── metrics.py        # Metrics collection
│   └── scaler.py         # Dynamic scaling logic
└── main.py               # System orchestrator
```

## 11. Testing and Validation

### 11.1 Test Scenarios
1. **Basic Flow**: Send requests, verify all stages complete
2. **Priority Test**: Send Z1, Z2, Z3 simultaneously, verify Z3 processed first
3. **Failure Test**: Kill P2x nodes, verify client detects failures
4. **Scaling Test**: Overload system, verify new processors spawn
5. **Load Balancing**: Verify cyclic distribution to P1x processors

### 11.2 Success Criteria
- All requests processed or marked as failed
- Priority ordering maintained
- Dynamic scaling triggers correctly
- System remains stable under load
- No deadlocks or resource leaks

## 12. Grading Alignment

| Component | Points | Implementation |
|-----------|--------|----------------|
| Formal Specification | 2 | This document |
| Simulation Model | 6 | Full TCP/IP implementation with all nodes |
| Dynamic Elements | 2 | Auto-scaling based on waiting times |
| **Total** | **10** | |
