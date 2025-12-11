"""
Data Preparation Pipeline for Orthophoto and Mask Generation

This module provides a comprehensive pipeline for:
- Ingesting orthophoto GeoTIFFs and normalizing to RGB tensors
- Loading CG shapefiles and creating binary masks
- Generating tiled datasets with augmentation
- Supporting both shapefile-based and NDWI-based mask generation
"""

import os
import logging
import argparse
from pathlib import Path
from typing import Tuple, List, Optional, Dict, Any
import warnings

import numpy as np
import rasterio
from rasterio.windows import Window
from rasterio.transform import from_bounds
from rasterio.features import rasterize
import geopandas as gpd
from shapely.geometry import box
import torch
from torch.utils.data import Dataset
import torchvision.transforms as transforms
from PIL import Image
import albumentations as A
from albumentations.pytorch import ToTensorV2

warnings.filterwarnings("ignore")


class OrthophotoDataset(Dataset):
    """Dataset class for orthophoto tiles with corresponding masks."""
    
    def __init__(self, image_dir: str, mask_dir: str, transform=None):
        self.image_dir = Path(image_dir)
        self.mask_dir = Path(mask_dir)
        self.transform = transform
        self.images = sorted([f for f in self.image_dir.glob("*.tif") if f.is_file()])
        
    def __len__(self):
        return len(self.images)
    
    def __getitem__(self, idx):
        img_path = self.images[idx]
        mask_path = self.mask_dir / f"{img_path.stem}_mask.tif"
        
        # Load image
        with rasterio.open(img_path) as src:
            image = src.read([1, 2, 3])  # Read RGB bands
            image = np.transpose(image, (1, 2, 0))  # HWC format
        
        # Load mask
        if mask_path.exists():
            with rasterio.open(mask_path) as src:
                mask = src.read(1)
            mask = (mask > 0).astype(np.uint8)  # Binary mask
        else:
            mask = np.zeros(image.shape[:2], dtype=np.uint8)
        
        if self.transform:
            transformed = self.transform(image=image, mask=mask)
            image = transformed['image']
            mask = transformed['mask']
        
        return image, mask


