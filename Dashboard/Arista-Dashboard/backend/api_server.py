"""
Flask API Server for Real-Time Dashboard
Serves data from realtime_changes.csv
"""
from flask import Flask, jsonify
from flask_cors import CORS
import pandas as pd
from pathlib import Path
import os

app = Flask(__name__)
CORS(app)

# Paths
BACKEND_DIR = Path(__file__).parent
PROJECT_DIR = BACKEND_DIR.parent
REALTIME_CSV = PROJECT_DIR / 'realtime_changes.csv'
METRIC_LOCATION_CSV = BACKEND_DIR / 'metric_location.csv'

def read_realtime_csv():
    """Read the realtime CSV file"""
    if not REALTIME_CSV.exists():
        return pd.DataFrame()
    
    try:
        df = pd.read_csv(REALTIME_CSV)
        return df
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return pd.DataFrame()

@app.route('/api/access_points', methods=['GET'])
def get_access_points():
    """Get list of all access points and latest iteration"""
    df = read_realtime_csv()
    
    if df.empty:
        return jsonify({
            'access_points': [],
            'latest_iteration': 0,
            'total_rows': 0
        })
    
    # Get unique access points
    access_points = sorted(df['AP'].unique().tolist())
    
    # Get latest iteration
    latest_iteration = int(df['iteration'].max()) if not df.empty else 0
    
    return jsonify({
        'access_points': access_points,
        'latest_iteration': latest_iteration,
        'total_rows': len(df)
    })

@app.route('/api/ap/<ap_name>', methods=['GET'])
def get_ap_data(ap_name):
    """Get last 11 iterations of data for a specific access point"""
    df = read_realtime_csv()
    
    if df.empty:
        return jsonify({
            'access_point': ap_name,
            'data': [],
            'latest_iteration': 0
        })
    
    # Filter for this access point
    ap_df = df[df['AP'] == ap_name].copy()
    
    if ap_df.empty:
        return jsonify({
            'access_point': ap_name,
            'data': [],
            'latest_iteration': 0
        })
    
    # Get last 11 iterations
    unique_iterations = sorted(ap_df['iteration'].unique())
    last_11_iterations = unique_iterations[-11:]
    
    # Filter to last 11 iterations
    ap_df = ap_df[ap_df['iteration'].isin(last_11_iterations)]
    
    # Sort by iteration (oldest first)
    ap_df = ap_df.sort_values('iteration')
    
    # Round numeric columns to 5 decimal places
    numeric_columns = [
        'median_downlink_throughput_edge', 'p50_throughput', 'p95_retry_rate',
        'uplink_per_p95', 'uplink_mcs_p50', 'downlink_mcs_p50',
        'utility', 'reward', 'tx_power', 'chan_width', 'ack_variance', 'drop_rate'
    ]
    
    for col in numeric_columns:
        if col in ap_df.columns:
            ap_df[col] = ap_df[col].round(5)
    
    # Convert to list of dicts
    data = ap_df.to_dict('records')
    
    latest_iteration = int(ap_df['iteration'].max()) if not ap_df.empty else 0
    
    return jsonify({
        'access_point': ap_name,
        'data': data,
        'latest_iteration': latest_iteration,
        'iterations_count': len(last_11_iterations)
    })

@app.route('/api/dashboard/summary', methods=['GET'])
def get_dashboard_summary():
    """Get dashboard summary statistics from last 11 iterations"""
    df = read_realtime_csv()
    
    if df.empty:
        return jsonify({
            'total_aps': 0,
            'total_iterations': 0,
            'accepted_changes': 0,
            'rejected_changes': 0,
            'avg_throughput': 0,
            'avg_p50_throughput': 0,
            'avg_retry_rate': 0,
        })
    
    # Get latest iteration
    latest_iteration = int(df['iteration'].max())
    
    # Get unique iterations and select last 11
    unique_iterations = sorted(df['iteration'].unique())
    last_11_iterations = unique_iterations[-11:] if len(unique_iterations) >= 11 else unique_iterations
    
    # Filter to last 11 iterations
    last_11_df = df[df['iteration'].isin(last_11_iterations)]
    
    # Get total APs from latest iteration
    latest_df = df[df['iteration'] == latest_iteration]
    total_aps = latest_df['AP'].nunique()
    
    # Count accepted and rejected changes in last 11 iterations
    accepted_changes = int(last_11_df[last_11_df['accepted'] == 1].shape[0]) if 'accepted' in last_11_df.columns else 0
    rejected_changes = int(last_11_df[last_11_df['accepted'] == 0].shape[0]) if 'accepted' in last_11_df.columns else 0
    
    # Calculate averages from last 11 iterations
    avg_throughput = float(last_11_df['median_downlink_throughput_edge'].mean()) if 'median_downlink_throughput_edge' in last_11_df.columns else 0
    avg_p50_throughput = float(last_11_df['p50_throughput'].mean()) if 'p50_throughput' in last_11_df.columns else 0
    avg_retry_rate = float(last_11_df['p95_retry_rate'].mean()) if 'p95_retry_rate' in last_11_df.columns else 0
    
    return jsonify({
        'total_aps': total_aps,
        'total_iterations': latest_iteration,
        'accepted_changes': accepted_changes,
        'rejected_changes': rejected_changes,
        'avg_throughput': round(avg_throughput, 5),
        'avg_p50_throughput': round(avg_p50_throughput, 5),
        'avg_retry_rate': round(avg_retry_rate, 5),
    })

@app.route('/api/ap-locations', methods=['GET'])
def get_ap_locations():
    """Get access point locations from metric_location.csv"""
    if not METRIC_LOCATION_CSV.exists():
        return jsonify({
            'locations': []
        })
    
    try:
        df = pd.read_csv(METRIC_LOCATION_CSV)
        
        # Filter for ap_location metric only
        ap_locations_df = df[df['Metric'] == 'ap_location'].copy()
        
        if ap_locations_df.empty:
            return jsonify({
                'locations': []
            })
        
        # Parse location coordinates from Value column
        locations = []
        for _, row in ap_locations_df.iterrows():
            ap_name = row['AP']
            value_str = str(row['Value']).strip()
            
            # Parse "(x, y, z)" format
            if value_str.startswith('(') and value_str.endswith(')'):
                coords = value_str[1:-1].split(',')
                if len(coords) >= 2:
                    try:
                        x = float(coords[0].strip())
                        y = float(coords[1].strip())
                        z = float(coords[2].strip()) if len(coords) > 2 else 0
                        locations.append({
                            'ap_name': ap_name,
                            'x': x,
                            'y': y,
                            'z': z
                        })
                    except ValueError:
                        continue
        
        return jsonify({
            'locations': locations
        })
    except Exception as e:
        print(f"Error reading metric location CSV: {e}")
        return jsonify({
            'locations': [],
            'error': str(e)
    })

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    df = read_realtime_csv()
    
    return jsonify({
        'status': 'ok',
        'realtime_csv_exists': REALTIME_CSV.exists(),
        'total_rows': len(df) if not df.empty else 0,
        'latest_iteration': int(df['iteration'].max()) if not df.empty else 0
    })

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🌐 Starting Flask API Server")
    print("="*60)
    print(f"📂 Serving data from: {REALTIME_CSV}")
    print(f"🔗 API running at: http://localhost:5001")
    print("="*60 + "\n")
    
    app.run(host='0.0.0.0', port=5001, debug=False)
