#!/usr/bin/env python3
"""
Demo script for the Data Preparation Pipeline

This script demonstrates how to use the data preparation pipeline with sample configurations.
"""

import os
import sys
from pathlib import Path

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from data_prep import DataPrepPipeline


def demo_basic_usage():
    """Demonstrate basic usage of the pipeline."""
    print("=" * 60)
    print("DEMO: Basic Data Preparation Pipeline Usage")
    print("=" * 60)
    
    # Configuration
    config = {
        "orthophoto_dir": "./demo_orthophotos",  # Replace with actual path
        "shapefile_dir": "./demo_shapefiles",    # Replace with actual path
        "output_dir": "./demo_output",
        "tile_size": 256,
        "stride": 128,
        "augment": False
    }
    
    print("Configuration:")
    for key, value in config.items():
        print(f"  {key}: {value}")
    
    print("\nTo run this demo:")
    print("1. Place your orthophoto GeoTIFF files in ./demo_orthophotos")
    print("2. Place your shapefile files in ./demo_shapefiles (optional)")
    print("3. Run: python demo.py --orthophoto_dir ./demo_orthophotos --shapefile_dir ./demo_shapefiles")
    
    # Check if demo directories exist
    if not Path(config["orthophoto_dir"]).exists():
        print(f"\n⚠️  Demo directory {config['orthophoto_dir']} not found.")
        print("   Creating sample directories for demonstration...")
        Path(config["orthophoto_dir"]).mkdir(parents=True, exist_ok=True)
        Path(config["shapefile_dir"]).mkdir(parents=True, exist_ok=True)
        print(f"   ✓ Created {config['orthophoto_dir']} and {config['shapefile_dir']}")
        print("   Please add your GeoTIFF and shapefile files to these directories.")


def demo_advanced_usage():
    """Demonstrate advanced usage with custom parameters."""
    print("\n" + "=" * 60)
    print("DEMO: Advanced Configuration Examples")
    print("=" * 60)
    
    # Example configurations for different use cases
    examples = {
        "High resolution (512x512 tiles)": {
            "orthophoto_dir": "./high_res_data",
            "output_dir": "./high_res_tiles",
            "tile_size": 512,
            "stride": 256,
            "augment": True
        },
        "Fast processing (large stride)": {
            "orthophoto_dir": "./orthophotos",
            "output_dir": "./fast_tiles",
            "tile_size": 256,
            "stride": 256,
            "augment": False
        },
        "NDWI only (no shapefiles)": {
            "orthophoto_dir": "./orthophotos",
            "output_dir": "./ndwi_tiles",
            "tile_size": 256,
            "stride": 128,
            "augment": False
        }
    }
    
    for description, config in examples.items():
        print(f"\n{description}:")
        for key, value in config.items():
            print(f"  {key}: {value}")


def demo_command_line_usage():
    """Show command-line usage examples."""
    print("\n" + "=" * 60)
    print("DEMO: Command Line Usage Examples")
    print("=" * 60)
    
    examples = [
        {
            "description": "Basic usage",
            "command": "python cli.py --orthophoto_dir ./orthophotos"
        },
        {
            "description": "With shapefile masks",
            "command": "python cli.py --orthophoto_dir ./orthophotos --shapefile_dir ./shapefiles"
        },
        {
            "description": "Custom tile size and stride",
            "command": "python cli.py --orthophoto_dir ./data --tile_size 512 --stride 256"
        },
        {
            "description": "With data augmentation",
            "command": "python cli.py --orthophoto_dir ./data --augment"
        },
        {
            "description": "Process ZIP files directly",
            "command": "python cli.py --orthophoto_zip ./orthophotos.zip --shapefile_zip ./shapefiles.zip"
        },
        {
            "description": "Custom output directory",
            "command": "python cli.py --orthophoto_dir ./data --output_dir ./custom_tiles"
        }
    ]
    
    for example in examples:
        print(f"\n{example['description']}:")
        print(f"  {example['command']}")


def demo_colab_usage():
    """Show Google Colab usage instructions."""
    print("\n" + "=" * 60)
    print("DEMO: Google Colab Usage")
    print("=" * 60)
    
    print("""
1. Upload the notebook to Google Colab:
   - Go to https://colab.research.google.com/
   - Upload the 'colab_data_prep.ipynb' file

2. Upload your dataset ZIP files to Colab:
   - Use the file browser on the left side
   - Upload orthophotos.zip and shapefiles.zip (if available)

3. Configure the notebook:
   - Update the file paths in the configuration cell
   - Set your preferred tile size and stride

4. Run all cells in sequence:
   - Click "Runtime" → "Run all"
   - Or use Ctrl+F9

5. Download your processed dataset:
   - The notebook will create a ZIP file
   - Download it from the file browser
""")


def validate_installation():
    """Validate that all dependencies are installed."""
    print("\n" + "=" * 60)
    print("DEMO: Installation Validation")
    print("=" * 60)
    
    required_packages = [
        "rasterio",
        "geopandas", 
        "shapely",
        "numpy",
        "torch",
        "PIL",
        "albumentations",
        "tqdm"
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✓ {package}")
        except ImportError:
            print(f"✗ {package} - NOT INSTALLED")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  Missing packages: {', '.join(missing_packages)}")
        print("Install them with: pip install -r requirements.txt")
    else:
        print("\n✓ All required packages are installed!")


def main():
    """Main demo function."""
    print("Data Preparation Pipeline - Demo Script")
    print("=" * 60)
    
    # Validate installation
    validate_installation()
    
    # Show basic usage
    demo_basic_usage()
    
    # Show advanced usage
    demo_advanced_usage()
    
    # Show command-line examples
    demo_command_line_usage()
    
    # Show Colab usage
    demo_colab_usage()
    
    print("\n" + "=" * 60)
    print("DEMO COMPLETE")
    print("=" * 60)
    print("For more information, see README.md")


if __name__ == "__main__":
    main()