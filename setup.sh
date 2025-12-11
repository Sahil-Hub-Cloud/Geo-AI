#!/bin/bash
# Setup script for Data Preparation Pipeline

echo "Data Preparation Pipeline - Setup Script"
echo "========================================"

# Make scripts executable
chmod +x cli.py
chmod +x demo.py

# Create sample directory structure
mkdir -p demo_orthophotos
mkdir -p demo_shapefiles
mkdir -p demo_output
mkdir -p examples
mkdir -p tests

echo "✓ Created directory structure"
echo "✓ Made scripts executable"

# Check Python version
python_version=$(python3 --version 2>&1)
echo "✓ Python version: $python_version"

# Check if pip is available
if command -v pip &> /dev/null; then
    echo "✓ pip is available"
else
    echo "✗ pip not found"
fi

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "1. Install dependencies: pip install -r requirements.txt"
echo "2. Run the demo: python demo.py"
echo "3. Test the CLI: python cli.py --help"
echo ""
echo "For Google Colab usage, upload the 'colab_data_prep.ipynb' file."