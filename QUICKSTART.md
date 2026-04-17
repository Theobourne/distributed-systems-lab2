# Quick Start Guide

## Installation (30 seconds)

```bash
# 1. Navigate to project directory
cd Lab2ndAttempt

# 2. Install dependencies
pip install -r requirements.txt
```

That's it! The system is ready to run.

## Verify Installation (10 seconds)

```bash
python verify.py
```

**Expected output:**
```
✓ All imports successful!
✓ All basic tests passed!
✓ Priority ordering correct (Z3 > Z2 > Z1)
System is ready to run.
```

## Run the System

### Option 1: Quick Test (30 seconds)
```bash
python test_quick.py
```
- Runs for 30 seconds
- Lower request rate
- Perfect for quick verification

### Option 2: Full Simulation (5 minutes)
```bash
python main.py
```
- Runs for 300 seconds (5 minutes) by default
- Full load testing
- Demonstrates dynamic scaling

### Option 3: Custom Configuration
1. Edit `config.yaml`:
   ```yaml
   system:
     simulation_duration: 60  # Run for 60 seconds
   clients:
     K1:
       generation_rate: 10  # 10 requests/second
   dynamic_scaling:
     thresholds:
       Z3: 0.5  # More aggressive scaling
   ```
2. Run: `python main.py`

## What to Look For

### System Metrics (every 10 seconds)
```
============================================================
SYSTEM METRICS (Uptime: 10.5s)
============================================================

Clients:
  Sent: 100
  Received: 85
  Lost: 5
  Success Rate: 85.0%

Processors:
  Processed: 90
  Failed: 5
  Failure Rate: 5.3%

Waiting Times by Tag:
  Q1:
    Z1: 0.523s
    Z2: 1.234s
    Z3: 2.150s  ← Will trigger scaling!
```

### Dynamic Scaling Events
```
SCALING TRIGGERED: Z3 waiting time 2.150s > 1.000s
Spawning additional P13 processor
SCALED: Created P13_2 on port 5113 for Z3
```

## Stop the System

Press `Ctrl+C` at any time:
```
Received shutdown signal
Stopping system...
[Graceful shutdown in progress...]
FINAL SYSTEM METRICS
System stopped
```

## Troubleshooting

### "Port already in use"
```
OSError: [WinError 10048] Only one usage of each socket address
```
**Solution**: Kill the old process or change ports in `config.yaml`

### "ModuleNotFoundError: No module named 'numpy'"
**Solution**: Run `pip install -r requirements.txt`

### No scaling events
**Solution**:
- Increase `generation_rate` in `config.yaml`
- Decrease `thresholds` in `dynamic_scaling`
- Run longer (increase `simulation_duration`)

## Understanding the Output

### Log Levels
- `INFO`: Normal operation
- `WARNING`: Recoverable issues (connection retries, etc.)
- `ERROR`: Problems that need attention
- `DEBUG`: Detailed tracing (enable in config)

### Key Metrics
- **Success Rate**: % of requests successfully processed
- **Failure Rate**: % of P2x processor failures
- **Waiting Time**: Average time in Q1 per tag type
- **Queue Length**: Number of pending requests

### Scaling Behavior
- System monitors Q1 waiting times
- When threshold exceeded, spawns new processor
- Cooldown period (10s) prevents rapid scaling
- Max 5 processors per type (configurable)

## Next Steps

1. **Basic Test**: Run `python verify.py` ✓
2. **Quick Run**: Run `python test_quick.py` for 30 seconds
3. **Observe**: Watch for scaling events
4. **Experiment**: Modify `config.yaml` and rerun
5. **Analyze**: Review final metrics

## File Guide

- **SPECIFICATION.md**: Formal system architecture (read this for theory)
- **README.md**: Complete documentation (read this for details)
- **SUMMARY.md**: Project completion report (read this for grading)
- **config.yaml**: System configuration (edit this to experiment)
- **verify.py**: Basic tests (run this first)
- **test_quick.py**: 30-second test (run this to verify)
- **main.py**: Full simulation (run this for complete test)

## Demo Scenarios

### Scenario 1: See Dynamic Scaling
```yaml
# Edit config.yaml:
clients:
  K1:
    generation_rate: 15  # High load

dynamic_scaling:
  thresholds:
    Z3: 0.5  # Aggressive threshold

# Run and watch for scaling events
```

### Scenario 2: Test Failures
```yaml
# Edit config.yaml:
processors:
  P21:
    failure_rate: 0.3  # 30% failure rate

# Run and watch "Lost" count increase
```

### Scenario 3: Priority Testing
```yaml
# Edit config.yaml:
clients:
  K1:
    tags: [Z1, Z2, Z3]  # All priorities
    generation_rate: 10

# Enable DEBUG logging
system:
  log_level: DEBUG

# Watch processing order in logs
```

## Success Criteria

✓ **Verification passes**: All imports and tests succeed
✓ **System starts**: All nodes initialize without errors
✓ **Requests flow**: Sent > 0, Received > 0
✓ **Scaling works**: See "SCALING TRIGGERED" messages
✓ **Failures handled**: Some requests lost but system continues
✓ **Clean shutdown**: Press Ctrl+C, system stops gracefully

**You're ready to run!** 🚀

Start with: `python verify.py`
