#!/usr/bin/env python3
"""
Data analysis utility for fruit detection logs
"""
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
import os
from typing import Dict, List, Optional
import logging

class FruitDataAnalyzer:
    """Analyze logged fruit detection data"""
    
    def __init__(self, csv_file_path: str, logger: Optional[logging.Logger] = None):
        self.csv_file = csv_file_path
        self.logger = logger or logging.getLogger(__name__)
        self.df = None
        
        # Load data
        self.load_data()
    
    def load_data(self) -> bool:
        """Load CSV data into pandas DataFrame"""
        try:
            if not os.path.exists(self.csv_file):
                self.logger.error(f"CSV file not found: {self.csv_file}")
                return False
            
            self.df = pd.read_csv(self.csv_file)
            
            # Convert DateTime column
            self.df['DateTime'] = pd.to_datetime(self.df['DateTime'])
            
            # Add derived columns
            self.df['Date'] = self.df['DateTime'].dt.date
            self.df['Hour'] = self.df['DateTime'].dt.hour
            self.df['DayOfWeek'] = self.df['DateTime'].dt.day_name()
            
            # Calculate temperature range
            self.df['ThermalRange_C'] = self.df['ThermalMax_C'] - self.df['ThermalMin_C']
            
            # Calculate total color percentage
            self.df['TotalColorPercent'] = (self.df['RedPercent'] + 
                                          self.df['YellowPercent'] + 
                                          self.df['GreenPercent'])
            
            self.logger.info(f"✓ Loaded {len(self.df)} records from {self.csv_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load data: {e}")
            return False
    
    def get_summary_stats(self) -> Dict:
        """Get summary statistics"""
        if self.df is None:
            return {}
        
        try:
            stats = {
                'total_records': len(self.df),
                'date_range': {
                    'start': self.df['DateTime'].min(),
                    'end': self.df['DateTime'].max(),
                    'days': (self.df['DateTime'].max() - self.df['DateTime'].min()).days + 1
                },
                'fruit_types': self.df['FruitType'].value_counts().to_dict(),
                'temperature_stats': {
                    'min_temp': self.df['ThermalMin_C'].min(),
                    'max_temp': self.df['ThermalMax_C'].max(),
                    'avg_temp': self.df['ThermalAvg_C'].mean(),
                    'fst_avg': self.df['FST_C'].mean() if 'FST_C' in self.df.columns else None
                },
                'confidence_stats': {
                    'min': self.df['Confidence'].min(),
                    'max': self.df['Confidence'].max(),
                    'mean': self.df['Confidence'].mean()
                },
                'dominant_colors': self.df['DominantColor'].value_counts().to_dict() if 'DominantColor' in self.df.columns else {}
            }
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to calculate summary stats: {e}")
            return {}
    
    def analyze_temperature_patterns(self) -> Dict:
        """Analyze temperature patterns"""
        if self.df is None:
            return {}
        
        try:
            patterns = {}
            
            # Temperature by fruit type
            patterns['temp_by_fruit'] = self.df.groupby('FruitType').agg({
                'ThermalMin_C': ['mean', 'std'],
                'ThermalAvg_C': ['mean', 'std'], 
                'ThermalMax_C': ['mean', 'std'],
                'FST_C': ['mean', 'std']
            }).round(2)
            
            # Temperature by time of day
            patterns['temp_by_hour'] = self.df.groupby('Hour')['ThermalAvg_C'].mean()
            
            # Temperature trends over time
            daily_temps = self.df.groupby('Date').agg({
                'ThermalAvg_C': 'mean',
                'FST_C': 'mean'
            })
            patterns['daily_trends'] = daily_temps
            
            return patterns
            
        except Exception as e:
            self.logger.error(f"Failed to analyze temperature patterns: {e}")
            return {}
    
    def analyze_color_patterns(self) -> Dict:
        """Analyze color distribution patterns"""
        if self.df is None:
            return {}
        
        try:
            patterns = {}
            
            # Color distribution by fruit type
            color_cols = ['RedPercent', 'YellowPercent', 'GreenPercent']
            patterns['color_by_fruit'] = self.df.groupby('FruitType')[color_cols].mean().round(1)
            
            # Correlation between colors and temperature
            patterns['color_temp_correlation'] = self.df[color_cols + ['ThermalAvg_C', 'FST_C']].corr().round(3)
            
            # Color distribution over time
            patterns['color_trends'] = self.df.groupby('Date')[color_cols].mean()
            
            return patterns
            
        except Exception as e:
            self.logger.error(f"Failed to analyze color patterns: {e}")
            return {}
    
    def create_visualizations(self, output_dir: str = "analysis_plots") -> List[str]:
        """Create visualization plots"""
        if self.df is None:
            return []
        
        try:
            os.makedirs(output_dir, exist_ok=True)
            created_files = []
            
            # Set style
            plt.style.use('seaborn-v0_8')
            sns.set_palette("husl")
            
            # 1. Temperature distribution by fruit type
            plt.figure(figsize=(12, 8))
            
            plt.subplot(2, 2, 1)
            sns.boxplot(data=self.df, x='FruitType', y='ThermalAvg_C')
            plt.title('Temperature Distribution by Fruit Type')
            plt.ylabel('Average Temperature (°C)')
            
            plt.subplot(2, 2, 2)
            sns.boxplot(data=self.df, x='FruitType', y='FST_C')
            plt.title('FST Distribution by Fruit Type')
            plt.ylabel('FST (°C)')
            
            # 3. Color distribution
            plt.subplot(2, 2, 3)
            color_data = self.df[['RedPercent', 'YellowPercent', 'GreenPercent']].mean()
            plt.pie(color_data.values, labels=color_data.index, autopct='%1.1f%%')
            plt.title('Overall Color Distribution')
            
            # 4. Detection confidence
            plt.subplot(2, 2, 4)
            sns.histplot(data=self.df, x='Confidence', bins=20)
            plt.title('Detection Confidence Distribution')
            plt.xlabel('Confidence Score')
            
            plt.tight_layout()
            file1 = os.path.join(output_dir, 'fruit_analysis_overview.png')
            plt.savefig(file1, dpi=150, bbox_inches='tight')
            plt.close()
            created_files.append(file1)
            
            # 2. Time series analysis
            if len(self.df['Date'].unique()) > 1:
                plt.figure(figsize=(15, 10))
                
                # Daily detection counts
                plt.subplot(3, 1, 1)
                daily_counts = self.df.groupby(['Date', 'FruitType']).size().unstack(fill_value=0)
                daily_counts.plot(kind='bar', stacked=True)
                plt.title('Daily Detection Counts by Fruit Type')
                plt.ylabel('Number of Detections')
                plt.xticks(rotation=45)
                
                # Daily average temperatures
                plt.subplot(3, 1, 2)
                daily_temps = self.df.groupby('Date')['ThermalAvg_C'].mean()
                daily_temps.plot(kind='line', marker='o')
                plt.title('Daily Average Temperature Trends')
                plt.ylabel('Temperature (°C)')
                
                # Hourly patterns
                plt.subplot(3, 1, 3)
                hourly_counts = self.df.groupby('Hour').size()
                hourly_counts.plot(kind='bar')
                plt.title('Detection Patterns by Hour of Day')
                plt.xlabel('Hour')
                plt.ylabel('Number of Detections')
                
                plt.tight_layout()
                file2 = os.path.join(output_dir, 'time_series_analysis.png')
                plt.savefig(file2, dpi=150, bbox_inches='tight')
                plt.close()
                created_files.append(file2)
            
            # 3. Color analysis
            plt.figure(figsize=(12, 8))
            
            # Color by fruit type
            plt.subplot(2, 2, 1)
            color_by_fruit = self.df.groupby('FruitType')[['RedPercent', 'YellowPercent', 'GreenPercent']].mean()
            color_by_fruit.plot(kind='bar')
            plt.title('Average Color Distribution by Fruit Type')
            plt.ylabel('Percentage')
            plt.legend(['Red', 'Yellow', 'Green'])
            plt.xticks(rotation=45)
            
            # Dominant color distribution
            plt.subplot(2, 2, 2)
            if 'DominantColor' in self.df.columns:
                dom_colors = self.df['DominantColor'].value_counts()
                plt.pie(dom_colors.values, labels=dom_colors.index, autopct='%1.1f%%')
                plt.title('Dominant Color Distribution')
            
            # Color vs temperature correlation
            plt.subplot(2, 2, 3)
            sns.scatterplot(data=self.df, x='ThermalAvg_C', y='RedPercent', hue='FruitType')
            plt.title('Red Percentage vs Temperature')
            
            plt.subplot(2, 2, 4)
            sns.scatterplot(data=self.df, x='ThermalAvg_C', y='GreenPercent', hue='FruitType')
            plt.title('Green Percentage vs Temperature')
            
            plt.tight_layout()
            file3 = os.path.join(output_dir, 'color_analysis.png')
            plt.savefig(file3, dpi=150, bbox_inches='tight')
            plt.close()
            created_files.append(file3)
            
            self.logger.info(f"✓ Created {len(created_files)} visualization files in {output_dir}")
            return created_files
            
        except Exception as e:
            self.logger.error(f"Failed to create visualizations: {e}")
            return []
    
    def export_summary_report(self, output_file: str = "fruit_analysis_report.txt") -> str:
        """Export a comprehensive summary report"""
        try:
            stats = self.get_summary_stats()
            temp_patterns = self.analyze_temperature_patterns()
            color_patterns = self.analyze_color_patterns()
            
            with open(output_file, 'w') as f:
                f.write("="*60 + "\n")
                f.write("FRUIT DETECTION ANALYSIS REPORT\n")
                f.write("="*60 + "\n")
                f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Data file: {self.csv_file}\n\n")
                
                # Summary statistics
                f.write("SUMMARY STATISTICS\n")
                f.write("-"*30 + "\n")
                f.write(f"Total Records: {stats.get('total_records', 0)}\n")
                f.write(f"Date Range: {stats.get('date_range', {}).get('start')} to {stats.get('date_range', {}).get('end')}\n")
                f.write(f"Days of Data: {stats.get('date_range', {}).get('days', 0)}\n\n")
                
                # Fruit type breakdown
                f.write("FRUIT TYPE BREAKDOWN\n")
                f.write("-"*30 + "\n")
                for fruit_type, count in stats.get('fruit_types', {}).items():
                    percentage = (count / stats.get('total_records', 1)) * 100
                    f.write(f"{fruit_type}: {count} ({percentage:.1f}%)\n")
                f.write("\n")
                
                # Temperature statistics
                temp_stats = stats.get('temperature_stats', {})
                f.write("TEMPERATURE ANALYSIS\n")
                f.write("-"*30 + "\n")
                f.write(f"Temperature Range: {temp_stats.get('min_temp', 0):.1f}°C to {temp_stats.get('max_temp', 0):.1f}°C\n")
                f.write(f"Average Temperature: {temp_stats.get('avg_temp', 0):.1f}°C\n")
                if temp_stats.get('fst_avg'):
                    f.write(f"Average FST: {temp_stats.get('fst_avg', 0):.1f}°C\n")
                f.write("\n")
                
                # Confidence statistics
                conf_stats = stats.get('confidence_stats', {})
                f.write("DETECTION CONFIDENCE\n")
                f.write("-"*30 + "\n")
                f.write(f"Confidence Range: {conf_stats.get('min', 0):.3f} to {conf_stats.get('max', 0):.3f}\n")
                f.write(f"Average Confidence: {conf_stats.get('mean', 0):.3f}\n\n")
                
                # Color analysis
                f.write("COLOR ANALYSIS\n")
                f.write("-"*30 + "\n")
                for color, count in stats.get('dominant_colors', {}).items():
                    percentage = (count / stats.get('total_records', 1)) * 100
                    f.write(f"Dominant {color}: {count} ({percentage:.1f}%)\n")
                f.write("\n")
                
                f.write("="*60 + "\n")
            
            self.logger.info(f"✓ Exported summary report to {output_file}")
            return output_file
            
        except Exception as e:
            self.logger.error(f"Failed to export summary report: {e}")
            return ""

