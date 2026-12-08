import numpy as np

class KPITracker:
    def __init__(self):
        self.history = []
        self.baseline_metrics = None
        
    def record_step(self, step_idx, tp_data, retry_data, latency_data, rewards, profile_name):
        # Aggregate
        avg_tput = np.mean([d['dl_tp'] for d in tp_data.values()]) if tp_data else 0.0
        avg_retry = np.mean(list(retry_data.values())) if retry_data else 0.0
        avg_lat = np.mean(list(latency_data.values())) if latency_data else 0.0
        
        # Display QoE (Generic visualization score)
        norm_tput = min(1.0, avg_tput / 25.0)
        norm_lat = min(1.0, avg_lat / 30000.0)
        qoe_score = 0.6 * norm_tput + 0.4 * (1.0 - norm_lat)

        record = {
            "step": step_idx,
            "avg_throughput": avg_tput,
            "avg_latency": avg_lat,
            "qoe_score": qoe_score,
            "reward": rewards
        }
        
        if step_idx == 0:
            self.baseline_metrics = record
            
        self.history.append(record)

    def print_summary(self):
        if not self.baseline_metrics or not self.history:
            return
            
        curr = self.history[-1]
        base = self.baseline_metrics
        
        def lift(a, b): return ((a - b) / b) * 100.0 if b != 0 else 0.0
        
        print("\n=== FINAL KPI REPORT ===")
        print(f"Throughput Lift:   {lift(curr['avg_throughput'], base['avg_throughput']):+.2f}%")
        print(f"Latency Reduction: {lift(base['avg_latency'], curr['avg_latency']):+.2f}%")
        print(f"QoE Score Lift:    {lift(curr['qoe_score'], base['qoe_score']):+.2f}%")
        print("========================")