# Data Preparation Pipeline for Orthophoto Processing

This repository contains a comprehensive data preparation pipeline for processing orthophoto GeoTIFFs and generating tiled datasets for machine learning.

## Features

- **Orthophoto Processing**: Ingests GeoTIFFs with rasterio and normalizes them to RGB tensors
- **Mask Generation**: 
  - Loads CG shapefiles via GeoPandas for precise waterbody masks
  - Falls back to NDWI-like heuristic when shapefiles are unavailable
  - Supports manual mask overlays for refinement
- **Tiling**: Generates 256×256 or 512×512 paired image/mask tiles with configurable stride
- **Augmentation**: Built-in data augmentation options
- **CLI & Notebook**: Both command-line interface and Google Colab notebook support
- **Statistics**: Comprehensive logging and summary statistics

## Installation

1. Clone this repository:
```bash
git clone <repository-url>
cd <repository-name>
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Command Line Interface

Basic usage with orthophoto directory:
```bash
python cli.py --orthophoto_dir ./orthophotos
```

With shapefile masks:
```bash
python cli.py --orthophoto_dir ./orthophotos --shapefile_dir ./shapefiles
```

Custom output and tile settings:
```bash
python cli.py --orthophoto_dir ./data --output_dir ./tiles --tile_size 512 --stride 256
```

With data augmentation:
```bash
python cli.py --orthophoto_dir ./data --augment
```

Process ZIP files directly:
```bash
python cli.py --orthophoto_zip ./orthophotos.zip --shapefile_zip ./shapefiles.zip
```

### Google Colab Notebook

1. Upload the `colab_data_prep.ipynb` to Google Colab
2. Upload your dataset ZIP files to the Colab environment
3. Update the configuration cell with your file paths
4. Run all cells in sequence

### Python API

```python
from src.data_prep import DataPrepPipeline

# Configure pipeline
config = {
    "orthophoto_dir": "./orthophotos",
    "shapefile_dir": "./shapefiles",
    "output_dir": "./tiles",
    "tile_size": 256,
    "stride": 128,
    "augment": False
}

# Initialize and run pipeline
pipeline = DataPrepPipeline(config)
stats = pipeline.process_dataset(
    orthophoto_dir="./orthophotos",
    shapefile_dir="./shapefiles",
    output_dir="./tiles",
    tile_size=256,
    stride=128,
    augment=False
)

# Log summary statistics
pipeline.log_summary_stats(stats)
```

## Directory Structure

```
.
├── src/
│   └── data_prep.py          # Main pipeline module
├── cli.py                    # Command-line interface
├── colab_data_prep.ipynb     # Google Colab notebook
├── requirements.txt          # Dependencies
├── config.yaml              # Configuration file (optional)
├── data/
│   └── tiles/
│       ├── train/           # Training tiles
│       └── val/             # Validation tiles
└── README.md               # This file
```

## Configuration Options

| Parameter | Description | Default |
|-----------|-------------|---------|
| `orthophoto_dir` | Directory containing orthophoto GeoTIFFs | Required |
| `shapefile_dir` | Directory containing shapefiles (optional) | None |
| `output_dir` | Output directory for tiles | `data/tiles` |
| `tile_size` | Size of output tiles (256 or 512) | `256` |
| `stride` | Stride for tiling | `128` |
| `augment` | Apply data augmentation | `False` |

## Mask Generation Methods

### 1. Shapefile-based (Preferred)
- Loads waterbody polygons from CG shapefiles
- Automatically detects waterbody class columns
- Rasterizes polygons into binary masks aligned with TIFF geotransform

### 2. NDWI Heuristic (Fallback)
- Computes Normalized Difference Water Index (NDWI)
- Uses Green and NIR bands when available
- Falls back to pseudo-NIR (Red + Blue) approximation

### 3. Manual Overlay Support
- Framework supports manual mask overlays
- Can be integrated for refinement of automated methods

## Output Format

The pipeline generates paired image/mask tiles with the following structure:

```
output_dir/
├── train/
│   ├── ortho1_y0_x0_tile256.tif
│   ├── ortho1_y0_x0_tile256_mask.tif
│   └── ...
└── val/
    ├── ortho2_y128_x256_tile256.tif
    ├── ortho2_y128_x256_tile256_mask.tif
    └── ...
```

## Data Augmentation

When `--augment` is enabled, the following augmentations are applied:
- Horizontal and vertical flips
- Random rotation (90 degrees)
- Brightness/contrast adjustment
- Hue/saturation/value shifts
- Gaussian noise and blur

## Statistics and Logging

The pipeline provides comprehensive statistics:
- Total tiles generated
- Water vs. land tile distribution
- Class balance analysis
- Processing log for each file
- Output saved to `processing_stats.json`

## Example Workflow

1. **Prepare your data**:
   ```
   orthophotos/
   ├── ortho1.tif
   ├── ortho2.tif
   └── ...

   shapefiles/
   ├── ortho1.shp
   ├── ortho2.shp
   └── ...
   ```

2. **Run the pipeline**:
   ```bash
   python cli.py --orthophoto_dir ./orthophotos --shapefile_dir ./shapefiles --tile_size 512
   ```

3. **Check output**:
   ```bash
   ls data/tiles/train/
   ls data/tiles/val/
   ```

## Troubleshooting

### Common Issues

1. **No orthophoto files found**: Check file paths and extensions (.tif/.tiff)
2. **Shapefile loading fails**: Verify shapefile integrity and CRS compatibility
3. **Memory issues**: Reduce tile size or increase stride for large images
4. **CRS mismatch**: Ensure orthophotos and shapefiles have compatible coordinate systems

### Performance Tips

- Use SSD storage for faster I/O
- Increase tile stride to reduce memory usage
- Process smaller batches for very large datasets
- Enable augmentation only during training data preparation

## Dependencies

- **Core geospatial**: rasterio, geopandas, shapely, pyproj
- **Scientific computing**: numpy, scipy
- **Deep learning**: torch, torchvision, Pillow, albumentations
- **Data handling**: tqdm, pandas, fiona

See `requirements.txt` for specific version requirements.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.