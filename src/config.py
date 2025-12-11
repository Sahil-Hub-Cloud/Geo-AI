#!/usr/bin/env python3
"""
Configuration loader for the Data Preparation Pipeline

This module provides utilities for loading and managing configuration from various sources.
"""

import yaml
import json
import argparse
from pathlib import Path
from typing import Dict, Any, Optional


class ConfigLoader:
    """Load and manage configuration from YAML, JSON, or command-line arguments."""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self.default_config = self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Return default configuration values."""
        return {
            "orthophoto_dir": "./orthophotos",
            "shapefile_dir": "./shapefiles",
            "output_dir": "./data/tiles",
            "tile_size": 256,
            "stride": 128,
            "augment": False,
            "validation_split": 0.2,
            "random_seed": 42,
            "use_shapefile_masks": True,
            "ndwi_threshold": 0.0,
            "water_class_ratio": 0.1,
            "log_level": "INFO",
            "save_stats": True,
            "stats_file": "processing_stats.json",
            "num_workers": 4,
            "chunk_size": 100,
            "memory_limit_gb": 8,
            "skip_empty_tiles": True,
            "skip_low_variance_tiles": True,
            "min_tile_value": 0,
            "max_tile_value": 255,
            "augmentations": {
                "horizontal_flip": True,
                "vertical_flip": True,
                "random_rotation": True,
                "brightness_contrast": True,
                "hue_saturation_value": True,
                "gaussian_noise": True,
                "gaussian_blur": True
            }
        }
    
    def load_from_file(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from YAML or JSON file."""
        config_path = Path(config_path)
        
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_path, 'r') as f:
            if config_path.suffix.lower() in ['.yaml', '.yml']:
                return yaml.safe_load(f)
            elif config_path.suffix.lower() == '.json':
                return json.load(f)
            else:
                raise ValueError(f"Unsupported configuration file format: {config_path.suffix}")
    
    def load_from_args(self, args) -> Dict[str, Any]:
        """Load configuration from command-line arguments."""
        config = self.default_config.copy()
        
        # Map command-line arguments to config
        arg_mapping = {
            'orthophoto_dir': 'orthophoto_dir',
            'shapefile_dir': 'shapefile_dir',
            'output_dir': 'output_dir',
            'tile_size': 'tile_size',
            'stride': 'stride',
            'augment': 'augment',
            'log_level': 'log_level',
            'save_stats': 'save_stats',
            'stats_file': 'stats_file'
        }
        
        for arg_name, config_name in arg_mapping.items():
            if hasattr(args, arg_name) and getattr(args, arg_name) is not None:
                config[config_name] = getattr(args, arg_name)
        
        return config
    
    def merge_config(self, base_config: Dict[str, Any], 
                    override_config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge two configuration dictionaries."""
        result = base_config.copy()
        
        def deep_merge(base, override):
            for key, value in override.items():
                if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                    deep_merge(base[key], value)
                else:
                    base[key] = value
        
        deep_merge(result, override_config)
        return result
    
    def get_config(self, args=None, cli_args=None) -> Dict[str, Any]:
        """Get final configuration by merging sources."""
        config = self.default_config.copy()
        
        # Load from file if provided
        if self.config_path:
            try:
                file_config = self.load_from_file(self.config_path)
                config = self.merge_config(config, file_config)
            except Exception as e:
                print(f"Warning: Could not load config file {self.config_path}: {e}")
        
        # Override with CLI arguments
        if cli_args:
            cli_config = self.load_from_args(cli_args)
            config = self.merge_config(config, cli_config)
        
        return config
    
    def save_config(self, config: Dict[str, Any], output_path: str):
        """Save configuration to file."""
        output_path = Path(output_path)
        
        with open(output_path, 'w') as f:
            if output_path.suffix.lower() in ['.yaml', '.yml']:
                yaml.dump(config, f, default_flow_style=False, indent=2)
            elif output_path.suffix.lower() == '.json':
                json.dump(config, f, indent=2)
            else:
                raise ValueError(f"Unsupported output format: {output_path.suffix}")


def add_config_arguments(parser):
    """Add configuration arguments to an argparse parser."""
    # Input/Output paths
    parser.add_argument("--orthophoto_dir", type=str, help="Directory containing orthophoto GeoTIFFs")
    parser.add_argument("--shapefile_dir", type=str, help="Directory containing shapefiles")
    parser.add_argument("--output_dir", type=str, help="Output directory for tiles")
    
    # Processing parameters
    parser.add_argument("--tile_size", type=int, choices=[256, 512], help="Tile size")
    parser.add_argument("--stride", type=int, help="Stride for tiling")
    parser.add_argument("--augment", action="store_true", help="Apply data augmentation")
    
    # Configuration file
    parser.add_argument("--config", type=str, help="Path to configuration file")
    
    # Other options
    parser.add_argument("--log_level", type=str, choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--save_stats", action="store_true", help="Save processing statistics")
    parser.add_argument("--stats_file", type=str, help="Statistics output file")


def load_config_for_pipeline(args=None) -> Dict[str, Any]:
    """Convenience function to load configuration for the pipeline."""
    config_loader = ConfigLoader()
    
    if hasattr(args, 'config') and args.config:
        config_loader.config_path = args.config
    
    return config_loader.get_config(args=args)


# Example usage
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Configuration loader test")
    add_config_arguments(parser)
    args = parser.parse_args()
    
    config = load_config_for_pipeline(args)
    
    print("Loaded configuration:")
    print(json.dumps(config, indent=2))