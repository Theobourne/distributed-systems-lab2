# Lab 3 - Performance Analysis Experiments

This directory contains the experimental framework for Lab 3, which analyzes the performance of the distributed system by varying different parameters.

## Structure

```
experiments/
├── experiment_runner.py      # Core experiment execution framework
├── visualize_results.py      # Chart generation and visualization
├── run_all_experiments.py    # Main script to run all 5 experiments
├── test_baseline.py          # Quick baseline test
└── README.md                 # This file
```

## Quick Start

### 1. Run Baseline Test (60 seconds)
```powershell
.venv\Scripts\python.exe experiments\test_baseline.py
```

### 2. Run All Experiments (~25 minutes)
```powershell
.venv\Scripts\python.exe experiments\run_all_experiments.py
```

## Experiments Overview

The framework runs 5 different parameter variations:

### 1. **Request Rate Variation**
- **Parameter**: Request generation rate per client
- **Values**: 1, 2, 3, 4, 5 requests/second
- **Measures**: System capacity and saturation point

### 2. **Service Time Variation**
- **Parameter**: Mean processing time in processors
- **Values**: 0.1, 0.5, 1.0, 2.0, 3.0 seconds
- **Measures**: Impact of processing complexity

### 3. **Number of Processors (Stage 1)**
- **Parameter**: Count of first-stage processors
- **Values**: 1, 2, 3, 4, 5 processors
- **Measures**: Horizontal scalability

### 4. **Queue Size Variation**
- **Parameter**: Maximum queue buffer size (Q1)
- **Values**: 100, 500, 1000, 2000, 5000 requests
- **Measures**: Buffer impact on performance

### 5. **Failure Rate Variation**
- **Parameter**: Processor failure probability (Stage 2)
- **Values**: 0%, 5%, 10%, 20%, 30%
- **Measures**: System reliability under failures

## Output Files

After running experiments, results are saved in:

```
experiment_results/
├── baseline.json                    # Baseline configuration results
├── request_rate_results.json        # Experiment 1 data
├── service_time_results.json        # Experiment 2 data
├── processor_count_results.json     # Experiment 3 data
├── queue_size_results.json          # Experiment 4 data
├── failure_rate_results.json        # Experiment 5 data
└── charts/                          # Generated visualizations
    ├── request_rate_analysis.png
    ├── service_time_analysis.png
    ├── num_processors_stage1_analysis.png
    ├── queue_size_success_rate.png
    ├── queue_size_throughput.png
    ├── failure_rate_impact.png
    └── experiment_summary.csv
```

## Metrics Collected

For each experiment, the following metrics are collected:

- **Success Rate**: Percentage of requests successfully completed
- **Throughput**: Requests processed per second
- **Waiting Time**: Average time requests spend in queues
- **Queue Length**: Number of requests in queue at end
- **Response Time**: End-to-end time from send to receive
- **Failure Rate**: Percentage of processing failures
- **Total Sent/Received**: Absolute counts

## Charts Generated

### Multi-metric Analysis Charts
- **Request Rate Analysis**: 4-panel view (success rate, throughput, waiting time, queue length)
- **Service Time Analysis**: 4-panel view (success rate, throughput, processing volume, response time)
- **Scalability Analysis**: 4-panel view (throughput, success rate, utilization, speedup)

### Individual Parameter Charts
- **Queue Size vs Success Rate**
- **Queue Size vs Throughput**
- **Failure Rate vs Success Rate**

### Summary Table
- CSV file with all experiment results for easy comparison

## Using Results for Paper

1. **Run all experiments** to collect data
2. **Review charts** in `experiment_results/charts/`
3. **Examine summary CSV** for tabular comparison
4. **Select key findings** for paper:
   - What parameter has the biggest impact?
   - Where is the saturation point?
   - How does the system scale?
   - What is the optimal configuration?

## Customizing Experiments

To modify experiment parameters, edit `run_all_experiments.py`:

```python
# Example: Change request rate range
request_rate_results = runner.vary_request_rate(
    rates=[0.5, 1.0, 2.0, 4.0, 8.0],  # Custom values
    duration=120  # Longer duration
)
```

## Paper Requirements (Lab 3)

- **Format**: A4, 2 columns, 10pt Times New Roman, 6 pages
- **Content**: 
  - Fragments of formal specification
  - Experiment results with charts
  - Conclusions and analysis
- **AI Usage**: Up to 50% may be AI-generated (mark in blue)
- **Deadlines**:
  - First draft: December 15
  - Final draft: December 22

## Tips

1. **Start with baseline** to verify system works correctly
2. **Run full experiments** when you have ~30 minutes
3. **Use generated charts** directly in your paper
4. **Focus on 2-3 most interesting findings** for deep analysis
5. **Compare with theoretical predictions** (queuing theory)
