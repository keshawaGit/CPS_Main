"""
YOLO inference service with thermal and color analysis
"""
import cv2
import numpy as np
import time
import threading
import queue
import datetime
from typing import Optional, List
import logging

from config.settings import (
    CONFIDENCE_THRESHOLD, NMS_THRESHOLD, MAX_DETECTIONS, 
    INFERENCE_SIZE, CLASS_NAMES, INFERENCE_QUEUE_SIZE, RESULTS_QUEUE_SIZE
)
from models.detection_result import (
    FruitDetection, AnalysisResults, FrameData, ThermalStats, FSTData, ColorData
)
from utils.thermal_analyzer import ThermalAnalyzer, FSTEstimator
from utils.color_quantifier import ColorQuantifier
from utils.system_monitor import SystemMonitor
from services.lora_send_from_detection import build_payload_from_detection, send_command, send_detection_over_lora

class InferenceService:
    """YOLO inference service with thermal and color analysis"""
    
    def __init__(self, model_path: str, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.model_path = model_path
        self.yolo_model = None
        self.fst_estimator = FSTEstimator(logger)
        self.color_quantifier = ColorQuantifier(logger)
        self.system_monitor = SystemMonitor()
        
        # Threading control
        self.inference_queue = queue.Queue(maxsize=INFERENCE_QUEUE_SIZE)
        self.results_queue = queue.Queue(maxsize=RESULTS_QUEUE_SIZE)
        self.stop_inference = threading.Event()
        self.inference_thread: Optional[threading.Thread] = None
        
        # Dynamic parameters
        self.confidence_threshold = CONFIDENCE_THRESHOLD
        self.nms_threshold = NMS_THRESHOLD
        
        # Statistics
        self.frames_processed = 0
        
        # LoRa automatic transmission
        self.auto_lora_enabled = False  # Can be toggled via web panel
        
    def initialize(self) -> bool:
        """
        Initialize YOLO model and start inference thread
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            from ultralytics import YOLO
            self.yolo_model = YOLO(self.model_path)
            self.logger.info(f"✓ YOLO model loaded: {self.model_path}")
            
            if hasattr(self.yolo_model, 'names'):
                self.logger.info(f"Model classes: {self.yolo_model.names}")
            
            # Start inference thread
            self.inference_thread = threading.Thread(
                target=self._inference_worker, 
                daemon=True
            )
            self.inference_thread.start()
            self.logger.info("✓ Inference service started")
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ YOLO model loading failed: {e}")
            return False
    
    def submit_frame(self, frame_data: FrameData) -> bool:
        """
        Submit frame for inference processing
        
        Args:
            frame_data: FrameData object with RGB and thermal frames
            
        Returns:
            True if frame was queued, False if queue is full
        """
        try:
            # Resize frames for inference
            inference_rgb = cv2.resize(frame_data.rgb_frame, (INFERENCE_SIZE, INFERENCE_SIZE))
            inference_thermal = cv2.resize(frame_data.thermal_frame, (INFERENCE_SIZE, INFERENCE_SIZE))
            
            inference_frame_data = FrameData(
                rgb_frame=inference_rgb,
                thermal_frame=inference_thermal,
                frame_id=frame_data.frame_id
            )
            
            self.inference_queue.put_nowait(inference_frame_data)
            return True
            
        except queue.Full:
            return False
        except Exception as e:
            self.logger.error(f"Error submitting frame: {e}")
            return False
    
    def get_results(self) -> Optional[AnalysisResults]:
        """
        Get latest analysis results
        
        Returns:
            AnalysisResults object or None if no results available
        """
        try:
            # Get most recent result, discarding older ones
            latest_result = None
            while True:
                try:
                    latest_result = self.results_queue.get_nowait()
                except queue.Empty:
                    break
            return latest_result
            
        except Exception as e:
            self.logger.error(f"Error getting results: {e}")
            return None
    
    def update_confidence_threshold(self, threshold: float) -> None:
        """Update confidence threshold"""
        self.confidence_threshold = max(0.0, min(1.0, threshold))
    
    def update_nms_threshold(self, threshold: float) -> None:
        """Update NMS threshold"""
        self.nms_threshold = max(0.0, min(1.0, threshold))
    
    def _inference_worker(self) -> None:
        """Main inference worker thread"""
        self.logger.info("✓ Starting inference worker thread")
        
        while not self.stop_inference.is_set():
            try:
                # Check system health
                status = self.system_monitor.update()
                if status.is_overloaded():
                    self.logger.warning(
                        f"⚠ System overloaded! CPU:{status.cpu_usage:.1f}% "
                        f"Mem:{status.memory_usage:.1f}% Temp:{status.temperature:.1f}°C"
                    )
                    time.sleep(2)
                    continue
                
                # Get frame for processing
                try:
                    frame_data = self.inference_queue.get(timeout=2.0)
                    if frame_data is None:
                        continue
                except queue.Empty:
                    continue
                
                # Process frame
                results = self._process_frame(frame_data, status)
                if results:
                    # Send automatic LoRa transmission if enabled and fruits detected
                    if self.auto_lora_enabled and results.detections:
                        self._send_auto_lora_transmission(results)
                    
                    self._put_results(results)
                
                self.inference_queue.task_done()
                time.sleep(0.1)  # Small delay to prevent overload
                
            except Exception as e:
                self.logger.error(f"Inference worker error: {e}")
                time.sleep(1)
                continue
        
        self.logger.info("✓ Inference worker thread stopped")
    
    def _process_frame(self, frame_data: FrameData, system_status) -> Optional[AnalysisResults]:
        """Process a single frame through the inference pipeline"""
        self.frames_processed += 1
        
        if self.frames_processed <= 3:
            self.logger.info(f"Processing frame {self.frames_processed} for fruit detection...")
        
        inference_start = time.time()
        
        # Run YOLO inference
        try:
            results = self.yolo_model(
                frame_data.rgb_frame,
                conf=self.confidence_threshold,
                iou=self.nms_threshold,
                verbose=False,
                device='cpu',
                half=False,
                augment=False,
                max_det=MAX_DETECTIONS,
                imgsz=INFERENCE_SIZE
            )
        except Exception as e:
            self.logger.error(f"YOLO inference failed: {e}")
            return None
        
        inference_time = (time.time() - inference_start) * 1000
        
        # Process detections
        detections = []
        apple_count = 0
        grape_count = 0
        total_raw_detections = 0
        
        for result in results:
            if result.boxes is not None:
                boxes = result.boxes
                total_raw_detections = len(boxes)
                
                for i, box in enumerate(boxes):
                    detection = self._process_detection(
                        box, result, i, frame_data.rgb_frame, frame_data.thermal_frame
                    )
                    
                    if detection:
                        detections.append(detection)
                        
                        if "apple" in detection.class_name.lower():
                            apple_count += 1
                        elif "grape" in detection.class_name.lower():
                            grape_count += 1
        
        # Limit detections and recalculate counts
        if len(detections) > MAX_DETECTIONS:
            detections = sorted(detections, key=lambda x: x.confidence, reverse=True)[:MAX_DETECTIONS]
            apple_count = sum(1 for d in detections if "apple" in d.class_name.lower())
            grape_count = sum(1 for d in detections if "grape" in d.class_name.lower())
        
        # Create fruit mask
        fruit_mask = ThermalAnalyzer.create_fruit_mask(frame_data.rgb_frame.shape, detections)
        
        if self.frames_processed <= 3:
            self.logger.info(
                f"Processed: {total_raw_detections} raw -> {len(detections)} valid -> "
                f"{apple_count} apples, {grape_count} grapes"
            )
        
        return AnalysisResults(
            frame_id=frame_data.frame_id,
            detections=detections,
            apple_count=apple_count,
            grape_count=grape_count,
            inference_time=inference_time,
            total_raw_detections=total_raw_detections,
            fruit_mask=fruit_mask,
            cpu_usage=system_status.cpu_usage,
            memory_usage=system_status.memory_usage,
            temperature=system_status.temperature
        )
    
    def _process_detection(self, box, result, index: int, 
                          rgb_frame: np.ndarray, thermal_frame: np.ndarray) -> Optional[FruitDetection]:
        """Process individual detection box"""
        try:
            confidence = float(box.conf[0].cpu().numpy())
            
            if confidence < self.confidence_threshold:
                return None
            
            class_id = int(box.cls[0].cpu().numpy())
            x1, y1, x2, y2 = map(int, box.xyxy[0].cpu().numpy())
            
            # Validate bounding box
            if x2 <= x1 or y2 <= y1:
                return None
            
            # Get segmentation mask if available
            segmentation_mask = None
            if hasattr(result, 'masks') and result.masks is not None and index < len(result.masks):
                try:
                    seg_mask = result.masks.data[index].cpu().numpy()
                    segmentation_mask = seg_mask
                except Exception:
                    segmentation_mask = None
            
            # Scale coordinates to thermal frame size
            scale_x = thermal_frame.shape[1] / rgb_frame.shape[1]
            scale_y = thermal_frame.shape[0] / rgb_frame.shape[0]
            
            thermal_bbox = (
                int(x1 * scale_x), int(y1 * scale_y),
                int(x2 * scale_x), int(y2 * scale_y)
            )
            
            # Get class name
            class_name = "unknown"
            if hasattr(self.yolo_model, 'names') and class_id in self.yolo_model.names:
                class_name = self.yolo_model.names[class_id]
            elif 0 <= class_id < len(CLASS_NAMES):
                class_name = CLASS_NAMES[class_id]
            
            # Only accept apple/grape
            if class_name.lower() not in ['apple', 'grape']:
                return None
            
            # Extract thermal data
            if segmentation_mask is not None:
                thermal_stats = ThermalAnalyzer.extract_fruit_temperature_with_mask(
                    thermal_frame, thermal_bbox, segmentation_mask, scale_x, scale_y
                )
            else:
                thermal_stats = ThermalAnalyzer.extract_fruit_temperature(
                    thermal_frame, thermal_bbox
                )
            
            # Calculate FST and color analysis
            fst_data = None
            color_data = None
            
            # Create mask for analysis (use segmentation mask or create from bounding box)
            analysis_mask = None
            if segmentation_mask is not None:
                # Use segmentation mask if available
                mask_resized = cv2.resize(segmentation_mask.astype(np.uint8), 
                                        (INFERENCE_SIZE, INFERENCE_SIZE))
                analysis_mask = (mask_resized > 0.5).astype(np.uint8) * 255
                self.logger.debug(f"Using segmentation mask for {class_name} analysis")
            else:
                # Create rectangular mask from bounding box
                analysis_mask = np.zeros((INFERENCE_SIZE, INFERENCE_SIZE), dtype=np.uint8)
                # Scale bounding box to inference size
                scale_factor = INFERENCE_SIZE / max(rgb_frame.shape[0], rgb_frame.shape[1])
                bbox_x1 = int(x1 * scale_factor)
                bbox_y1 = int(y1 * scale_factor)
                bbox_x2 = int(x2 * scale_factor)
                bbox_y2 = int(y2 * scale_factor)
                
                # Ensure coordinates are within bounds
                bbox_x1 = max(0, min(bbox_x1, INFERENCE_SIZE-1))
                bbox_y1 = max(0, min(bbox_y1, INFERENCE_SIZE-1))
                bbox_x2 = max(bbox_x1+1, min(bbox_x2, INFERENCE_SIZE))
                bbox_y2 = max(bbox_y1+1, min(bbox_y2, INFERENCE_SIZE))
                
                analysis_mask[bbox_y1:bbox_y2, bbox_x1:bbox_x2] = 255
                self.logger.debug(f"Created bounding box mask for {class_name}: {bbox_x1},{bbox_y1} to {bbox_x2},{bbox_y2}")
            
            if analysis_mask is not None:
                try:
                    # FST estimation
                    fst_data = self.fst_estimator.estimate_fst(analysis_mask, thermal_frame)
                    
                    # Color quantification with proper mask
                    color_data = self.color_quantifier.process_fruit_image(rgb_frame, analysis_mask, class_name)
                    
                    # Log color analysis results for debugging
                    if color_data:
                        total_coverage = color_data.red_percent + color_data.yellow_percent + color_data.green_percent
                        self.logger.info(f"Color analysis for {class_name}: R={color_data.red_percent:.1f}% Y={color_data.yellow_percent:.1f}% G={color_data.green_percent:.1f}% (total={total_coverage:.1f}%)")
                        
                        if total_coverage < 10.0:
                            self.logger.warning(f"Low color coverage ({total_coverage:.1f}%) for {class_name} - check mask quality")
                    
                except Exception as e:
                    self.logger.error(f"Error in FST/Color analysis for {class_name}: {e}")
                    import traceback
                    self.logger.error(traceback.format_exc())
            
            return FruitDetection(
                bbox=(x1, y1, x2, y2),
                thermal_bbox=thermal_bbox,
                confidence=confidence,
                class_id=class_id,
                class_name=class_name,
                thermal_stats=thermal_stats,
                segmentation_mask=segmentation_mask,
                fst_data=fst_data,
                color_data=color_data
            )
            
        except Exception as e:
            self.logger.error(f"Error processing detection: {e}")
            return None
    
    def _put_results(self, results: AnalysisResults) -> None:
        """Put results in queue, replacing old ones if full"""
        try:
            self.results_queue.put_nowait(results)
        except queue.Full:
            try:
                # Remove old result and add new one
                self.results_queue.get_nowait()
                self.results_queue.put_nowait(results)
            except queue.Empty:
                pass
    
    def get_statistics(self) -> dict:
        """Get inference statistics"""
        return {
            'frames_processed': self.frames_processed,
            'confidence_threshold': self.confidence_threshold,
            'nms_threshold': self.nms_threshold,
            'auto_lora_enabled': self.auto_lora_enabled,
            'queue_sizes': {
                'inference': self.inference_queue.qsize(),
                'results': self.results_queue.qsize()
            }
        }
    
    def _send_auto_lora_transmission(self, results: AnalysisResults) -> None:
        """Send automatic LoRa transmission for detected fruits"""
        try:
            # Send data for each detection
            for i, detection in enumerate(results.detections):
                if detection.fst_data and detection.color_data:
                    try:
                        # Generate a unique image ID for each detection
                        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                        image_id = f"AUTO_{timestamp}_{i:02d}"
                        
                        # Use the existing send_detection_over_lora function
                        success = send_detection_over_lora(detection, image_id)
                        
                        if success:
                            self.logger.info(f"✅ Auto LoRa sent for {detection.class_name} (ID: {image_id})")
                        else:
                            self.logger.warning(f"⚠️ Auto LoRa transmission may have failed for {detection.class_name} (ID: {image_id})")
                            
                    except Exception as transmission_error:
                        self.logger.error(f"❌ Error sending auto LoRa for {detection.class_name}: {transmission_error}")
                        
                    time.sleep(1.0)  # Delay between transmissions to avoid overwhelming the network
                    
        except Exception as e:
            self.logger.error(f"Error in automatic LoRa transmission: {e}")
    
    def set_auto_lora(self, enabled: bool) -> None:
        """Enable or disable automatic LoRa transmission"""
        self.auto_lora_enabled = enabled
        self.logger.info(f"Automatic LoRa transmission {'enabled' if enabled else 'disabled'}")
    
    def get_auto_lora_status(self) -> bool:
        """Get current automatic LoRa transmission status"""
        return self.auto_lora_enabled
    
    def stop(self) -> None:
        """Stop inference service"""
        self.stop_inference.set()
        if self.inference_thread and self.inference_thread.is_alive():
            self.inference_thread.join(timeout=5.0)
        self.logger.info("✓ Inference service stopped")