def analyze_fruit_data(csv_file: str, output_dir: str = "analysis_output"):
    """Convenience function to run complete analysis"""
    try:
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Initialize analyzer
        analyzer = FruitDataAnalyzer(csv_file)
        
        if analyzer.df is None:
            print("❌ Failed to load data")
            return
        
        print(f"📊 Analyzing {len(analyzer.df)} fruit detection records...")
        
        # Generate summary report
        report_file = os.path.join(output_dir, "analysis_report.txt")
        analyzer.export_summary_report(report_file)
        
        # Create visualizations
        plot_dir = os.path.join(output_dir, "plots")
        created_plots = analyzer.create_visualizations(plot_dir)
        
        # Print summary
        stats = analyzer.get_summary_stats()
        print("\n" + "="*50)
        print("📈 ANALYSIS COMPLETE")
        print("="*50)
        print(f"Total Records: {stats.get('total_records', 0)}")
        print(f"Fruit Types: {list(stats.get('fruit_types', {}).keys())}")
        print(f"Date Range: {stats.get('date_range', {}).get('days', 0)} days")
        print(f"Report: {report_file}")
        print(f"Plots: {len(created_plots)} files in {plot_dir}")
        print("="*50)
        
    except Exception as e:
        print(f"❌ Analysis failed: {e}")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python data_analysis.py <csv_file> [output_dir]")
        print("Example: python data_analysis.py data/fruit_data/fruit_analysis_log.csv")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "analysis_output"
    
    analyze_fruit_data(csv_file, output_dir)