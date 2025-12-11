#!/usr/bin/env python3
"""
CLI Entry Point for Data Preparation Pipeline

This script provides a comprehensive CLI interface for the data preparation pipeline,
including dataset unzipping, pipeline execution, and statistics logging.
"""

import os
import sys
import zipfile
import argparse
import logging
from pathlib import Path
import json
from datetime import datetime

# Add src directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from data_prep import DataPrepPipeline


def setup_logging(log_level: str = "INFO", log_file: str = "pipeline.log"):
    """Setup logging configuration."""
    numeric_level = getattr(logging, log_level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f'Invalid log level: {log_level}')
    
    logging.basicConfig(
        level=numeric_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger(__name__)


def extract_zip(zip_path: str, extract_to: str) -> bool:
    """Extract ZIP file with error handling.
    
    Args:
        zip_path: Path to ZIP file
        extract_to: Directory to extract to
        
    Returns:
        Success status
    """
    try:
        extract_to = Path(extract_to)
        extract_to.mkdir(parents=True, exist_ok=True)
        
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
        
        logging.info(f"Extracted {zip_path} to {extract_to}")
        return True
        
    except Exception as e:
        logging.error(f"Failed to extract {zip_path}: {e}")
        return False


def find_files(directory: str, extensions: list) -> list:
    """Find files with specific extensions in directory.
    
    Args:
        directory: Directory to search
        extensions: List of file extensions (e.g., ['.tif', '.tiff'])
        
    Returns:
        List of found files
    """
    directory = Path(directory)
    files = []
    
    for ext in extensions:
        files.extend(directory.rglob(f"*{ext}"))
        files.extend(directory.rglob(f"*{ext.upper()}"))
    
    return sorted(files)


def validate_dataset_structure(data_dir: str) -> dict:
    """Validate the structure of extracted datasets.
    
    Args:
        data_dir: Directory containing extracted data
        
    Returns:
        Validation results
    """
    data_dir = Path(data_dir)
    results = {
        "valid": False,
        "orthophotos": [],
        "shapefiles": [],
        "structure": {}
    }
    
    # Look for common directory patterns
    patterns = {
        "orthophotos": ["orthophotos", "images", "tiffs", "rasters"],
        "shapefiles": ["shapefiles", "vectors", "polygons"]
    }
    
    for category, dirs in patterns.items():
        for pattern in dirs:
            found_dirs = [d for d in data_dir.iterdir() if d.is_dir() and pattern.lower() in d.name.lower()]
            if found_dirs:
                results["structure"][category] = found_dirs[0].name
                break
    
    # Find files
    if results["structure"].get("orthophotos"):
        ortho_dir = data_dir / results["structure"]["orthophotos"]
        results["orthophotos"] = find_files(str(ortho_dir), [".tif", ".tiff"])
    else:
        # Search entire directory
        results["orthophotos"] = find_files(str(data_dir), [".tif", ".tiff"])
    
    if results["structure"].get("shapefiles"):
        shp_dir = data_dir / results["structure"]["shapefiles"]
        results["shapefiles"] = find_files(str(shp_dir), [".shp"])
    else:
        results["shapefiles"] = find_files(str(data_dir), [".shp"])
    
    results["valid"] = len(results["orthophotos"]) > 0
    
    return results


def run_pipeline_with_config(args, logger) -> dict:
    """Run the data preparation pipeline with given configuration.
    
    Args:
        args: Parsed command line arguments
        logger: Logger instance
        
    Returns:
        Processing statistics
    """
    # Setup pipeline configuration
    config = {
        "orthophoto_dir": args.orthophoto_dir,
        "shapefile_dir": args.shapefile_dir,
        "output_dir": args.output_dir,
        "tile_size": args.tile_size,
        "stride": args.stride,
        "augment": args.augment
    }
    
    logger.info("Initializing Data Preparation Pipeline")
    pipeline = DataPrepPipeline(config)
    
    # Validate orthophoto directory
    if not Path(args.orthophoto_dir).exists():
        raise FileNotFoundError(f"Orthophoto directory not found: {args.orthophoto_dir}")
    
    orthophoto_files = list(Path(args.orthophoto_dir).glob("*.tif")) + list(Path(args.orthophoto_dir).glob("*.tiff"))
    
    if not orthophoto_files:
        raise ValueError(f"No orthophoto files (.tif/.tiff) found in {args.orthophoto_dir}")
    
    logger.info(f"Found {len(orthophoto_files)} orthophoto files")
    
    # Validate shapefile directory if provided
    if args.shapefile_dir:
        if not Path(args.shapefile_dir).exists():
            logger.warning(f"Shapefile directory not found: {args.shapefile_dir}")
            args.shapefile_dir = None
        else:
            shapefile_files = list(Path(args.shapefile_dir).glob("*.shp"))
            logger.info(f"Found {len(shapefile_files)} shapefile files")
    
    # Process dataset
    logger.info("Starting dataset processing...")
    stats = pipeline.process_dataset(
        args.orthophoto_dir,
        args.shapefile_dir,
        args.output_dir,
        args.tile_size,
        args.stride,
        args.augment
    )
    
    return stats


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Data Preparation Pipeline CLI - Process orthophotos and generate tiled datasets",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage with orthophoto directory
  python cli.py --orthophoto_dir ./orthophotos
  
  # With shapefile masks
  python cli.py --orthophoto_dir ./orthophotos --shapefile_dir ./shapefiles
  
  # Custom output and tile settings
  python cli.py --orthophoto_dir ./data --output_dir ./tiles --tile_size 512 --stride 256
  
  # With data augmentation
  python cli.py --orthophoto_dir ./data --augment
  
  # Process extracted ZIP datasets
  python cli.py --orthophoto_dir ./extracted/orthophotos --shapefile_dir ./extracted/shapefiles
        """
    )
    
    # Input arguments
    parser.add_argument("--orthophoto_dir", type=str, required=True,
                       help="Directory containing orthophoto GeoTIFF files")
    parser.add_argument("--shapefile_dir", type=str, default=None,
                       help="Directory containing CG shapefile files (optional)")
    
    # Processing arguments
    parser.add_argument("--output_dir", type=str, default="data/tiles",
                       help="Output directory for generated tiles (default: data/tiles)")
    parser.add_argument("--tile_size", type=int, default=256, choices=[256, 512],
                       help="Tile size for output images (default: 256)")
    parser.add_argument("--stride", type=int, default=128,
                       help="Stride for tiling (default: 128)")
    
    # Augmentation and processing options
    parser.add_argument("--augment", action="store_true",
                       help="Apply data augmentation to generated tiles")
    
    # ZIP processing arguments
    parser.add_argument("--orthophoto_zip", type=str, default=None,
                       help="Path to orthophoto ZIP file to extract and process")
    parser.add_argument("--shapefile_zip", type=str, default=None,
                       help="Path to shapefile ZIP file to extract and process")
    parser.add_argument("--extract_dir", type=str, default="extracted_data",
                       help="Directory for extracted ZIP files (default: extracted_data)")
    
    # Logging and output options
    parser.add_argument("--log_level", type=str, default="INFO",
                       choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                       help="Logging level (default: INFO)")
    parser.add_argument("--log_file", type=str, default="pipeline.log",
                       help="Log file path (default: pipeline.log)")
    parser.add_argument("--save_stats", type=str, default="processing_stats.json",
                       help="Path to save processing statistics (default: processing_stats.json)")
    parser.add_argument("--validate_only", action="store_true",
                       help="Only validate dataset structure without processing")
    
    args = parser.parse_args()
    
    # Setup logging
    logger = setup_logging(args.log_level, args.log_file)
    
    try:
        # Handle ZIP extraction if specified
        if args.orthophoto_zip or args.shapefile_zip:
            logger.info("Extracting ZIP files...")
            
            if args.orthophoto_zip:
                if not extract_zip(args.orthophoto_zip, args.extract_dir):
                    logger.error("Failed to extract orthophoto ZIP")
                    sys.exit(1)
            
            if args.shapefile_zip:
                if not extract_zip(args.shapefile_zip, args.extract_dir):
                    logger.error("Failed to extract shapefile ZIP")
                    sys.exit(1)
            
            # Update directories to extracted locations
            if args.orthophoto_zip and not args.shapefile_dir:
                # Try to auto-detect directory structure
                validation = validate_dataset_structure(args.extract_dir)
                
                if validation["valid"]:
                    if validation["orthophotos"]:
                        ortho_dir = Path(validation["orthophotos"][0]).parent
                        args.orthophoto_dir = str(ortho_dir)
                        logger.info(f"Auto-detected orthophoto directory: {args.orthophoto_dir}")
                    
                    if validation["shapefiles"]:
                        shp_dir = Path(validation["shapefiles"][0]).parent
                        args.shapefile_dir = str(shp_dir)
                        logger.info(f"Auto-detected shapefile directory: {args.shapefile_dir}")
                else:
                    logger.warning("Could not auto-detect dataset structure, using extract_dir")
                    args.orthophoto_dir = args.extract_dir
                    args.shapefile_dir = args.extract_dir
        
        # Validate dataset structure
        logger.info("Validating dataset structure...")
        validation = validate_dataset_structure(args.orthophoto_dir)
        
        if not validation["valid"]:
            logger.error("No valid orthophoto files found!")
            sys.exit(1)
        
        logger.info(f"Found {len(validation['orthophotos'])} orthophoto files")
        logger.info(f"Found {len(validation['shapefiles'])} shapefile files")
        
        if args.validate_only:
            logger.info("Validation complete. Exiting due to --validate_only flag.")
            sys.exit(0)
        
        # Run pipeline
        stats = run_pipeline_with_config(args, logger)
        
        # Log summary
        pipeline = DataPrepPipeline({})
        pipeline.log_summary_stats(stats)
        
        # Save statistics
        stats["metadata"] = {
            "timestamp": datetime.now().isoformat(),
            "args": vars(args),
            "validation": validation
        }
        
        with open(args.save_stats, 'w') as f:
            json.dump(stats, f, indent=2, default=str)
        
        logger.info(f"Processing statistics saved to {args.save_stats}")
        
        # Final success message
        print("\n" + "=" * 60)
        print("DATA PREPARATION PIPELINE COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print(f"Output directory: {args.output_dir}")
        print(f"Total tiles generated: {stats['total_tiles']}")
        print(f"Water tiles: {stats['water_tiles']}")
        print(f"Land tiles: {stats['land_tiles']}")
        print("=" * 60)
        
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Pipeline failed with error: {e}")
        logger.exception("Full traceback:")
        sys.exit(1)


if __name__ == "__main__":
    main()