# Run Commands

This project uses Conda for environment management.

## 1. Setup Environment

First, create and activate the Conda environment:

```bash
# Create the environment from the file
conda env create -f environment.yml

# Activate the environment
conda activate factory-env

## Run Sample Tests
python run_samples.py "python factory/main.py" "python belts/main.py"

# Run Pytest Suite
env FACTORY_CMD="python factory/main.py" \
    BELTS_CMD="python belts/main.py" \
    pytest -q

#Makefile (Alternative)
make test

