.PHONY: all setup install test clean

# Default command: run tests
all: test

# Create and set up the conda environment
setup: environment.yml
	conda env create -f environment.yml

# Install dependencies (if env already exists)
install:
	conda env update -f environment.yml --prune

# Run the pytest suite
# We export the commands here so they are set for the test run
# Run the pytest suite
test:
	@echo "Running tests..."
	@conda run -n factory-env \
	  env FACTORY_CMD="python factory/main.py" \
	  BELTS_CMD="python belts/main.py" \
	  pytest -q
# Run the factory sample from the PDF
run-factory-sample:
	@echo "Running factory sample..."
	@python factory/main.py < tests/factory_sample.in.json > factory_sample.out.json
	@echo "Output saved to factory_sample.out.json"

# Clean up build artifacts
clean:
	@rm -f *.json
	@rm -rf .pytest_cache
	@rm -rf __pycache__
	@find . -type d -name "__pycache__" -exec rm -r {} +
	@find . -type d -name ".pytest_cache" -exec rm -r {} +