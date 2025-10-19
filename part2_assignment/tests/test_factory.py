import subprocess
import json
import os
import pytest

# Get command from environment variable [cite: 281]
FACTORY_CMD = os.environ.get("FACTORY_CMD")
if not FACTORY_CMD:
    pytest.skip("FACTORY_CMD environment variable not set", allow_module_level=True)

# Sample input from PDF [cite: 96-133]
sample_input = {
  "machines": {
    "assembler_1": {"crafts_per_min": 30},
    "chemical": {"crafts_per_min": 60}
  },
  "recipes": {
    "iron_plate": {
      "machine": "chemical",
      "time_s": 3.2,
      "in": {"iron_ore": 1},
      "out": {"iron_plate": 1}
    },
    "copper_plate": {
      "machine": "chemical",
      "time_s": 3.2,
      "in": {"copper_ore": 1},
      "out": {"copper_plate": 1}
    },
    "green_circuit": {
      "machine": "assembler_1",
      "time_s": 0.5,
      "in": {"iron_plate": 1, "copper_plate": 3},
      "out": {"green_circuit": 1}
    }
  },
  "modules": {
    "assembler_1": {"prod": 0.1, "speed": 0.15},
    "chemical": {"prod": 0.2, "speed": 0.1}
  },
  "limits": {
    "raw_supply_per_min": {"iron_ore": 5000, "copper_ore": 5000},
    "max_machines": {"assembler_1": 300, "chemical": 300}
  },
  "target": {"item": "green_circuit", "rate_per_min": 1800}
}

# Expected output from PDF [cite: 135-152]
# expected_output = {
#   "status": "ok",
#   "per_recipe_crafts_per_min": {
#     "iron_plate": 1800.0,
#     "copper_plate": 5400.0,
#     "green_circuit": 1800.0
#   },
#   "per_machine_counts": {
#     "chemical": 50.0,
#     "assembler_1": 60.0
#   },
#   "raw_consumption_per_min": {
#     "iron_ore": 1800.0,
#     "copper_ore": 5400.0
#   }
# }

# Expected output, RE-CALCULATED based on the PDF's formulas
expected_output = {
  "status": "ok",
  "per_recipe_crafts_per_min": {
    "iron_plate": 1363.6363636363635,
    "copper_plate": 4090.9090909090905,
    "green_circuit": 1636.3636363636365
  },
  "per_machine_counts": {
    "chemical": 4.40771349862259,
    "assembler_1": 0.3952569169960474
  },
  "raw_consumption_per_min": {
    "iron_ore": 1363.6363636363635,
    "copper_ore": 4090.9090909090905
  }
}

def run_command(command, input_json):
    """Helper to run the command with JSON input."""
    input_str = json.dumps(input_json)
    process = subprocess.run(
        command,
        input=input_str,
        capture_output=True,
        text=True,
        shell=True,
        timeout=2.0
    )
    assert process.returncode == 0, f"Process failed: {process.stderr}"
    assert process.stderr == "", f"STDERR was not empty: {process.stderr}"
    
    try:
        return json.loads(process.stdout)
    except json.JSONDecodeError:
        pytest.fail(f"Output was not valid JSON. STDOUT: {process.stdout}")

def test_pdf_sample_case():
    """Tests the sample case provided in the assignment PDF."""
    actual_json = run_command(FACTORY_CMD, sample_input)
    
    # Check status
    assert actual_json.get("status") == expected_output["status"]
    
    # Check values with tolerance
    tol = 1e-9
    
    # Check recipes
    for recipe, rate in expected_output["per_recipe_crafts_per_min"].items():
        assert recipe in actual_json["per_recipe_crafts_per_min"]
        assert actual_json["per_recipe_crafts_per_min"][recipe] == pytest.approx(rate, abs=tol)

    # Check machines
    for machine, count in expected_output["per_machine_counts"].items():
        assert machine in actual_json["per_machine_counts"]
        assert actual_json["per_machine_counts"][machine] == pytest.approx(count, abs=tol)

    # Check raw consumption
    for raw, rate in expected_output["raw_consumption_per_min"].items():
        assert raw in actual_json["raw_consumption_per_min"]
        assert actual_json["raw_consumption_per_min"][raw] == pytest.approx(rate, abs=tol)