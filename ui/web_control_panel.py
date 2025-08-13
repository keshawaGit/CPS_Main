"""
Web-based control panel using Flask for headless systems
"""
from flask import Flask, render_template, request, jsonify
import threading
import json
import os
from typing import Optional, Callable, List, Dict
import logging
from datetime import datetime

from models.detection_result import FruitDetection, ColorData, FSTData
from config.settings import EXPORTS_DIR

class WebControlPanel:
    """Web-based control panel for headless systems"""
    
    def __init__(self, port: int = 5000, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.port = port
        self.app = Flask(__name__, template_folder='templates')
        self.running = False
        
        # Data storage
        self.current_detections: List[FruitDetection] = []
        self.selected_fruit_index = 0
        self.parameters = {
            'rgb_weight': 40.0,
            'depth_plane': 823,
            'confidence': 70.0
        }
        self.temperature_unit = 'celsius'  # New parameter for temperature unit
        
        # Callback functions
        self.parameter_callbacks: Dict[str, Callable] = {}
        self.fruit_selection_callback: Optional[Callable] = None
        
        # Setup Flask routes
        self._setup_routes()
    
    def initialize(self) -> bool:
        """Initialize the web control panel"""
        try:
            # Create templates directory if it doesn't exist
            templates_dir = os.path.join(os.path.dirname(__file__), 'templates')
            os.makedirs(templates_dir, exist_ok=True)
            
            # Create the HTML template
            self._create_html_template(templates_dir)
            
            self.logger.info("✓ Web control panel initialized")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize web control panel: {e}")
            return False
    
    def start(self) -> None:
        """Start the web server in a separate thread"""
        if self.running:
            return
            
        self.running = True
        web_thread = threading.Thread(target=self._run_server, daemon=True)
        web_thread.start()
        
        self.logger.info(f"✓ Web control panel started at http://localhost:{self.port}")
        self.logger.info(f"✓ Access the control panel in your browser")
    
    def stop(self) -> None:
        """Stop the web server"""
        self.running = False
    
    def update_detections(self, detections: List[FruitDetection]) -> None:
        """Update the list of detected fruits"""
        self.current_detections = detections
    
    def update_selected_fruit(self, index: int) -> None:
        """Update the selected fruit index"""
        if index < len(self.current_detections):
            self.selected_fruit_index = index
    
    def register_parameter_callback(self, parameter: str, callback: Callable) -> None:
        """Register callback for parameter changes"""
        self.parameter_callbacks[parameter] = callback
    
    def register_fruit_selection_callback(self, callback: Callable) -> None:
        """Register callback for fruit selection changes"""
        self.fruit_selection_callback = callback
    
    def _safe_float(self, value):
        """Safely convert value to float for JSON serialization"""
        try:
            if value is None:
                return None
            return float(value)
        except (TypeError, ValueError):
            return 0.0
    
    def _safe_int(self, value):
        """Safely convert value to int for JSON serialization"""
        try:
            if value is None:
                return None
            return int(value)
        except (TypeError, ValueError):
            return 0
    
    def _setup_routes(self) -> None:
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            return render_template('control_panel.html')
        
        @self.app.route('/api/status')
        def get_status():
            """Get current system status"""
            fruit_options = []
            for i, detection in enumerate(self.current_detections):
                fruit_options.append({
                    'index': i,
                    'label': f"{i+1}. {detection.class_name.title()} ({self._safe_float(detection.confidence):.2f})",
                    'class_name': detection.class_name,
                    'confidence': self._safe_float(detection.confidence)
                })
            
            selected_fruit_data = None
            if (self.selected_fruit_index < len(self.current_detections) and 
                len(self.current_detections) > 0):
                detection = self.current_detections[self.selected_fruit_index]
                
                # Convert all numpy types to Python types for JSON serialization
                selected_fruit_data = {
                    'class_name': detection.class_name,
                    'confidence': self._safe_float(detection.confidence),
                    'thermal_stats': {
                        'min': self._safe_float(detection.thermal_stats.min),
                        'max': self._safe_float(detection.thermal_stats.max),
                        'mean': self._safe_float(detection.thermal_stats.mean),
                        'std': self._safe_float(detection.thermal_stats.std),
                        'count': self._safe_int(detection.thermal_stats.count)
                    }
                }
                
                # Add FST data if available
                if detection.fst_data:
                    selected_fruit_data['fst_data'] = {
                        'fst': self._safe_float(detection.fst_data.fst),
                        'min_temp': self._safe_float(detection.fst_data.min_temp),
                        'max_temp': self._safe_float(detection.fst_data.max_temp)
                    }
                else:
                    selected_fruit_data['fst_data'] = None
                
                # Add color data if available
                if detection.color_data:
                    selected_fruit_data['color_data'] = {
                        'red_percent': self._safe_float(detection.color_data.red_percent),
                        'yellow_percent': self._safe_float(detection.color_data.yellow_percent),
                        'green_percent': self._safe_float(detection.color_data.green_percent)
                    }
                else:
                    selected_fruit_data['color_data'] = None
            
            return jsonify({
                'fruits': fruit_options,
                'selected_fruit_index': self._safe_int(self.selected_fruit_index),
                'selected_fruit_data': selected_fruit_data,
                'parameters': {
                    'rgb_weight': self._safe_float(self.parameters['rgb_weight']),
                    'depth_plane': self._safe_int(self.parameters['depth_plane']),
                    'confidence': self._safe_float(self.parameters['confidence'])
                },
                'temperature_unit': self.temperature_unit,
                'total_fruits': len(self.current_detections)
            })
        
        @self.app.route('/api/update_parameter', methods=['POST'])
        def update_parameter():
            """Update a parameter value"""
            data = request.get_json()
            parameter = data.get('parameter')
            value = data.get('value')
            
            if parameter in self.parameters:
                self.parameters[parameter] = value
                
                # Call registered callback
                if parameter in self.parameter_callbacks:
                    self.parameter_callbacks[parameter](value)
                
                return jsonify({'success': True})
            
            return jsonify({'success': False, 'error': 'Invalid parameter'})
        
        @self.app.route('/api/set_temperature_unit', methods=['POST'])
        def set_temperature_unit():
            """Set temperature unit (celsius or fahrenheit)"""
            data = request.get_json()
            unit = data.get('unit', 'celsius')
            
            if unit in ['celsius', 'fahrenheit']:
                self.temperature_unit = unit
                return jsonify({'success': True})
            
            return jsonify({'success': False, 'error': 'Invalid temperature unit'})
        
        @self.app.route('/api/select_fruit', methods=['POST'])
        def select_fruit():
            """Select a fruit by index"""
            data = request.get_json()
            index = data.get('index', 0)
            
            if 0 <= index < len(self.current_detections):
                self.selected_fruit_index = index
                
                # Call registered callback
                if self.fruit_selection_callback:
                    self.fruit_selection_callback(index)
                
                return jsonify({'success': True})
            
            return jsonify({'success': False, 'error': 'Invalid fruit index'})
        
        @self.app.route('/api/export_data', methods=['POST'])
        def export_data():
            """Export current analysis data"""
            try:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                
                export_data = {
                    'timestamp': timestamp,
                    'total_fruits': len(self.current_detections),
                    'selected_fruit': int(self.selected_fruit_index),
                    'temperature_unit': self.temperature_unit,
                    'parameters': {
                        'rgb_weight': float(self.parameters['rgb_weight']),
                        'depth_plane': int(self.parameters['depth_plane']),
                        'confidence': float(self.parameters['confidence'])
                    },
                    'fruits': []
                }
                
                for i, detection in enumerate(self.current_detections):
                    fruit_data = {
                        'index': i,
                        'class_name': detection.class_name,
                        'confidence': float(detection.confidence),
                        'thermal_stats': {
                            'min': float(detection.thermal_stats.min),
                            'max': float(detection.thermal_stats.max),
                            'mean': float(detection.thermal_stats.mean),
                            'std': float(detection.thermal_stats.std)
                        }
                    }
                    
                    if detection.fst_data:
                        fruit_data['fst_data'] = {
                            'fst': float(detection.fst_data.fst) if detection.fst_data.fst is not None else None,
                            'min_temp': float(detection.fst_data.min_temp) if detection.fst_data.min_temp is not None else None,
                            'max_temp': float(detection.fst_data.max_temp) if detection.fst_data.max_temp is not None else None
                        }
                    
                    if detection.color_data:
                        fruit_data['color_data'] = {
                            'red_percent': float(detection.color_data.red_percent),
                            'yellow_percent': float(detection.color_data.yellow_percent),
                            'green_percent': float(detection.color_data.green_percent)
                        }
                    
                    export_data['fruits'].append(fruit_data)
                
                filename = f"web_export_{timestamp}.json"
                filepath = os.path.join(EXPORTS_DIR, filename)
                
                with open(filepath, 'w') as f:
                    json.dump(export_data, f, indent=2)
                
                return jsonify({'success': True, 'filename': filename})
                
            except Exception as e:
                import traceback
                traceback.print_exc()
                return jsonify({'success': False, 'error': str(e)})
        
        @self.app.route('/api/reset_parameters', methods=['POST'])
        def reset_parameters():
            """Reset parameters to defaults"""
            self.parameters = {
                'rgb_weight': 40.0,
                'depth_plane': 823,
                'confidence': 70.0
            }
            
            # Call all parameter callbacks
            for param, value in self.parameters.items():
                if param in self.parameter_callbacks:
                    self.parameter_callbacks[param](value)
            
            return jsonify({'success': True, 'parameters': self.parameters})
    
    def _run_server(self) -> None:
        """Run the Flask server"""
        try:
            # Get the actual IP address of the Pi
            import socket
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            
            self.logger.info(f"Starting web server on all interfaces...")
            self.logger.info(f"Access locally: http://localhost:{self.port}")
            self.logger.info(f"Access remotely: http://{local_ip}:{self.port}")
            
            # Try to get the actual network IP
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                network_ip = s.getsockname()[0]
                s.close()
                self.logger.info(f"Network access: http://{network_ip}:{self.port}")
            except:
                pass
            
            self.app.run(host='0.0.0.0', port=self.port, debug=False, use_reloader=False, threaded=True)
        except Exception as e:
            self.logger.error(f"Web server error: {e}")
            import traceback
            traceback.print_exc()
    
    def _create_html_template(self, templates_dir: str) -> None:
        """Create the HTML template for the control panel"""
        template_path = os.path.join(templates_dir, 'control_panel.html')
        
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Thermal Fruit Analysis Control Panel</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            text-align: center;
            color: #333;
            margin-bottom: 30px;
            position: relative;
        }
        .temp-unit-selector {
            position: absolute;
            top: 70px;
            right: 10px;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .temp-unit-selector label {
            font-weight: bold;
            font-size: 14px;
        }
        .temp-unit-selector select {
            padding: 5px 8px;
            border: 1px solid #ccc;
            border-radius: 4px;
            font-size: 14px;
            background: #f9f9f9;
        }
        .section {
            margin-bottom: 30px;
            padding: 20px;
            border: 1px solid #ddd;
            border-radius: 8px;
            background: #fafafa;
        }
        .section h3 {
            margin-top: 0;
            color: #555;
        }
        .control-group {
            margin-bottom: 15px;
        }
        .control-group label {
            display: inline-block;
            width: 150px;
            font-weight: bold;
        }
        .slider {
            width: 300px;
            margin: 0 10px;
        }
        .value-display {
            font-weight: bold;
            color: #007acc;
        }
        select, button {
            padding: 8px 12px;
            border: 1px solid #ccc;
            border-radius: 4px;
            font-size: 14px;
        }
        button {
            background: #007acc;
            color: white;
            cursor: pointer;
            margin: 5px;
        }
        button:hover {
            background: #005a9e;
        }
        .quick-buttons {
            margin-top: 10px;
        }
        .quick-buttons button {
            width: 30px;
            height: 30px;
            margin: 2px;
            font-size: 12px;
        }
        .analysis-tabs {
            margin-top: 20px;
        }
        .tab-buttons {
            margin-bottom: 10px;
        }
        .tab-button {
            background: #f0f0f0;
            border: 1px solid #ccc;
            padding: 8px 16px;
            cursor: pointer;
            margin-right: 5px;
        }
        .tab-button.active {
            background: #007acc;
            color: white;
        }
        .tab-content {
            display: none;
            padding: 20px;
            border: 1px solid #ccc;
            border-radius: 4px;
            background: white;
        }
        .tab-content.active {
            display: block;
        }
        .progress-bar {
            background: #e0e0e0;
            height: 20px;
            border-radius: 10px;
            margin: 5px 0;
            overflow: hidden;
        }
        .progress-fill {
            height: 100%;
            transition: width 0.3s ease;
        }
        .red-bar { background: #ff4444; }
        .yellow-bar { background: #ffdd44; }
        .green-bar { background: #44dd44; }
        .status {
            margin: 10px 0;
            padding: 10px;
            border-radius: 4px;
            background: #e8f5e8;
            border-left: 4px solid #4caf50;
        }
        .thermal-data, .fst-data, .color-data {
            font-family: monospace;
            background: #f8f8f8;
            padding: 10px;
            border-radius: 4px;
            white-space: pre-line;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="temp-unit-selector">
                <label>🌡️ Unit:</label>
                <select id="tempUnit">
                    <option value="celsius">°C (Celsius)</option>
                    <option value="fahrenheit">°F (Fahrenheit)</option>
                </select>
            </div>
            <h1>🍎 Thermal Fruit Analysis Control Panel 🌡️</h1>
            <div class="status" id="status">Loading...</div>
        </div>

        <!-- Control Parameters -->
        <div class="section">
            <h3>🎛️ Control Parameters</h3>
            <div class="control-group">
                <label>RGB Weight (%):</label>
                <input type="range" id="rgbWeight" class="slider" min="0" max="100" value="40">
                <span class="value-display" id="rgbWeightValue">40</span>
            </div>
            <div class="control-group">
                <label>Depth Plane (mm):</label>
                <input type="range" id="depthPlane" class="slider" min="0" max="2000" value="823">
                <span class="value-display" id="depthPlaneValue">823</span>
            </div>
            <div class="control-group">
                <label>Confidence (%):</label>
                <input type="range" id="confidence" class="slider" min="0" max="100" value="70">
                <span class="value-display" id="confidenceValue">70</span>
            </div>
        </div>

        <!-- Fruit Selection -->
        <div class="section">
            <h3>🍇 Fruit Selection</h3>
            <div class="control-group">
                <label>Select Fruit:</label>
                <select id="fruitSelect">
                    <option value="">No fruits detected</option>
                </select>
            </div>
            <div class="quick-buttons">
                <strong>Quick Select:</strong><br>
                <button onclick="selectFruit(0)">1</button>
                <button onclick="selectFruit(1)">2</button>
                <button onclick="selectFruit(2)">3</button>
                <button onclick="selectFruit(3)">4</button>
                <button onclick="selectFruit(4)">5</button>
                <button onclick="selectFruit(5)">6</button>
                <button onclick="selectFruit(6)">7</button>
                <button onclick="selectFruit(7)">8</button>
                <button onclick="selectFruit(8)">9</button>
            </div>
        </div>

        <!-- Analysis Results -->
        <div class="section">
            <h3>📊 Analysis Results</h3>
            <div class="analysis-tabs">
                <div class="tab-buttons">
                    <button class="tab-button active" onclick="showTab('thermal')">🌡️ Thermal</button>
                    <button class="tab-button" onclick="showTab('fst')">🔥 FST</button>
                    <button class="tab-button" onclick="showTab('color')">🎨 Color</button>
                </div>
                
                <div id="thermal-tab" class="tab-content active">
                    <h4>Thermal Analysis</h4>
                    <div class="thermal-data" id="thermalData">Select a fruit to view thermal analysis...</div>
                </div>
                
                <div id="fst-tab" class="tab-content">
                    <h4>FST (Fruit Surface Temperature)</h4>
                    <div class="fst-data" id="fstData">Select a fruit to view FST analysis...</div>
                    <p><small><strong>About FST:</strong> FST is calculated using the mean of the hottest 20% pixels in the fruit region.</small></p>
                </div>
                
                <div id="color-tab" class="tab-content">
                    <h4>Color Distribution</h4>
                    <div class="color-data" id="colorData">Select a fruit to view color analysis...</div>
                    <div id="colorBars">
                        <div>Red: <div class="progress-bar"><div class="progress-fill red-bar" id="redBar"></div></div></div>
                        <div>Yellow: <div class="progress-bar"><div class="progress-fill yellow-bar" id="yellowBar"></div></div></div>
                        <div>Green: <div class="progress-bar"><div class="progress-fill green-bar" id="greenBar"></div></div></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Actions -->
        <div class="section">
            <h3>⚙️ Actions</h3>
            <button onclick="exportData()">💾 Export Analysis Data</button>
            <button onclick="resetParameters()">🔄 Reset Parameters</button>
            <button onclick="updateStatus()">🔄 Refresh Status</button>
        </div>
    </div>

    <script>
        let currentTempUnit = 'celsius';

        // Temperature conversion functions
        function celsiusToFahrenheit(celsius) {
            return (celsius * 9/5) + 32;
        }

        function formatTemperature(celsius, unit) {
            if (unit === 'fahrenheit') {
                return celsiusToFahrenheit(celsius).toFixed(2) + '°F';
            }
            return celsius.toFixed(2) + '°C';
        }

        function getTemperatureUnit() {
            return currentTempUnit === 'fahrenheit' ? '°F' : '°C';
        }

        // Update status every 2 seconds
        setInterval(updateStatus, 2000);
        updateStatus();

        // Temperature unit change handler
        document.getElementById('tempUnit').addEventListener('change', function() {
            const newUnit = this.value;
            currentTempUnit = newUnit;
            
            fetch('/api/set_temperature_unit', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({unit: newUnit})
            });
            
            // Refresh the display with new temperature unit
            updateStatus();
        });

        // Parameter change handlers
        document.getElementById('rgbWeight').addEventListener('input', function() {
            updateParameter('rgb_weight', parseFloat(this.value));
            document.getElementById('rgbWeightValue').textContent = this.value;
        });

        document.getElementById('depthPlane').addEventListener('input', function() {
            updateParameter('depth_plane', parseInt(this.value));
            document.getElementById('depthPlaneValue').textContent = this.value;
        });

        document.getElementById('confidence').addEventListener('input', function() {
            updateParameter('confidence', parseFloat(this.value));
            document.getElementById('confidenceValue').textContent = this.value;
        });

        document.getElementById('fruitSelect').addEventListener('change', function() {
            selectFruit(parseInt(this.value));
        });

        function updateStatus() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    // Update temperature unit selector
                    currentTempUnit = data.temperature_unit || 'celsius';
                    document.getElementById('tempUnit').value = currentTempUnit;
                    
                    // Update status
                    document.getElementById('status').textContent = 
                        `${data.total_fruits} fruits detected | Selected: ${data.selected_fruit_index + 1} | Unit: ${getTemperatureUnit()}`;
                    
                    // Update fruit dropdown
                    const select = document.getElementById('fruitSelect');
                    select.innerHTML = '';
                    data.fruits.forEach(fruit => {
                        const option = document.createElement('option');
                        option.value = fruit.index;
                        option.textContent = fruit.label;
                        select.appendChild(option);
                    });
                    select.value = data.selected_fruit_index;
                    
                    // Update parameters
                    document.getElementById('rgbWeight').value = data.parameters.rgb_weight;
                    document.getElementById('rgbWeightValue').textContent = data.parameters.rgb_weight;
                    document.getElementById('depthPlane').value = data.parameters.depth_plane;
                    document.getElementById('depthPlaneValue').textContent = data.parameters.depth_plane;
                    document.getElementById('confidence').value = data.parameters.confidence;
                    document.getElementById('confidenceValue').textContent = data.parameters.confidence;
                    
                    // Update analysis data
                    if (data.selected_fruit_data) {
                        updateAnalysisData(data.selected_fruit_data);
                    }
                })
                .catch(error => {
                    document.getElementById('status').textContent = 'Connection error';
                    console.error('Error:', error);
                });
        }

        function updateAnalysisData(data) {
            const tempUnit = getTemperatureUnit();
            
            // Thermal data
            const thermalText = `Thermal Statistics for ${data.class_name.toUpperCase()}:

Confidence: ${data.confidence.toFixed(3)}

Temperature Analysis:
  • Minimum: ${formatTemperature(data.thermal_stats.min, currentTempUnit)}
  • Maximum: ${formatTemperature(data.thermal_stats.max, currentTempUnit)}
  • Mean: ${formatTemperature(data.thermal_stats.mean, currentTempUnit)}
  • Std Dev: ${formatTemperature(data.thermal_stats.std, currentTempUnit)}
  • Pixel Count: ${data.thermal_stats.count}

Temperature Range: ${formatTemperature(data.thermal_stats.max - data.thermal_stats.min, currentTempUnit)}`;
            document.getElementById('thermalData').textContent = thermalText;

            // FST data
            if (data.fst_data && data.fst_data.fst) {
                const normalRangeCelsius = [15, 25];
                const normalRangeFahrenheit = [59, 77];
                const normalRange = currentTempUnit === 'fahrenheit' ? normalRangeFahrenheit : normalRangeCelsius;
                const fstValue = currentTempUnit === 'fahrenheit' ? celsiusToFahrenheit(data.fst_data.fst) : data.fst_data.fst;
                
                const fstText = `FST Analysis for ${data.class_name.toUpperCase()}:

Fruit Surface Temperature: ${formatTemperature(data.fst_data.fst, currentTempUnit)}
(Mean of hottest 20% pixels)

Temperature Range:
  • Minimum: ${formatTemperature(data.fst_data.min_temp, currentTempUnit)}
  • Maximum: ${formatTemperature(data.fst_data.max_temp, currentTempUnit)}
  • Span: ${formatTemperature(data.fst_data.max_temp - data.fst_data.min_temp, currentTempUnit)}

Normal Range: ${normalRange[0]}${tempUnit} - ${normalRange[1]}${tempUnit}
Status: ${(fstValue >= normalRange[0] && fstValue <= normalRange[1]) ? 'Normal' : 'Attention Required'}`;
                document.getElementById('fstData').textContent = fstText;
            } else {
                document.getElementById('fstData').textContent = 'FST data not available for this fruit.';
            }

            // Color data
            if (data.color_data) {
                const colorText = `Color Distribution for ${data.class_name.toUpperCase()}:

Red: ${data.color_data.red_percent.toFixed(1)}%
Yellow: ${data.color_data.yellow_percent.toFixed(1)}%
Green: ${data.color_data.green_percent.toFixed(1)}%

Dominant Color: ${getDominantColor(data.color_data)}
Ripeness: ${getRipenessStatus(data.color_data, data.class_name)}`;
                document.getElementById('colorData').textContent = colorText;

                // Update progress bars
                document.getElementById('redBar').style.width = data.color_data.red_percent + '%';
                document.getElementById('yellowBar').style.width = data.color_data.yellow_percent + '%';
                document.getElementById('greenBar').style.width = data.color_data.green_percent + '%';
            } else {
                document.getElementById('colorData').textContent = 'Color data not available for this fruit.';
                document.getElementById('redBar').style.width = '0%';
                document.getElementById('yellowBar').style.width = '0%';
                document.getElementById('greenBar').style.width = '0%';
            }
        }

        function getDominantColor(colorData) {
            const colors = {
                'Red': colorData.red_percent,
                'Yellow': colorData.yellow_percent,
                'Green': colorData.green_percent
            };
            return Object.keys(colors).reduce((a, b) => colors[a] > colors[b] ? a : b);
        }

        function getRipenessStatus(colorData, className) {
            if (className.toLowerCase() === 'apple') {
                if (colorData.red_percent > 50) return 'Ripe';
                if (colorData.green_percent > 40) return 'Unripe';
                return 'Partially Ripe';
            } else if (className.toLowerCase() === 'grape') {
                if (colorData.red_percent > 60) return 'Ripe';
                if (colorData.green_percent > 50) return 'Unripe';
                return 'Ripening';
            }
            return 'Unknown';
        }

        function updateParameter(parameter, value) {
            fetch('/api/update_parameter', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({parameter: parameter, value: value})
            });
        }

        function selectFruit(index) {
            fetch('/api/select_fruit', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({index: index})
            });
        }

        function exportData() {
            fetch('/api/export_data', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('Data exported successfully: ' + data.filename);
                } else {
                    alert('Export failed: ' + data.error);
                }
            });
        }

        function resetParameters() {
            fetch('/api/reset_parameters', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('Parameters reset to defaults');
                    updateStatus();
                }
            });
        }

        function showTab(tabName) {
            // Hide all tabs
            document.querySelectorAll('.tab-content').forEach(tab => {
                tab.classList.remove('active');
            });
            document.querySelectorAll('.tab-button').forEach(btn => {
                btn.classList.remove('active');
            });
            
            // Show selected tab
            document.getElementById(tabName + '-tab').classList.add('active');
            event.target.classList.add('active');
        }
    </script>
</body>
</html>'''
        
        with open(template_path, 'w') as f:
            f.write(html_content)