class DataPrepPipeline:
    """Main data preparation pipeline for orthophoto processing."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.setup_logging()
        
    def setup_logging(self):
        """Setup logging configuration."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('data_prep.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def normalize_orthophoto(self, image: np.ndarray) -> np.ndarray:
        """Normalize orthophoto to RGB tensor.
        
        Args:
            image: Input image array (H, W, C) or (C, H, W)
            
        Returns:
            Normalized RGB image as uint8 array
        """
        if len(image.shape) == 3 and image.shape[0] == 3:
            image = np.transpose(image, (1, 2, 0))
        
        # Convert to RGB if necessary
        if image.shape[2] > 3:
            image = image[:, :, :3]  # Take first 3 bands (RGB)
        
        # Normalize to 0-255 range
        if image.dtype != np.uint8:
            # Handle different data types
            if image.max() <= 1.0 and image.min() >= 0.0:
                image = (image * 255).astype(np.uint8)
            else:
                # Assume 16-bit data, normalize appropriately
                image = ((image - image.min()) / (image.max() - image.min()) * 255).astype(np.uint8)
        
        return np.clip(image, 0, 255).astype(np.uint8)
    
    def load_cg_shapefile(self, shapefile_path: str) -> Optional[gpd.GeoDataFrame]:
        """Load CG (Coastal/GIS) shapefile using GeoPandas.
        
        Args:
            shapefile_path: Path to shapefile
            
        Returns:
            GeoPandas GeoDataFrame or None if failed
        """
        try:
            gdf = gpd.read_file(shapefile_path)
            self.logger.info(f"Loaded shapefile: {shapefile_path} with {len(gdf)} features")
            
            # Look for waterbody class column
            waterbody_cols = ['water', 'waterbody', 'class', 'type', 'landuse']
            waterbody_col = None
            
            for col in waterbody_cols:
                if col.lower() in [c.lower() for c in gdf.columns]:
                    waterbody_col = col
                    break
            
            if waterbody_col:
                self.logger.info(f"Found potential waterbody column: {waterbody_col}")
                unique_values = gdf[waterbody_col].unique()
                self.logger.info(f"Unique values in {waterbody_col}: {unique_values}")
            
            return gdf
            
        except Exception as e:
            self.logger.error(f"Failed to load shapefile {shapefile_path}: {e}")
            return None
    
    def rasterize_shapefile_to_mask(self, gdf: gpd.GeoDataFrame, 
                                   reference_raster: str,
                                   output_mask_path: str) -> bool:
        """Rasterize shapefile polygons into binary mask aligned with TIFF geotransform.
        
        Args:
            gdf: GeoDataFrame with polygon features
            reference_raster: Path to reference GeoTIFF
            output_mask_path: Path for output mask
            
        Returns:
            Success status
        """
        try:
            with rasterio.open(reference_raster) as ref:
                transform = ref.transform
                height, width = ref.height, ref.width
                crs = ref.crs
            
            # Reproject shapefile to match raster CRS if needed
            if gdf.crs != crs:
                gdf = gdf.to_crs(crs)
            
            # Filter for waterbody class if exists
            waterbody_cols = ['water', 'waterbody', 'class', 'type', 'landuse']
            waterbody_col = None
            
            for col in waterbody_cols:
                if col.lower() in [c.lower() for c in gdf.columns]:
                    waterbody_col = col
                    break
            
            if waterbody_col:
                # Filter for water-related features
                water_values = ['water', 'lake', 'pond', 'reservoir', 'waterbody', 'wetland']
                water_mask = gdf[waterbody_col].str.lower().isin(water_values)
                gdf = gdf[water_mask]
            
            if len(gdf) == 0:
                self.logger.warning("No valid waterbody features found in shapefile")
                return False
            
            # Rasterize polygons
            shapes = [(geom, 1) for geom in gdf.geometry]
            mask = rasterize(shapes, out_shape=(height, width), transform=transform, 
                           fill=0, dtype=np.uint8)
            
            # Save mask
            with rasterio.open(
                output_mask_path, 'w',
                driver='GTiff',
                height=height, width=width,
                count=1, dtype=np.uint8,
                crs=crs, transform=transform
            ) as dst:
                dst.write(mask, 1)
            
            self.logger.info(f"Saved mask to: {output_mask_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to rasterize shapefile: {e}")
            return False
    
    def compute_ndwi(self, green_band: np.ndarray, nir_band: np.ndarray) -> np.ndarray:
        """Compute NDWI (Normalized Difference Water Index).
        
        Args:
            green_band: Green band data
            nir_band: Near-infrared band data
            
        Returns:
            NDWI array
        """
        # NDWI = (Green - NIR) / (Green + NIR)
        denominator = green_band + nir_band
        ndwi = np.divide(green_band - nir_band, denominator, 
                        out=np.zeros_like(green_band, dtype=float), 
                        where=denominator != 0)
        return ndwi
    
    def ndwi_heuristic_mask(self, tiff_path: str, threshold: float = 0.0) -> np.ndarray:
        """Generate mask using NDWI-like heuristic when shapefile is absent.
        
        Args:
            tiff_path: Path to GeoTIFF
            threshold: NDWI threshold for water detection
            
        Returns:
            Binary mask array
        """
        try:
            with rasterio.open(tiff_path) as src:
                profile = src.profile
                data = src.read()
                
                if len(data) >= 4:
                    # Use Green (band 2) and NIR (band 4)
                    green = data[1].astype(float)
                    nir = data[3].astype(float)
                    ndwi = self.compute_ndwi(green, nir)
                    
                elif len(data) >= 3:
                    # Fallback: use Green and pseudo-NIR (Red + Blue approximation)
                    green = data[1].astype(float)
                    red = data[0].astype(float)
                    blue = data[2].astype(float)
                    pseudo_nir = red + blue  # Simple approximation
                    ndwi = self.compute_ndwi(green, pseudo_nir)
                    
                else:
                    raise ValueError("Insufficient bands for NDWI computation")
                
                # Create binary mask
                mask = (ndwi > threshold).astype(np.uint8)
                return mask
                
        except Exception as e:
            self.logger.error(f"Failed to compute NDWI mask: {e}")
            return np.zeros((profile['height'], profile['width']), dtype=np.uint8)
    
    def generate_tiles(self, image_path: str, mask_path: str = None, 
                      tile_size: int = 256, stride: int = 128,
                      output_dir: str = "data/tiles") -> List[str]:
        """Generate tiled dataset from orthophoto and mask.
        
        Args:
            image_path: Path to input GeoTIFF
            mask_path: Path to mask file (optional)
            tile_size: Size of tiles (256 or 512)
            stride: Stride for tiling
            output_dir: Output directory for tiles
            
        Returns:
            List of generated tile paths
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        tiles = []
        
        try:
            # Load and normalize image
            with rasterio.open(image_path) as src:
                image_data = src.read()
                image_normalized = self.normalize_orthophoto(image_data)
                height, width = image_data.shape[1], image_data.shape[2]
                transform = src.transform
                crs = src.crs
            
            # Load mask if available
            mask_data = None
            if mask_path and Path(mask_path).exists():
                with rasterio.open(mask_path) as src:
                    mask_data = src.read(1)
            else:
                # Generate NDWI mask as fallback
                self.logger.info(f"Generating NDWI mask for {image_path}")
                mask_data = self.ndwi_heuristic_mask(image_path)
            
            # Generate tiles
            for y in range(0, height - tile_size + 1, stride):
                for x in range(0, width - tile_size + 1, stride):
                    window = Window(x, y, tile_size, tile_size)
                    
                    # Extract tile
                    tile_image = image_normalized[:, y:y+tile_size, x:x+tile_size]
                    tile_image = np.transpose(tile_image, (1, 2, 0))
                    
                    if mask_data is not None:
                        tile_mask = mask_data[y:y+tile_size, x:x+tile_size]
                    else:
                        tile_mask = np.zeros((tile_size, tile_size), dtype=np.uint8)
                    
                    # Skip tiles with no valid data
                    if tile_image.sum() == 0:
                        continue
                    
                    # Generate filename
                    base_name = Path(image_path).stem
                    tile_filename = f"{base_name}_y{y}_x{x}_tile{tile_size}.tif"
                    tile_path = output_dir / tile_filename
                    
                    # Save tile as GeoTIFF
                    tile_transform = rasterio.windows.transform(window, transform)
                    
                    with rasterio.open(
                        tile_path, 'w',
                        driver='GTiff',
                        height=tile_size, width=tile_size,
                        count=3, dtype=np.uint8,
                        crs=crs, transform=tile_transform
                    ) as dst:
                        # Write RGB channels
                        for i in range(3):
                            dst.write(tile_image[:, :, i], i + 1)
                    
                    # Save corresponding mask
                    mask_filename = f"{base_name}_y{y}_x{x}_tile{tile_size}_mask.tif"
                    mask_path_out = output_dir / mask_filename
                    
                    with rasterio.open(
                        mask_path_out, 'w',
                        driver='GTiff',
                        height=tile_size, width=tile_size,
                        count=1, dtype=np.uint8,
                        crs=crs, transform=tile_transform
                    ) as dst:
                        dst.write(tile_mask, 1)
                    
                    tiles.append(str(tile_path))
                    
        except Exception as e:
            self.logger.error(f"Failed to generate tiles for {image_path}: {e}")
            
        return tiles
    
    def augment_tiles(self, tiles_dir: str, augment_factor: int = 2) -> None:
        """Apply augmentation to generated tiles.
        
        Args:
            tiles_dir: Directory containing tiles
            augment_factor: Number of augmented versions per tile
        """
        tiles_dir = Path(tiles_dir)
        
        # Define augmentation pipeline
        transform = A.Compose([
            A.HorizontalFlip(p=0.5),
            A.VerticalFlip(p=0.5),
            A.RandomRotate90(p=0.5),
            A.OneOf([
                A.RandomBrightnessContrast(brightness_limit=0.2, contrast_limit=0.2, p=1),
                A.HueSaturationValue(hue_shift_limit=20, sat_shift_limit=30, val_shift_limit=20, p=1),
            ], p=0.3),
            A.OneOf([
                A.GaussNoise(var_limit=(10.0, 50.0), p=1),
                A.GaussianBlur(blur_limit=3, p=1),
            ], p=0.2),
        ])
        
        # Get all image files
        image_files = list(tiles_dir.glob("*_tile*.tif"))
        
        for img_path in image_files:
            mask_path = img_path.parent / f"{img_path.stem}_mask.tif"
            
            if not mask_path.exists():
                continue
            
            try:
                # Load image and mask
                with rasterio.open(img_path) as src:
                    image = src.read()
                    image = np.transpose(image, (1, 2, 0))
                
                with rasterio.open(mask_path) as src:
                    mask = src.read(1)
                
                # Generate augmentations
                for i in range(augment_factor):
                    augmented = transform(image=image, mask=mask)
                    aug_image = augmented['image']
                    aug_mask = augmented['mask']
                    
                    # Save augmented versions
                    aug_img_path = img_path.parent / f"{img_path.stem}_aug{i+1}.tif"
                    aug_mask_path = mask_path.parent / f"{mask_path.stem}_aug{i+1}.tif"
                    
                    # Convert PIL image back to numpy if needed
                    if isinstance(aug_image, Image.Image):
                        aug_image = np.array(aug_image)
                    
                    # Save augmented image
                    with rasterio.open(
                        aug_img_path, 'w',
                        driver='GTiff',
                        height=aug_image.shape[0], width=aug_image.shape[1],
                        count=3, dtype=np.uint8,
                        crs=src.crs, transform=src.transform
                    ) as dst:
                        for j in range(3):
                            dst.write(aug_image[:, :, j], j + 1)
                    
                    # Save augmented mask
                    with rasterio.open(
                        aug_mask_path, 'w',
                        driver='GTiff',
                        height=aug_mask.shape[0], width=aug_mask.shape[1],
                        count=1, dtype=np.uint8,
                        crs=src.crs, transform=src.transform
                    ) as dst:
                        dst.write(aug_mask, 1)
                        
            except Exception as e:
                self.logger.error(f"Failed to augment {img_path}: {e}")
    
    def process_dataset(self, orthophoto_dir: str, shapefile_dir: str = None,
                       output_dir: str = "data/tiles", tile_size: int = 256,
                       stride: int = 128, augment: bool = False) -> Dict[str, Any]:
        """Process complete dataset through the pipeline.
        
        Args:
            orthophoto_dir: Directory containing orthophoto GeoTIFFs
            shapefile_dir: Directory containing shapefiles (optional)
            output_dir: Output directory for tiles
            tile_size: Size of tiles (256 or 512)
            stride: Stride for tiling
            augment: Whether to apply augmentation
            
        Returns:
            Dictionary with processing statistics
        """
        orthophoto_dir = Path(orthophoto_dir)
        output_dir = Path(output_dir)
        
        # Create output directories
        (output_dir / "train").mkdir(parents=True, exist_ok=True)
        (output_dir / "val").mkdir(parents=True, exist_ok=True)
        
        stats = {
            "total_tiles": 0,
            "water_tiles": 0,
            "land_tiles": 0,
            "processing_log": []
        }
        
        # Get all GeoTIFF files
        tiff_files = list(orthophoto_dir.glob("*.tif")) + list(orthophoto_dir.glob("*.tiff"))
        
        self.logger.info(f"Found {len(tiff_files)} orthophoto files to process")
        
        for i, tiff_path in enumerate(tiff_files):
            self.logger.info(f"Processing {tiff_path.name} ({i+1}/{len(tiff_files)})")
            
            # Look for corresponding shapefile
            mask_path = None
            if shapefile_dir:
                shapefile_path = Path(shapefile_dir) / f"{tiff_path.stem}.shp"
                
                if shapefile_path.exists():
                    self.logger.info(f"Found shapefile: {shapefile_path}")
                    gdf = self.load_cg_shapefile(str(shapefile_path))
                    
                    if gdf is not None:
                        # Create mask from shapefile
                        temp_mask_path = output_dir / f"{tiff_path.stem}_temp_mask.tif"
                        
                        if self.rasterize_shapefile_to_mask(gdf, str(tiff_path), str(temp_mask_path)):
                            mask_path = str(temp_mask_path)
                        else:
                            self.logger.warning(f"Failed to rasterize shapefile, using NDWI fallback")
            
            # Generate tiles
            tiles = self.generate_tiles(
                str(tiff_path), mask_path, tile_size, stride,
                str(output_dir / ("train" if i % 5 != 0 else "val"))
            )
            
            # Update statistics
            stats["total_tiles"] += len(tiles)
            
            for tile_path in tiles:
                # Load mask to count water vs land tiles
                mask_file = Path(tile_path).parent / f"{Path(tile_path).stem}_mask.tif"
                if mask_file.exists():
                    with rasterio.open(mask_file) as src:
                        mask_data = src.read(1)
                        water_pixels = np.sum(mask_data > 0)
                        total_pixels = mask_data.size
                        
                        if water_pixels / total_pixels > 0.1:  # At least 10% water
                            stats["water_tiles"] += 1
                        else:
                            stats["land_tiles"] += 1
            
            stats["processing_log"].append(f"Processed {tiff_path.name}: {len(tiles)} tiles")
            
            # Cleanup temporary files
            if mask_path and Path(mask_path).exists():
                Path(mask_path).unlink()
        
        # Apply augmentation if requested
        if augment:
            self.logger.info("Applying augmentation...")
            self.augment_tiles(str(output_dir / "train"))
            self.augment_tiles(str(output_dir / "val"))
        
        return stats
    
    def log_summary_stats(self, stats: Dict[str, Any]) -> None:
        """Log summary statistics of the processing.
        
        Args:
            stats: Statistics dictionary from process_dataset
        """
        self.logger.info("=" * 50)
        self.logger.info("DATA PREPARATION SUMMARY")
        self.logger.info("=" * 50)
        self.logger.info(f"Total tiles generated: {stats['total_tiles']}")
        self.logger.info(f"Water tiles: {stats['water_tiles']} ({stats['water_tiles']/max(stats['total_tiles'],1)*100:.1f}%)")
        self.logger.info(f"Land tiles: {stats['land_tiles']} ({stats['land_tiles']/max(stats['total_tiles'],1)*100:.1f}%)")
        self.logger.info("=" * 50)
        
        for log_entry in stats["processing_log"]:
            self.logger.info(log_entry)


def main():
    """CLI entry point for the data preparation pipeline."""
    parser = argparse.ArgumentParser(description="Data Preparation Pipeline for Orthophoto Processing")
    parser.add_argument("--orthophoto_dir", type=str, required=True,
                       help="Directory containing orthophoto GeoTIFFs")
    parser.add_argument("--shapefile_dir", type=str, default=None,
                       help="Directory containing shapefiles")
    parser.add_argument("--output_dir", type=str, default="data/tiles",
                       help="Output directory for tiles")
    parser.add_argument("--tile_size", type=int, default=256,
                       choices=[256, 512], help="Tile size")
    parser.add_argument("--stride", type=int, default=128,
                       help="Stride for tiling")
    parser.add_argument("--augment", action="store_true",
                       help="Apply data augmentation")
    parser.add_argument("--config", type=str, default=None,
                       help="Path to configuration file")
    
    args = parser.parse_args()
    
    # Load configuration
    config = {
        "orthophoto_dir": args.orthophoto_dir,
        "shapefile_dir": args.shapefile_dir,
        "output_dir": args.output_dir,
        "tile_size": args.tile_size,
        "stride": args.stride,
        "augment": args.augment
    }
    
    # Initialize pipeline
    pipeline = DataPrepPipeline(config)
    
    # Process dataset
    stats = pipeline.process_dataset(
        args.orthophoto_dir,
        args.shapefile_dir,
        args.output_dir,
        args.tile_size,
        args.stride,
        args.augment
    )
    
    # Log summary
    pipeline.log_summary_stats(stats)


if __name__ == "__main__":
    main()